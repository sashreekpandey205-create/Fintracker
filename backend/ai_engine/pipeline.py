import os
import re
from typing import Any, TypedDict

from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

from .agents.anomaly_hunter import hunt_anomalies
from .agents.extractor import extract_ratios
from .agents.memo_synthesizer import synthesize_memo
from .rag.chunker import Chunk, split_into_pages
from .rag.context import is_boilerplate_chunk
from .rag.hybrid_search import HybridRetriever
from .rag.vector_search import DenseVectorIndex
from .verifier import verify_citations

from app.schemas.analysis import (
    AnalysisResult,
    BalanceSheetAnomaly,
    FinancialRatio,
    InvestmentMemo,
    MarketType,
)

PERIOD_PATTERN = re.compile(
    r"\b(Q[1-4]\s*FY\s*'?\d{2,4}|FY\s*'?\d{2,4}|H[12]\s*FY\s*'?\d{2,4})\b",
    re.IGNORECASE,
)


class AnalysisState(TypedDict, total=False):
    ticker: str
    market: MarketType
    filing_period: str
    market_metrics: dict[str, Any]
    retriever: HybridRetriever
    llm: ChatOllama
    ratios: list[FinancialRatio]
    anomalies: list[BalanceSheetAnomaly]
    memo: InvestmentMemo


def _detect_filing_period(
    text: str,
    form_type: str | None = None,
    filing_date: str | None = None,
) -> str:
    head = (text or "")[:6000]
    match = PERIOD_PATTERN.search(head)
    if match:
        return re.sub(r"\s+", " ", match.group(1).upper())

    match = re.search(
        r"(?:quarterly|fiscal|annual)?\s*period\s+ended\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
        head,
        re.IGNORECASE,
    )
    if match:
        label = f"Period Ended {match.group(1)}"
        return f"{form_type} ({label})" if form_type else label

    if form_type and filing_date:
        return f"{form_type} ({filing_date})"
    if filing_date:
        return str(filing_date)
    return "Latest Quarter"


def _build_agent_graph():
    def run_extractor(state: AnalysisState) -> dict[str, object]:
        return {
            "ratios": extract_ratios(
                state["llm"],
                state["retriever"],
                state["ticker"],
                state["filing_period"],
            )
        }

    def run_anomaly_hunter(state: AnalysisState) -> dict[str, object]:
        return {
            "anomalies": hunt_anomalies(
                state["llm"],
                state["retriever"],
                state["ratios"],
                state["ticker"],
                state["filing_period"],
            )
        }

    def run_memo_synthesizer(state: AnalysisState) -> dict[str, object]:
        return {
            "memo": synthesize_memo(
                state["llm"],
                state["ticker"],
                state["market"],
                state["filing_period"],
                state["market_metrics"],
                state["ratios"],
                state["anomalies"],
            )
        }

    graph = StateGraph(AnalysisState)
    graph.add_node("extractor", run_extractor)
    graph.add_node("anomaly_hunter", run_anomaly_hunter)
    graph.add_node("memo_synthesizer", run_memo_synthesizer)
    graph.add_edge(START, "extractor")
    graph.add_edge("extractor", "anomaly_hunter")
    graph.add_edge("anomaly_hunter", "memo_synthesizer")
    graph.add_edge("memo_synthesizer", END)
    return graph.compile()


def run_due_diligence(
    ticker: str,
    market: MarketType,
    filing_text: str,
    market_metrics: dict,
    form_type: str | None = None,
    filing_date: str | None = None,
) -> AnalysisResult:
    """Entry point called by backend/app/services/analyzer_bridge.py."""
    chunks = split_into_pages(filing_text)
    if not chunks:
        raise ValueError("Filing text must contain non-empty --- PAGE N --- sections.")

    retrieval_chunks = [chunk for chunk in chunks if not is_boilerplate_chunk(chunk)]
    dense_index = DenseVectorIndex(retrieval_chunks)
    retriever = HybridRetriever(retrieval_chunks, dense_index=dense_index)
    filing_period = _detect_filing_period(filing_text, form_type, filing_date)
    company_name = market_metrics.get("company_name") or ticker

    llm = ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
        temperature=0,
        num_ctx=4096,
    )
    state = _build_agent_graph().invoke(
        {
            "ticker": ticker,
            "market": market,
            "filing_period": filing_period,
            "market_metrics": market_metrics,
            "retriever": retriever,
            "llm": llm,
        }
    )
    ratios = state["ratios"]
    anomalies = state["anomalies"]
    verification = verify_citations(chunks, ratios, anomalies)

    return AnalysisResult(
        ticker=ticker,
        company_name=company_name,
        market=market,
        filing_period=filing_period,
        engine_mode="local_langgraph",
        ratios=ratios,
        anomalies=anomalies,
        investment_memo=state["memo"],
        verification=verification,
    )