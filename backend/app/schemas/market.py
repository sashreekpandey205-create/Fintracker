"""Schemas for Person B's live market data, filing ingestion, and API requests."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from .analysis import AnalysisResult, MarketType


class PricePoint(BaseModel):
    """Single historical price bar for dashboard sparklines/charts."""

    date: str
    close: float
    volume: Optional[int] = None


class MarketQuote(BaseModel):
    """Live snapshot + fundamental ratios fetched via yfinance / NSE."""

    ticker: str
    company_name: str
    market: MarketType
    currency: str
    current_price: Optional[float] = None
    previous_close: Optional[float] = None
    change_percent: Optional[float] = None
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    price_to_book: Optional[float] = None
    debt_to_equity: Optional[float] = None
    roe: Optional[float] = None
    profit_margin: Optional[float] = None
    revenue_growth: Optional[float] = None
    fifty_two_week_high: Optional[float] = None
    fifty_two_week_low: Optional[float] = None
    sector: Optional[str] = None
    history: list[PricePoint] = Field(default_factory=list)
    source: str = "yfinance"


class ComparisonResponse(BaseModel):
    """Side-by-side comparison of multiple tickers for the dashboard."""

    quotes: list[MarketQuote]
    failed_tickers: list[str] = Field(default_factory=list)


class FilingDocument(BaseModel):
    """Extracted SEC EDGAR or NSE filing text tagged with page markers."""

    ticker: str
    company_name: str
    market: MarketType
    form_type: str = Field(..., description="e.g. '10-Q', '10-K', 'NSE-Quarterly', 'Uploaded-PDF'")
    filing_date: str
    source_url: Optional[str] = None
    total_pages: int = Field(..., ge=1)
    text_with_pages: str = Field(
        ...,
        description="Extracted text formatted with '--- PAGE N ---' markers for Person A's RAG",
    )


class AnalyzeRequest(BaseModel):
    """Payload accepted by POST /api/analyze."""

    ticker: str = Field(..., min_length=1, description="e.g. 'AAPL' or 'RELIANCE.NS'")
    market: MarketType = "SEC"
    filing_text: Optional[str] = Field(
        None,
        description="Optional custom filing text; if omitted, backend fetches the latest filing automatically.",
    )
    filing_period: Optional[str] = Field(
        None,
        description="Optional period label such as 'Q3 2025' or 'Q2 FY26'",
    )


JobStage = Literal[
    "queued",
    "fetching_market",
    "fetching_filing",
    "running_agents",
    "completed",
    "cancelled",
    "failed",
]


class AnalysisJobStatus(BaseModel):
    """Progress state polled by the Next.js UI while agents run."""

    job_id: str
    ticker: str
    market: MarketType
    status: JobStage
    progress: int = Field(..., ge=0, le=100)
    message: str
    result: Optional[AnalysisResult] = None
    error: Optional[str] = None
