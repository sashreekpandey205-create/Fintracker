"""Live market data ingestion using yfinance (supports US SEC & Indian NSE tickers)."""

from typing import Optional

import yfinance as yf

from app.schemas.analysis import MarketType
from app.schemas.market import ComparisonResponse, MarketQuote, PricePoint


def normalize_ticker(ticker: str, market: MarketType = "SEC") -> str:
    """Format ticker symbol for Yahoo Finance (adds .NS for NSE stocks if missing)."""
    cleaned = ticker.strip().upper()
    if not cleaned:
        raise ValueError("Ticker symbol cannot be empty.")

    if market == "NSE" and not (cleaned.endswith(".NS") or cleaned.endswith(".BO")):
        return f"{cleaned}.NS"
    return cleaned


def _safe_float(value: object) -> Optional[float]:
    if value is None:
        return None
    try:
        num = float(value)
        if num != num:  # NaN check
            return None
        return num
    except (TypeError, ValueError):
        return None


def _compute_change_percent(
    current_price: Optional[float],
    previous_close: Optional[float],
) -> Optional[float]:
    if current_price is None or previous_close in (None, 0):
        return None
    return round(((current_price - previous_close) / previous_close) * 100.0, 2)


def fetch_market_quote(
    ticker: str,
    market: MarketType = "SEC",
    history_period: str = "3mo",
) -> MarketQuote:
    """Fetch live snapshot, fundamental ratios, and recent price history from yfinance."""
    symbol = normalize_ticker(ticker, market)
    yf_ticker = yf.Ticker(symbol)

    info: dict = {}
    try:
        info = yf_ticker.info or {}
    except Exception:
        info = {}

    try:
        hist_df = yf_ticker.history(period=history_period)
    except Exception:
        hist_df = None

    history: list[PricePoint] = []
    if hist_df is not None and not hist_df.empty:
        for idx, row in hist_df.iterrows():
            close_val = _safe_float(row.get("Close"))
            if close_val is None:
                continue
            vol_val = _safe_float(row.get("Volume"))
            history.append(
                PricePoint(
                    date=idx.strftime("%Y-%m-%d"),
                    close=round(close_val, 2),
                    volume=int(vol_val) if vol_val is not None else None,
                )
            )

    current_price = _safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
    if current_price is None and history:
        current_price = history[-1].close

    previous_close = _safe_float(info.get("previousClose") or info.get("regularMarketPreviousClose"))
    if previous_close is None and len(history) >= 2:
        previous_close = history[-2].close

    if current_price is None and not info.get("shortName") and not info.get("longName"):
        raise ValueError(f"Could not find market data for ticker '{symbol}'.")

    # yfinance reports debtToEquity as a percentage (e.g. 145.0 means 1.45x)
    raw_dte = _safe_float(info.get("debtToEquity"))
    debt_to_equity = round(raw_dte / 100.0, 3) if raw_dte is not None else None

    default_currency = "INR" if symbol.endswith((".NS", ".BO")) else "USD"

    return MarketQuote(
        ticker=symbol,
        company_name=info.get("longName") or info.get("shortName") or symbol,
        market=market,
        currency=info.get("currency") or default_currency,
        current_price=round(current_price, 2) if current_price is not None else None,
        previous_close=round(previous_close, 2) if previous_close is not None else None,
        change_percent=_compute_change_percent(current_price, previous_close),
        market_cap=_safe_float(info.get("marketCap")),
        pe_ratio=_safe_float(info.get("trailingPE")),
        forward_pe=_safe_float(info.get("forwardPE")),
        price_to_book=_safe_float(info.get("priceToBook")),
        debt_to_equity=debt_to_equity,
        roe=_safe_float(info.get("returnOnEquity")),
        profit_margin=_safe_float(info.get("profitMargins")),
        revenue_growth=_safe_float(info.get("revenueGrowth")),
        fifty_two_week_high=_safe_float(info.get("fiftyTwoWeekHigh")),
        fifty_two_week_low=_safe_float(info.get("fiftyTwoWeekLow")),
        sector=info.get("sector"),
        history=history,
        source="yfinance",
    )


def compare_tickers(
    tickers: list[str],
    market: MarketType = "SEC",
) -> ComparisonResponse:
    """Fetch quotes for multiple tickers so the UI can plot interactive ratio comparisons."""
    quotes: list[MarketQuote] = []
    failed_tickers: list[str] = []

    for raw_ticker in tickers:
        cleaned = raw_ticker.strip()
        if not cleaned:
            continue
        try:
            quotes.append(fetch_market_quote(cleaned, market=market))
        except Exception:
            failed_tickers.append(cleaned.upper())

    return ComparisonResponse(quotes=quotes, failed_tickers=failed_tickers)


def extract_yfinance_statements_text(ticker: str, market: MarketType = "NSE") -> str:
    """
    Build a page-tagged financial statement text block from yfinance tables.
    Useful as an instant fallback when an NSE PDF is not uploaded manually.
    """
    symbol = normalize_ticker(ticker, market)
    yf_ticker = yf.Ticker(symbol)

    sections = [
        ("Income Statement (Quarterly)", yf_ticker.quarterly_income_stmt),
        ("Balance Sheet (Quarterly)", yf_ticker.quarterly_balance_sheet),
        ("Cash Flow Statement (Quarterly)", yf_ticker.quarterly_cashflow),
    ]

    pages: list[str] = []
    for idx, (title, df) in enumerate(sections, start=1):
        if df is not None and not df.empty:
            table_str = df.iloc[:, :4].to_string()
            pages.append(f"--- PAGE {idx} ---\n[{title} - {symbol}]\n{table_str}")

    if not pages:
        raise ValueError(f"No financial statement tables available in yfinance for '{symbol}'.")

    return "\n\n".join(pages)
