import re
from app.schemas.analysis import (
    AnalysisResult,
    BalanceSheetAnomaly,
    Citation,
    FinancialRatio,
    InvestmentMemo,
    MarketType,
)
from .rag.chunker import Chunk, split_into_pages
from .rag.hybrid_search import HybridRetriever
from .verifier import verify_citations

PERIOD_PATTERN = re.compile(
    r"\b(Q[1-4]\s*FY\s*\d{2,4}|FY\s*\d{2,4}|H[12]\s*FY\s*\d{2,4})\b",
    re.IGNORECASE,
)


def _detect_filing_period(filing_text: str) -> str:
    match = PERIOD_PATTERN.search(filing_text[:3000])
    return match.group(1).upper().replace("  ", " ") if match else "Latest Quarter"


def _fallback_citation(chunks: list[Chunk], section: str) -> Citation:
    if chunks:
        first_line = next(
            (ln.strip() for ln in chunks[0].text.splitlines() if len(ln.strip()) > 15),
            chunks[0].text[:160].strip(),
        )
        return Citation(
            page_number=chunks[0].page_number,
            section=section,
            quote=first_line[:220],
        )
    return Citation(page_number=1, section=section, quote="Submitted periodic filing.")


def run_due_diligence(
    ticker: str,
    market: MarketType,
    filing_text: str,
    market_metrics: dict,
) -> AnalysisResult:
    """Entry point called by backend/app/services/analyzer_bridge.py."""
    chunks = split_into_pages(filing_text)
    retriever = HybridRetriever(chunks)
    filing_period = _detect_filing_period(filing_text)
    company_name = market_metrics.get("company_name") or ticker

    # Placeholder until Agents 1, 2, and 3 (LangGraph + Ollama) are wired in:
    rev_hits = retriever.search("revenue from operations net profit", top_k=2)
    ratios: list[FinancialRatio] = []
    if market_metrics.get("pe_ratio") is not None:
        pe_val = round(float(market_metrics["pe_ratio"]), 2)
        ratios.append(
            FinancialRatio(
                name="P/E Ratio",
                value=pe_val,
                display_value=f"{pe_val:.2f}x",
                unit="x",
                period=filing_period,
                benchmark_value=24.0,
                status="watch" if pe_val > 35 else "healthy",
                citation=_fallback_citation(rev_hits or chunks, "Income Statement"),
            )
        )

    anomalies: list[BalanceSheetAnomaly] = []
    verification = verify_citations(chunks, ratios, anomalies)

    memo = InvestmentMemo(
        executive_summary=f"Initial retrieval pipeline run for {company_name} ({ticker}) for {filing_period}.",
        bull_case=["Hybrid retrieval and citation verification active."],
        bear_case=["LLM ratio extraction and anomaly agents pending integration."],
        key_risks=["Verify full balance sheet and cash flow availability in quarterly filing."],
        verdict="WATCH",
        confidence_score=0.5,
    )

    return AnalysisResult(
        ticker=ticker,
        company_name=company_name,
        market=market,
        filing_period=filing_period,
        engine_mode="local_langgraph",
        ratios=ratios,
        anomalies=anomalies,
        investment_memo=memo,
        verification=verification,
    )