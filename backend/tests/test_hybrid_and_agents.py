import json
from types import SimpleNamespace
from unittest.mock import patch

from langchain_core.embeddings import Embeddings

from ai_engine.agents.anomaly_hunter import hunt_anomalies
from ai_engine.agents.extractor import _parse_ratios_payload, extract_ratios
from ai_engine.agents.memo_synthesizer import synthesize_memo
from ai_engine.pipeline import run_due_diligence
from ai_engine.rag.chunker import Chunk, split_into_pages
from ai_engine.rag.context import format_context, is_boilerplate_chunk
from ai_engine.rag.hybrid_search import HybridRetriever
from ai_engine.rag.vector_search import DenseVectorIndex
from app.schemas.analysis import (
    AnalysisResult,
    BalanceSheetAnomaly,
    Citation,
    FinancialRatio,
    InvestmentMemo,
)


class FakeEmbeddings(Embeddings):
    """Deterministic keyword-hash embeddings for fast offline FAISS tests."""

    def __init__(self, dim: int = 8):
        self.dim = dim

    def _encode(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in text.lower().split():
            idx = sum(ord(ch) for ch in token) % self.dim
            vec[idx] += 1.0
        norm = sum(x * x for x in vec) ** 0.5
        return [x / norm for x in vec] if norm > 0 else vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._encode(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._encode(text)


FILING_TEXT = """--- PAGE 1 ---
Unaudited Financial Results for Q2 FY26
Revenue from operations stood at INR 4,210 Cr. Net profit was INR 512 Cr.
--- PAGE 2 ---
Balance Sheet Extract: Trade receivables increased to INR 1,150 Cr.
Total borrowings stood at INR 1,850 Cr. Shareholders' equity was INR 920 Cr.
--- PAGE 3 ---
Cash Flow Summary: Operating cash flow was INR 210 Cr despite higher reported profit."""


def _sample_outputs():
    sample_ratio = FinancialRatio(
        name="Net Profit Margin",
        value=12.16,
        display_value="12.2%",
        unit="%",
        period="Q2 FY26",
        benchmark_value=10.0,
        status="healthy",
        citation=Citation(
            page_number=1,
            section="Income Statement",
            quote="Revenue from operations stood at INR 4,210 Cr. Net profit was INR 512 Cr.",
        ),
    )
    sample_anomaly = BalanceSheetAnomaly(
        title="Receivables Growth Outpaces Operating Cash Flow",
        severity="medium",
        category="Cash Flow Divergence",
        explanation="Trade receivables reached INR 1,150 Cr while operating cash flow was INR 210 Cr.",
        metric_involved="Trade Receivables / Operating Cash Flow",
        citation=Citation(
            page_number=2,
            section="Balance Sheet Extract",
            quote="Trade receivables increased to INR 1,150 Cr.",
        ),
    )
    sample_memo = InvestmentMemo(
        executive_summary="Healthy Q2 FY26 margins with working-capital cash conversion to monitor.",
        bull_case=["Net profit margin of 12.2% beats the 10.0% peer benchmark."],
        bear_case=["Borrowings of INR 1,850 Cr exceed equity of INR 920 Cr."],
        key_risks=["Receivables buildup could pressure near-term liquidity."],
        verdict="WATCH",
        confidence_score=0.78,
    )
    return sample_ratio, sample_anomaly, sample_memo


def test_dense_vector_index_and_hybrid_rrf():
    chunks = split_into_pages(FILING_TEXT)
    dense = DenseVectorIndex(chunks, embeddings=FakeEmbeddings())
    dense_hits = dense.search("Trade receivables borrowings", top_k=2)

    assert len(dense_hits) == 2
    assert dense_hits[0][0].page_number in {1, 2, 3}

    hybrid = HybridRetriever(chunks, dense_index=dense)
    merged = hybrid.search("Operating cash flow receivables", top_k=2)

    assert len(merged) == 2
    assert all(c.page_number in {1, 2, 3} for c in merged)


def test_context_budget_boilerplate_filter_and_ratio_normalization():
    chunks = [Chunk(page_number=i, text="x" * 3000) for i in range(1, 6)]
    context = format_context(chunks)
    assert len(context) <= 10_000
    assert "x" * 2500 in context
    assert "x" * 2501 not in context
    assert is_boilerplate_chunk(
        Chunk(6, "Digitally signed by Example\nChief Executive Officer\nCompany Secretary\nDIN: 123")
    )
    assert not is_boilerplate_chunk(Chunk(7, "Revenue increased by 12 percent."))

    sample_ratio, _, _ = _sample_outputs()
    valid = sample_ratio.model_dump(mode="json")
    junk = {
        **valid,
        "name": "Digitally signed by",
        "value": None,
        "display_value": "N/A",
    }
    no_number = {**valid, "name": "Unquantified metric", "value": None, "display_value": "N/A"}
    normalized = _parse_ratios_payload(
        {"ratios": [{**valid, "status": "warning"}, junk, no_number]},
        "Q2 FY26",
    )
    assert len(normalized) == 1
    assert normalized[0].status == "watch"


def test_agents_with_mocked_ollama():
    chunks = split_into_pages(FILING_TEXT)
    hybrid = HybridRetriever(chunks, dense_index=None)
    sample_ratio, sample_anomaly, sample_memo = _sample_outputs()

    raw_ratios_payload = json.dumps({
        "ratios": [sample_ratio.model_dump(mode="json")]
    })
    raw_anomalies_payload = json.dumps({
        "anomalies": [sample_anomaly.model_dump(mode="json")]
    })
    raw_memo_payload = json.dumps({
        **sample_memo.model_dump(mode="json"),
        "confidence_score": 3,
    })

    responses = iter([
        {
            "raw": SimpleNamespace(content=raw_ratios_payload),
            "parsed": None,
            "parsing_error": None,
        },
        {
            "raw": SimpleNamespace(content=raw_anomalies_payload),
            "parsed": None,
            "parsing_error": None,
        },
        {
            "raw": SimpleNamespace(content=raw_memo_payload),
            "parsed": None,
            "parsing_error": ValueError("confidence_score > 1"),
        },
    ])
    mock_structured_llm = SimpleNamespace(invoke=lambda *args, **kwargs: next(responses))
    mock_llm = SimpleNamespace(with_structured_output=lambda *args, **kwargs: mock_structured_llm)

    ratios = extract_ratios(mock_llm, hybrid, "INFY", "Q2 FY26")
    anomalies = hunt_anomalies(mock_llm, hybrid, ratios, "INFY", "Q2 FY26")
    memo = synthesize_memo(mock_llm, "INFY", "NSE", "Q2 FY26", {}, ratios, anomalies)

    assert len(ratios) == 1
    assert ratios[0].name == "Net Profit Margin"
    assert len(anomalies) == 1
    assert anomalies[0].citation.page_number == 2
    assert memo.verdict == "WATCH"
    assert memo.confidence_score == 0.3

def test_synthesize_memo_fallback_on_invalid_output():
    sample_ratio, sample_anomaly, _ = _sample_outputs()
    mock_structured_llm = SimpleNamespace(
        invoke=lambda *args, **kwargs: {
            "raw": SimpleNamespace(content="not valid json"),
            "parsed": None,
            "parsing_error": ValueError("invalid json"),
        }
    )
    mock_llm = SimpleNamespace(with_structured_output=lambda *args, **kwargs: mock_structured_llm)

    memo = synthesize_memo(
        mock_llm,
        "INFY",
        "NSE",
        "Q2 FY26",
        {},
        [sample_ratio],
        [sample_anomaly],
    )

    assert isinstance(memo, InvestmentMemo)
    assert memo.verdict == "HOLD"
    assert 0.0 <= memo.confidence_score <= 1.0
    multiple_anomalies = synthesize_memo(
        mock_llm,
        "INFY",
        "NSE",
        "Q2 FY26",
        {},
        [sample_ratio],
        [sample_anomaly, sample_anomaly],
    )
    assert multiple_anomalies.verdict == "WATCH"


def test_run_due_diligence_end_to_end_graph():
    sample_ratio, sample_anomaly, sample_memo = _sample_outputs()

    responses = iter([
        {
            "raw": SimpleNamespace(
                content=json.dumps({"ratios": [sample_ratio.model_dump(mode="json")]})
            ),
            "parsed": SimpleNamespace(ratios=[sample_ratio]),
            "parsing_error": None,
        },
        {
            "raw": SimpleNamespace(
                content=json.dumps({"anomalies": [sample_anomaly.model_dump(mode="json")]})
            ),
            "parsed": SimpleNamespace(anomalies=[sample_anomaly]),
            "parsing_error": None,
        },
        {
            "raw": SimpleNamespace(content=json.dumps(sample_memo.model_dump(mode="json"))),
            "parsed": sample_memo,
            "parsing_error": None,
        },
    ])
    mock_structured_llm = SimpleNamespace(invoke=lambda *args, **kwargs: next(responses))

    with (
        patch(
            "ai_engine.rag.vector_search.HuggingFaceEmbeddings",
            side_effect=lambda *args, **kwargs: FakeEmbeddings(),
        ),
        patch(
            "langchain_ollama.ChatOllama.with_structured_output",
            return_value=mock_structured_llm,
        ),
    ):
        result = run_due_diligence(
            ticker="INFY",
            market="NSE",
            filing_text=FILING_TEXT,
            market_metrics={"company_name": "Infosys Ltd", "pe_ratio": 25.0, "roe": 0.29},
        )

    assert isinstance(result, AnalysisResult)
    assert result.engine_mode == "local_langgraph"
    assert result.filing_period == "Q2 FY26"
    assert len(result.ratios) == 1
    assert len(result.anomalies) == 1
    assert result.verification.total_claims == 2
    assert result.verification.verified_claims == 2
    assert result.verification.hallucination_rate == 0.0