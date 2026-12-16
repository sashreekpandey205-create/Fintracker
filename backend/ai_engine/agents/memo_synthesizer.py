import json
from collections.abc import Mapping
from typing import Any

from langchain_core.language_models import BaseChatModel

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

MARKET METRICS:
{json.dumps(metrics, ensure_ascii=True, default=str)}

FILING RATIOS:
{json.dumps([ratio.model_dump(mode="json") for ratio in ratios], ensure_ascii=True)}

FILING ANOMALIES:
{json.dumps([anomaly.model_dump(mode="json") for anomaly in anomalies], ensure_ascii=True)}
"""
    return llm.with_structured_output(InvestmentMemo).invoke(prompt)
