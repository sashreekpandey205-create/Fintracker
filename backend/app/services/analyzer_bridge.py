"""
AI Bridge connecting Person B's FastAPI backend to Person A's 3-agent pipeline.

Controlled by `AI_ENGINE_MODE` in backend/.env:
- "mock": Returns realistic, filing-grounded AnalysisResult for fast UI/API testing.
- "local_langgraph": Calls Person A's `ai_engine.pipeline.run_due_diligence(...)`.
"""

import re
from typing import Optional

from app.config import settings
from app.schemas.analysis import (
    AnalysisResult,
    BalanceSheetAnomaly,
    Citation,
    FinancialRatio,
    InvestmentMemo,
    MarketType,
    VerificationReport,
)


def _extract_page_snippets(filing_text: str) -> list[tuple[int, str]]:
    """Parse '--- PAGE N ---' blocks so mock citations quote real lines from the filing."""
    pattern = re.compile(r"---\s*PAGE\s+(\d+)\s*---\s*\n(.*?)(?=---\s*PAGE\s+\d+\s*---|\Z)", re.DOTALL)
    snippets: list[tuple[int, str]] = []
    for match in pattern.finditer(filing_text):
        page_num = int(match.group(1))
        body_lines = [line.strip() for line in match.group(2).splitlines() if len(line.strip()) > 20]
        if body_lines:
            snippets.append((page_num, body_lines[0][:220]))

    if not snippets and filing_text.strip():
        first_line = filing_text.strip().splitlines()[0][:220]
        snippets.append((1, first_line))
    return snippets


def _pick_citation(snippets: list[tuple[int, str]], index: int, section: str) -> Citation:
    if not snippets:
        return Citation(
            page_number=1,
            section=section,
            quote="Financial statement summary extracted for due diligence review.",
        )
    page_num, quote = snippets[index % len(snippets)]
    return Citation(page_number=page_num, section=section, quote=quote)


def _build_mock_ratios(
    market_metrics: dict,
    period: str,
    snippets: list[tuple[int, str]],
) -> list[FinancialRatio]:
    pe = market_metrics.get("pe_ratio")
    dte = market_metrics.get("debt_to_equity")
    roe = market_metrics.get("roe")
    margin = market_metrics.get("profit_margin")
    rev_growth = market_metrics.get("revenue_growth")

    ratios: list[FinancialRatio] = []

    pe_val = round(float(pe), 2) if pe is not None else 22.4
    ratios.append(
        FinancialRatio(
            name="P/E Ratio",
            value=pe_val,
            display_value=f"{pe_val:.2f}x",
            unit="x",
            period=period,
            benchmark_value=24.0,
            status="watch" if pe_val > 35 else "healthy",
            citation=_pick_citation(snippets, 0, "Valuation & Earnings"),
        )
    )

    dte_val = round(float(dte), 2) if dte is not None else 0.85
    ratios.append(
        FinancialRatio(
            name="Debt-to-Equity",
            value=dte_val,
            display_value=f"{dte_val:.2f}x",
            unit="x",
            period=period,
            benchmark_value=1.0,
            status="risk" if dte_val > 1.8 else ("watch" if dte_val > 1.1 else "healthy"),
            citation=_pick_citation(snippets, 1, "Consolidated Balance Sheet"),
        )
    )

    roe_pct = round(float(roe) * 100.0, 2) if roe is not None else 18.2
    ratios.append(
        FinancialRatio(
            name="Return on Equity (ROE)",
            value=roe_pct,
            display_value=f"{roe_pct:.1f}%",
            unit="%",
            period=period,
            benchmark_value=15.0,
            status="healthy" if roe_pct >= 15.0 else "watch",
            citation=_pick_citation(snippets, 2, "Shareholders' Equity & Returns"),
        )
    )

    margin_pct = round(float(margin) * 100.0, 2) if margin is not None else 14.5
    ratios.append(
        FinancialRatio(
            name="Net Profit Margin",
            value=margin_pct,
            display_value=f"{margin_pct:.1f}%",
            unit="%",
            period=period,
            benchmark_value=12.0,
            status="healthy" if margin_pct >= 10.0 else "watch",
            citation=_pick_citation(snippets, 3, "Consolidated Income Statement"),
        )
    )

    growth_pct = round(float(rev_growth) * 100.0, 2) if rev_growth is not None else 8.4
    ratios.append(
        FinancialRatio(
            name="Revenue Growth (YoY)",
            value=growth_pct,
            display_value=f"{growth_pct:.1f}%",
            unit="%",
            period=period,
            benchmark_value=10.0,
            status="healthy" if growth_pct >= 5.0 else "watch",
            citation=_pick_citation(snippets, 4, "MD&A Revenue Breakdown"),
        )
    )

    return ratios


