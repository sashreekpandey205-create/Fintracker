import json
import re
from collections.abc import Mapping
from typing import Any

from langchain_core.language_models import BaseChatModel
from pydantic import ValidationError

from app.schemas.analysis import (
    BalanceSheetAnomaly,
    FinancialRatio,
    InvestmentMemo,
)


_RELEVANT_MARKET_FIELDS = (
    "company_name",
    "currency",
    "current_price",
    "market_cap",
    "pe_ratio",
    "forward_pe",
    "price_to_book",
    "debt_to_equity",
    "roe",
    "profit_margin",
    "revenue_growth",
    "sector",
)


def _normalize_confidence(value: Any, default: float = 0.6) -> float:
    """Coerce model confidence scores onto a strict 0.0 to 1.0 float range."""
    try:
        score = float(value)
    except (TypeError, ValueError):
        return default

    if score < 0.0:
        return 0.0
    if score <= 1.0:
        return round(score, 4)
    if score <= 10.0:
        return round(score / 10.0, 4)
    if score <= 100.0:
        return round(score / 100.0, 4)
    return 1.0


def _extract_json_dict(raw_content: Any) -> dict[str, Any] | None:
    """Extract a dict from a dict payload or JSON text inside a model response."""
    if isinstance(raw_content, dict):
        return dict(raw_content)
    if not isinstance(raw_content, str) or not raw_content.strip():
        return None

    text = raw_content.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    candidate = fenced.group(1) if fenced else text

    try:
        parsed = json.loads(candidate)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                parsed = json.loads(candidate[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _fallback_memo(
    ticker: str,
    market: str,
    filing_period: str,
    ratios: list[FinancialRatio],
    anomalies: list[BalanceSheetAnomaly],
) -> InvestmentMemo:
    """Build a deterministic WATCH/CAUTION memo if structured LLM output fails."""
    verdict = "CAUTION" if len(anomalies) >= 2 else "WATCH"
    return InvestmentMemo(
        executive_summary=(
            f"Preliminary memo for {ticker} ({market}, {filing_period}) based on "
            f"{len(ratios)} extracted ratios and {len(anomalies)} flagged anomalies."
        ),
        bull_case=[f"{r.name}: {r.display_value}" for r in ratios[:3]]
        or ["No verified filing ratios were available in the provided context."],
        bear_case=[f"{a.title} ({a.severity})" for a in anomalies[:3]]
        or ["No filing anomalies were confirmed in the provided context."],
        key_risks=[a.explanation for a in anomalies[:2]]
        or ["Insufficient filing detail to verify cash conversion and leverage."],
        verdict=verdict,
        confidence_score=0.5,
    )


def synthesize_memo(
    llm: BaseChatModel,
    ticker: str,
    market: str,
    filing_period: str,
    market_metrics: Mapping[str, Any],
    ratios: list[FinancialRatio],
    anomalies: list[BalanceSheetAnomaly],
) -> InvestmentMemo:
    """Synthesize a cautious investment memo from the structured evidence."""
    metrics = {
        key: market_metrics[key]
        for key in _RELEVANT_MARKET_FIELDS
        if market_metrics.get(key) is not None
    }
    prompt = f"""Write a concise investment memo for {ticker} ({market}), covering
filing period {filing_period}. Base conclusions only on the evidence below.
Do not invent facts or treat missing data as positive or negative evidence.
Balance the bull case, bear case, and key risks. Use WATCH when evidence is
insufficient or mixed, and calibrate confidence to the strength of the evidence.
IMPORTANT: Set confidence_score as a decimal float between 0.0 and 1.0
(for example 0.72), never an integer scale like 1-5 or 1-10.

MARKET METRICS:
{json.dumps(metrics, ensure_ascii=True, default=str)}

FILING RATIOS:
{json.dumps([ratio.model_dump(mode="json") for ratio in ratios], ensure_ascii=True)}

FILING ANOMALIES:
{json.dumps([anomaly.model_dump(mode="json") for anomaly in anomalies], ensure_ascii=True)}
"""
    try:
        response = llm.with_structured_output(InvestmentMemo, include_raw=True).invoke(prompt)

        if isinstance(response, dict):
            parsed = response.get("parsed")
            if isinstance(parsed, InvestmentMemo):
                parsed.confidence_score = _normalize_confidence(parsed.confidence_score)
                return parsed

            raw_msg = response.get("raw")
            payload = _extract_json_dict(getattr(raw_msg, "content", None))
            if payload is not None:
                payload["confidence_score"] = _normalize_confidence(payload.get("confidence_score"))
                return InvestmentMemo.model_validate(payload)

        if isinstance(response, InvestmentMemo):
            response.confidence_score = _normalize_confidence(response.confidence_score)
            return response
    except (ValidationError, Exception):
        pass

    return _fallback_memo(ticker, market, filing_period, ratios, anomalies)