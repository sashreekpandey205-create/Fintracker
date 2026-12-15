"""Tests for the shared Pydantic contract (Part 1)."""

import pytest
from pydantic import ValidationError

from app.schemas import (
    AnalysisResult,
    BalanceSheetAnomaly,
    Citation,
    FinancialRatio,
    InvestmentMemo,
    VerificationReport,
)


def test_analysis_result_valid():
    citation = Citation(
        page_number=14,
        section="Consolidated Balance Sheets",
        quote="Total debt was $104.6 billion as of September 28, 2025.",
    )
    ratio = FinancialRatio(
        name="Debt-to-Equity",
        value=1.42,
        display_value="1.42x",
        unit="x",
        period="Q3 2025",
        benchmark_value=1.10,
        status="watch",
        citation=citation,
    )
    anomaly = BalanceSheetAnomaly(
        title="Receivables growing faster than revenue",
        severity="medium",
        category="Working Capital",
        explanation="Accounts receivable rose 18% YoY while revenue grew 6%.",
        metric_involved="Accounts Receivable",
        citation=citation,
    )
    memo = InvestmentMemo(
        executive_summary="Solid margins offset by slightly higher leverage.",
        bull_case=["Strong services recurring revenue"],
        bear_case=["Elevated short-term debt maturities"],
        key_risks=["FX volatility"],
        verdict="HOLD",
        confidence_score=0.84,
    )
    verification = VerificationReport(
        total_claims=4,
        verified_claims=4,
        unverified_claims=0,
        hallucination_rate=0.0,
        citation_coverage=1.0,
    )

    result = AnalysisResult(
        ticker="AAPL",
        company_name="Apple Inc.",
        market="SEC",
        filing_period="Q3 2025",
        ratios=[ratio],
        anomalies=[anomaly],
        investment_memo=memo,
        verification=verification,
    )

    assert result.ticker == "AAPL"
    assert result.engine_mode == "demo"
    assert result.ratios[0].citation.page_number == 14


def test_citation_rejects_invalid_page_and_empty_quote():
    with pytest.raises(ValidationError):
        Citation(page_number=0, quote="Valid quote")

    with pytest.raises(ValidationError):
        Citation(page_number=1, quote="")


def test_confidence_score_bounds():
    with pytest.raises(ValidationError):
        InvestmentMemo(
            executive_summary="Test",
            verdict="BUY",
            confidence_score=1.5,
        )