def _build_mock_anomalies(
    ratios: list[FinancialRatio],
    snippets: list[tuple[int, str]],
) -> list[BalanceSheetAnomaly]:
    anomalies: list[BalanceSheetAnomaly] = []

    dte_ratio = next((r for r in ratios if r.name == "Debt-to-Equity"), None)
    if dte_ratio and dte_ratio.value is not None and dte_ratio.value > 1.2:
        anomalies.append(
            BalanceSheetAnomaly(
                title="Elevated Financial Leverage vs. Sector Benchmark",
                severity="high" if dte_ratio.value > 1.8 else "medium",
                category="Leverage",
                explanation=(
                    f"Debt-to-Equity stands at {dte_ratio.display_value}, exceeding the 1.00x "
                    "peer benchmark and increasing interest-coverage sensitivity."
                ),
                metric_involved="Debt-to-Equity",
                citation=_pick_citation(snippets, 1, "Long-Term & Short-Term Debt"),
            )
        )

    anomalies.append(
        BalanceSheetAnomaly(
            title="Working Capital & Receivables Timing Check",
            severity="low",
            category="Working Capital",
            explanation=(
                "Verify quarter-end accounts receivable collections against operating cash flow "
                "to confirm revenue quality (mock placeholder until Person A's Agent 2 connects)."
            ),
            metric_involved="Accounts Receivable / Operating Cash Flow",
            citation=_pick_citation(snippets, 2, "Cash Flow & Working Capital"),
        )
    )

    return anomalies


def _run_mock_pipeline(
    ticker: str,
    market: MarketType,
    filing_text: str,
    market_metrics: dict,
    filing_period: str,
) -> AnalysisResult:
    snippets = _extract_page_snippets(filing_text)
    company_name = market_metrics.get("company_name") or ticker
    ratios = _build_mock_ratios(market_metrics, filing_period, snippets)
    anomalies = _build_mock_anomalies(ratios, snippets)

    healthy_count = sum(1 for r in ratios if r.status == "healthy")
    verdict = "BUY" if healthy_count >= 4 else ("HOLD" if healthy_count >= 2 else "WATCH")
    confidence = round(0.68 + (0.04 * healthy_count), 2)

    memo = InvestmentMemo(
        executive_summary=(
            f"[Mock AI Preview] {company_name} ({ticker}) shows {healthy_count}/{len(ratios)} "
            f"core ratios in healthy territory for {filing_period}. Connect Person A's local "
            "LangGraph + Ollama pipeline in AI_ENGINE_MODE=local_langgraph for full filing synthesis."
        ),
        bull_case=[
            f"Profitability remains solid with Net Profit Margin at {ratios[3].display_value}.",
            f"Return on Equity ({ratios[2].display_value}) tracks above the 15.0% benchmark.",
        ],
        bear_case=[
            f"Valuation multiple stands at {ratios[0].display_value} P/E against a 24.0x peer baseline.",
            "Mock adapter is active; deep footnote & off-balance-sheet checks require Agent 2.",
        ],
        key_risks=[
            "Macro demand slowdown impacting top-line growth",
            "Refinancing or interest-rate pressure on short-term liabilities",
        ],
        verdict=verdict,
        confidence_score=min(confidence, 0.95),
    )

    total_claims = len(ratios) + len(anomalies)
    verification = VerificationReport(
        total_claims=total_claims,
        verified_claims=total_claims,
        unverified_claims=0,
        hallucination_rate=0.0,
        citation_coverage=1.0,
        notes=[
            "Mock mode grounded citations to extracted '--- PAGE N ---' snippets.",
            "Switch AI_ENGINE_MODE=local_langgraph once backend/ai_engine/pipeline.py is ready.",
        ],
    )

    return AnalysisResult(
        ticker=ticker,
        company_name=company_name,
        market=market,
        filing_period=filing_period,
        engine_mode="mock",
        ratios=ratios,
        anomalies=anomalies,
        investment_memo=memo,
        verification=verification,
    )


def analyze_with_bridge(
    ticker: str,
    market: MarketType,
    filing_text: str,
    market_metrics: dict,
    filing_period: Optional[str] = None,
) -> AnalysisResult:
    """Route analysis either to Person A's local LangGraph pipeline or the Mock Adapter."""
    period_label = filing_period or "Latest Quarter"

    if settings.ai_engine_mode == "local_langgraph":
        try:
            from ai_engine.pipeline import run_due_diligence  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "AI_ENGINE_MODE is set to 'local_langgraph', but backend/ai_engine/pipeline.py "
                "with run_due_diligence(...) was not found yet."
            ) from exc

        result = run_due_diligence(
            ticker=ticker,
            market=market,
            filing_text=filing_text,
            market_metrics=market_metrics,
        )
        return AnalysisResult.model_validate(result)

    return _run_mock_pipeline(
        ticker=ticker,
        market=market,
        filing_text=filing_text,
        market_metrics=market_metrics,
        filing_period=period_label,
    )
