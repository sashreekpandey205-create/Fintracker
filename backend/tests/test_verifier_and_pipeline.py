import pytest

from app.schemas.analysis import Citation, FinancialRatio, InvestmentMemo
from ai_engine.agents.extractor import RatioExtraction
from ai_engine import pipeline
from ai_engine.rag.chunker import split_into_pages
from ai_engine.verifier import _quote_supported, verify_citations

SAMPLE_FILING = """--- PAGE 1 ---
Statement of Unaudited Financial Results for Q2 FY26
Revenue from operations stood at INR 4,210 Cr.
--- PAGE 2 ---
Balance Sheet: Trade receivables 880 Cr. Total borrowings 1,500 Cr."""


def test_verifier_catches_hallucinated_quote():
    chunks = split_into_pages(SAMPLE_FILING)
    valid_ratio = FinancialRatio(
        name="Revenue",
        value=4210.0,
        display_value="4,210 Cr",
        unit="INR_Cr",
        period="Q2 FY26",
        citation=Citation(page_number=1, quote="Revenue from operations stood at INR 4,210 Cr."),
    )
    fake_ratio = FinancialRatio(
        name="Fake Metric",
        value=999.0,
        display_value="999 Cr",
        unit="INR_Cr",
        period="Q2 FY26",
        citation=Citation(page_number=1, quote="Operating cash flow was 999 Cr."),
    )

    report = verify_citations(chunks, [valid_ratio, fake_ratio], [])
    assert report.total_claims == 2
    assert report.verified_claims == 1
    assert report.unverified_claims == 1
    assert report.hallucination_rate == 0.5


def test_verifier_handles_pdf_spacing_and_punctuation_differences():
    assert _quote_supported(
        "Revenue from operations stood at INR 4,210 Cr.",
        "RevenuefromoperationsstoodatINR4210Cr",
    )
    assert _quote_supported(
        "year-over-year revenue increased 12 percent",
        "Year over year revenue increased by 12 percent",
    )


def test_pipeline_returns_valid_analysis_result(monkeypatch):
    class EmptyDenseIndex:
        def __init__(self, chunks):
            pass

        def search(self, query, top_k=4):
            return []

    class FakeStructuredOutput:
        def __init__(self, schema):
            self.schema = schema

        def invoke(self, prompt):
            if self.schema is InvestmentMemo:
                return InvestmentMemo(
                    executive_summary="Evidence is limited.",
                    bull_case=[],
                    bear_case=[],
                    key_risks=[],
                    verdict="WATCH",
                    confidence_score=0.2,
                )
            if self.schema is RatioExtraction:
                return RatioExtraction(ratios=[FinancialRatio(
                    name="Revenue",
                    value=4210.0,
                    display_value="4,210 Cr",
                    unit="INR_Cr",
                    period="Q2 FY26",
                    citation=Citation(
                        page_number=1,
                        quote="Revenue from operations stood at INR 4,210 Cr.",
                    ),
                )])
            return self.schema()

    class FakeChatOllama:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema, include_raw=False, **kwargs):
            runner = FakeStructuredOutput(schema)
            if include_raw:
                class RawWrapper:
                    def invoke(self, prompt):
                        return {
                            "raw": None,
                            "parsed": runner.invoke(prompt),
                            "parsing_error": None,
                        }

                return RawWrapper()
            return runner

    monkeypatch.setattr(pipeline, "DenseVectorIndex", EmptyDenseIndex)
    monkeypatch.setattr(pipeline, "ChatOllama", FakeChatOllama)

    result = pipeline.run_due_diligence(
        ticker="TCS",
        market="NSE",
        filing_text=SAMPLE_FILING,
        market_metrics={"company_name": "Tata Consultancy Services", "pe_ratio": 28.5},
    )
    assert result.engine_mode == "local_langgraph"
    assert result.filing_period == "Q2 FY26"
    assert result.verification.hallucination_rate == 0.0
    assert result.investment_memo.verdict == "WATCH"
    assert result.ratios
    assert result.investment_memo.executive_summary


def test_pipeline_rejects_filing_without_page_markers():
    with pytest.raises(ValueError, match=r"--- PAGE N ---"):
        pipeline.run_due_diligence(
            ticker="TCS",
            market="NSE",
            filing_text="Unstructured filing text without page markers.",
            market_metrics={},
        )


def test_detect_filing_period_supports_sec_period_and_metadata():
    assert pipeline._detect_filing_period(
        "For the quarterly period ended June 30, 2026",
        form_type="10-Q",
    ) == "10-Q (Period Ended June 30, 2026)"
    assert pipeline._detect_filing_period(
        "Annual report for FY2026",
        form_type="10-K",
        filing_date="2026-11-01",
    ) == "FY2026"
    assert pipeline._detect_filing_period(
        "No period stated",
        form_type="10-Q",
        filing_date="2026-11-01",
    ) == "10-Q (2026-11-01)"