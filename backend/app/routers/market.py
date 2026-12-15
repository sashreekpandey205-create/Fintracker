"""Market data endpoints (live quotes and multi-ticker ratio comparisons)."""

from fastapi import APIRouter, HTTPException, Query

from app.schemas.analysis import MarketType
from app.schemas.market import ComparisonResponse, MarketQuote
from app.services.market_data import compare_tickers, fetch_market_quote

router = APIRouter(prefix="/api/market", tags=["Market Data"])


@router.get("/quote", response_model=MarketQuote)
def get_market_quote(
    ticker: str = Query(..., min_length=1, description="Stock ticker, e.g. AAPL or TCS"),
    market: MarketType = Query("SEC", description="Market: SEC (US) or NSE (India)"),
    period: str = Query("3mo", description="Price history window, e.g. 1mo, 3mo, 6mo, 1y"),
) -> MarketQuote:
    """Fetch live price, key valuation/profitability ratios, and historical bars."""
    try:
        return fetch_market_quote(ticker=ticker, market=market, history_period=period)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Market data lookup failed: {exc}") from exc


@router.get("/compare", response_model=ComparisonResponse)
def get_market_comparison(
    tickers: str = Query(..., min_length=1, description="Comma-separated tickers, e.g. AAPL,MSFT"),
    market: MarketType = Query("SEC", description="Market: SEC (US) or NSE (India)"),
) -> ComparisonResponse:
    """Fetch side-by-side live quotes and ratios for interactive dashboard comparisons."""
    ticker_list = [item.strip() for item in tickers.split(",") if item.strip()]
    if not ticker_list:
        raise HTTPException(status_code=400, detail="Provide at least one ticker symbol.")
    if len(ticker_list) > 8:
        raise HTTPException(status_code=400, detail="Compare at most 8 tickers at once.")

    return compare_tickers(ticker_list, market=market)
