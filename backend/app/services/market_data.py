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


_KNOWN_COMPANIES: dict[str, str] = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "NVDA": "NVIDIA Corporation",
    "GOOGL": "Alphabet Inc.",
    "AMZN": "Amazon.com, Inc.",
    "META": "Meta Platforms, Inc.",
    "TCS.NS": "Tata Consultancy Services Limited",
    "RELIANCE.NS": "Reliance Industries Limited",
    "INFY.NS": "Infosys Limited",
    "WIPRO.NS": "Wipro Limited",
    "HDFCBANK.NS": "HDFC Bank Limited",
    "ICICIBANK.NS": "ICICI Bank Limited",
}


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


def _read_fast_info(yf_ticker: yf.Ticker) -> dict[str, object]:
    """Read Yahoo's lightweight fast_info (often succeeds on cloud IPs when .info is blocked)."""
    out: dict[str, object] = {}
    try:
        fi = yf_ticker.fast_info
        if fi is None:
            return out
        for key in (
            "lastPrice",
            "previousClose",
            "marketCap",
            "yearHigh",
            "yearLow",
            "currency",
            "shares",
        ):
            try:
                val = fi[key] if hasattr(fi, "__getitem__") else getattr(fi, key, None)
            except Exception:
                val = None
            if val is not None:
                out[key] = val
    except Exception:
        pass
    return out


def _first_row_series(df: object, candidates: tuple[str, ...]):
    if df is None or getattr(df, "empty", True):
        return None
    for name in candidates:
        if name in df.index:  # type: ignore[operator]
            series = df.loc[name].dropna()  # type: ignore[index]
            if len(series) > 0:
                return series
    return None


def _compute_statement_ratios(
    yf_ticker: yf.Ticker,
    market_cap: Optional[float],
) -> dict[str, Optional[float]]:
    """Derive core valuation and profitability ratios from quarterly financial tables."""
    derived: dict[str, Optional[float]] = {
        "pe_ratio": None,
        "price_to_book": None,
        "debt_to_equity": None,
        "roe": None,
        "profit_margin": None,
        "revenue_growth": None,
    }
    try:
        inc = yf_ticker.quarterly_income_stmt
    except Exception:
        inc = None
    try:
        bs = yf_ticker.quarterly_balance_sheet
    except Exception:
        bs = None

    rev_s = _first_row_series(inc, ("Total Revenue", "Operating Revenue"))
    ni_s = _first_row_series(inc, ("Net Income", "Net Income Common Stockholders"))
    debt_s = _first_row_series(bs, ("Total Debt", "Long Term Debt And Capital Lease Obligation"))
    eq_s = _first_row_series(
        bs,
        ("Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"),
    )

    ttm_ni: Optional[float] = None
    if ni_s is not None:
        if len(ni_s) >= 4:
            ttm_ni = _safe_float(ni_s.iloc[:4].sum())
        else:
            latest_ni = _safe_float(ni_s.iloc[0])
            ttm_ni = latest_ni * 4.0 if latest_ni is not None else None

    if rev_s is not None and ni_s is not None:
        latest_rev = _safe_float(rev_s.iloc[0])
        latest_ni = _safe_float(ni_s.iloc[0])
        if latest_rev not in (None, 0) and latest_ni is not None:
            derived["profit_margin"] = round(latest_ni / latest_rev, 4)

    if rev_s is not None and len(rev_s) >= 2:
        curr_rev = _safe_float(rev_s.iloc[0])
        comp_idx = 4 if len(rev_s) >= 5 else 1
        prev_rev = _safe_float(rev_s.iloc[comp_idx])
        if curr_rev is not None and prev_rev not in (None, 0):
            derived["revenue_growth"] = round((curr_rev - prev_rev) / abs(prev_rev), 4)

    latest_eq = _safe_float(eq_s.iloc[0]) if eq_s is not None else None
    latest_debt = _safe_float(debt_s.iloc[0]) if debt_s is not None else None

    if latest_debt is not None and latest_eq not in (None, 0):
        derived["debt_to_equity"] = round(latest_debt / latest_eq, 3)

    if ttm_ni is not None and latest_eq not in (None, 0):
        derived["roe"] = round(ttm_ni / latest_eq, 4)

    if market_cap is not None and ttm_ni is not None and ttm_ni > 0:
        derived["pe_ratio"] = round(market_cap / ttm_ni, 2)

    if market_cap is not None and latest_eq is not None and latest_eq > 0:
        derived["price_to_book"] = round(market_cap / latest_eq, 2)

    return derived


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

    fast = _read_fast_info(yf_ticker)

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

    current_price = _safe_float(
        info.get("currentPrice") or info.get("regularMarketPrice") or fast.get("lastPrice")
    )
    if current_price is None and history:
        current_price = history[-1].close

    previous_close = _safe_float(
        info.get("previousClose")
        or info.get("regularMarketPreviousClose")
        or fast.get("previousClose")
    )
    if previous_close is None and len(history) >= 2:
        previous_close = history[-2].close

    if current_price is None and not info.get("shortName") and not info.get("longName"):
        raise ValueError(f"Could not find market data for ticker '{symbol}'.")

    market_cap = _safe_float(info.get("marketCap") or fast.get("marketCap"))
    if market_cap is None and current_price is not None:
        shares = _safe_float(fast.get("shares"))
        if shares is not None:
            market_cap = round(current_price * shares, 2)

    # yfinance reports debtToEquity as a percentage (e.g. 145.0 means 1.45x)
    raw_dte = _safe_float(info.get("debtToEquity"))
    debt_to_equity = round(raw_dte / 100.0, 3) if raw_dte is not None else None
    pe_ratio = _safe_float(info.get("trailingPE"))
    price_to_book = _safe_float(info.get("priceToBook"))
    roe = _safe_float(info.get("returnOnEquity"))
    profit_margin = _safe_float(info.get("profitMargins"))
    revenue_growth = _safe_float(info.get("revenueGrowth"))

    # If Yahoo blocked .info on a cloud IP, derive missing ratios from quarterly statements
    if any(v is None for v in (pe_ratio, roe, profit_margin, debt_to_equity, price_to_book)):
        derived = _compute_statement_ratios(yf_ticker, market_cap)
        pe_ratio = pe_ratio if pe_ratio is not None else derived["pe_ratio"]
        price_to_book = price_to_book if price_to_book is not None else derived["price_to_book"]
        debt_to_equity = debt_to_equity if debt_to_equity is not None else derived["debt_to_equity"]
        roe = roe if roe is not None else derived["roe"]
        profit_margin = profit_margin if profit_margin is not None else derived["profit_margin"]
        revenue_growth = revenue_growth if revenue_growth is not None else derived["revenue_growth"]

    fifty_two_high = _safe_float(info.get("fiftyTwoWeekHigh") or fast.get("yearHigh"))
    fifty_two_low = _safe_float(info.get("fiftyTwoWeekLow") or fast.get("yearLow"))

    default_currency = "INR" if symbol.endswith((".NS", ".BO")) else "USD"
    company_name = (
        info.get("longName")
        or info.get("shortName")
        or _KNOWN_COMPANIES.get(symbol)
        or symbol
    )

    return MarketQuote(
        ticker=symbol,
        company_name=company_name,
        market=market,
        currency=str(info.get("currency") or fast.get("currency") or default_currency),
        current_price=round(current_price, 2) if current_price is not None else None,
        previous_close=round(previous_close, 2) if previous_close is not None else None,
        change_percent=_compute_change_percent(current_price, previous_close),
        market_cap=market_cap,
        pe_ratio=pe_ratio,
        forward_pe=_safe_float(info.get("forwardPE")),
        price_to_book=price_to_book,
        debt_to_equity=debt_to_equity,
        roe=roe,
        profit_margin=profit_margin,
        revenue_growth=revenue_growth,
        fifty_two_week_high=round(fifty_two_high, 2) if fifty_two_high is not None else None,
        fifty_two_week_low=round(fifty_two_low, 2) if fifty_two_low is not None else None,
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
