"""Unit tests for Part 2: market_data and filings services (offline via mocks)."""

import httpx
import pandas as pd
import pytest

from app.services import filings, market_data


def test_normalize_ticker():
    assert market_data.normalize_ticker("aapl", "SEC") == "AAPL"
    assert market_data.normalize_ticker("reliance", "NSE") == "RELIANCE.NS"
    assert market_data.normalize_ticker("TCS.NS", "NSE") == "TCS.NS"
    assert market_data.normalize_ticker("INFY.BO", "NSE") == "INFY.BO"

    with pytest.raises(ValueError):
        market_data.normalize_ticker("   ", "SEC")


def test_fetch_market_quote_and_compare(monkeypatch):
    class FakeTicker:
        def __init__(self, symbol: str):
            self.symbol = symbol
            if symbol == "BADTICKER":
                self.info = {}
            else:
                self.info = {
                    "longName": f"{symbol} Corp",
                    "currency": "INR" if symbol.endswith(".NS") else "USD",
                    "currentPrice": 200.0,
                    "previousClose": 190.0,
                    "marketCap": 1_000_000_000,
                    "trailingPE": 25.5,
                    "debtToEquity": 140.0,  # yfinance reports % -> expect 1.4x
                    "returnOnEquity": 0.22,
                }

        def history(self, period: str = "3mo"):
            if self.symbol == "BADTICKER":
                return pd.DataFrame()
            dates = pd.to_datetime(["2026-10-01", "2026-10-02"])
            return pd.DataFrame(
                {"Close": [190.0, 200.0], "Volume": [1000, 1500]},
                index=dates,
            )

    monkeypatch.setattr(market_data.yf, "Ticker", FakeTicker)

    quote = market_data.fetch_market_quote("TCS", market="NSE")
    assert quote.ticker == "TCS.NS"
    assert quote.currency == "INR"
    assert quote.debt_to_equity == 1.4
    assert quote.change_percent == 5.26
    assert len(quote.history) == 2

    comp = market_data.compare_tickers(["AAPL", "BADTICKER"], market="SEC")
    assert len(comp.quotes) == 1
    assert comp.quotes[0].ticker == "AAPL"
    assert comp.failed_tickers == ["BADTICKER"]


def test_html_to_paged_text_preserves_tables_and_pages():
    sample_html = """
    <html>
      <head><script>console.log("ignore")</script></head>
      <body>
        <h1>Consolidated Balance Sheet</h1>
        <table>
          <tr><th>Metric</th><th>2025</th></tr>
          <tr><td>Total Debt</td><td>$104.6B</td></tr>
        </table>
      </body>
    </html>
    """
    text, pages = filings.html_to_paged_text(sample_html, chars_per_page=80)
    assert "--- PAGE 1 ---" in text
    assert "Total Debt | $104.6B" in text
    assert "ignore" not in text
    assert pages >= 1


def test_fetch_sec_latest_filing_mocked():
    filings._SEC_CIK_CACHE.clear()

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "company_tickers.json" in url:
            return httpx.Response(
                200,
                json={"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}},
            )
        if "CIK0000320193.json" in url:
            return httpx.Response(
                200,
                json={
                    "name": "Apple Inc.",
                    "filings": {
                        "recent": {
                            "form": ["8-K", "10-Q"],
                            "accessionNumber": ["0000320193-26-000001", "0000320193-26-000010"],
                            "filingDate": ["2026-10-01", "2026-11-01"],
                            "primaryDocument": ["a8k.htm", "aapl10q.htm"],
                        }
                    },
                },
            )
        if "aapl10q.htm" in url:
            return httpx.Response(
                200,
                text="<html><body><p>Revenue was $94.9 billion.</p></body></html>",
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        doc = filings.fetch_sec_latest_filing("AAPL", client=client)

    assert doc.ticker == "AAPL"
    assert doc.form_type == "10-Q"
    assert doc.filing_date == "2026-11-01"
    assert "--- PAGE 1 ---" in doc.text_with_pages
    assert "Revenue was $94.9 billion." in doc.text_with_pages


def test_score_nse_announcement_prefers_financial_results():
    presentation = {
        "attchmntFile": "https://example.com/pres.pdf",
        "desc": "Investor Presentation on Q2 Financial Results",
    }
    intimation = {
        "attchmntFile": "https://example.com/notice.pdf",
        "desc": "Intimation of Board Meeting for Financial Results",
    }
    results_pdf = {
        "attchmntFile": "https://example.com/results.pdf",
        "desc": "Unaudited Consolidated Financial Results for Q2 FY26",
    }

    assert filings._score_nse_announcement(presentation) < 0
    assert filings._score_nse_announcement(intimation) < 0
    assert filings._score_nse_announcement(results_pdf) > 0


def test_clean_pdf_page_text_strips_control_chars_and_spaces():
    raw = "Revenue\x00   was   INR\t\t4,210 Cr\n\n\n\nNet Profit 512 Cr"
    cleaned = filings._clean_pdf_page_text(raw)
    assert "\x00" not in cleaned
    assert "   " not in cleaned
    assert "\n\n\n" not in cleaned
    assert "Revenue was INR 4,210 Cr" in cleaned


def test_fetch_market_quote_cloud_fallback_when_info_blocked(monkeypatch):
    class BlockedInfoTicker:
        def __init__(self, symbol: str):
            self.symbol = symbol
            self.info = {}
            self.fast_info = {
                "lastPrice": 340.0,
                "previousClose": 335.0,
                "marketCap": 5_000_000_000_000.0,
                "yearHigh": 360.0,
                "yearLow": 240.0,
                "currency": "USD",
            }
            self.quarterly_income_stmt = pd.DataFrame(
                {
                    "2026-09-30": [100_000_000_000.0, 25_000_000_000.0],
                    "2026-06-30": [90_000_000_000.0, 22_000_000_000.0],
                    "2026-03-31": [95_000_000_000.0, 23_000_000_000.0],
                    "2025-12-31": [115_000_000_000.0, 30_000_000_000.0],
                },
                index=["Total Revenue", "Net Income"],
            )
            self.quarterly_balance_sheet = pd.DataFrame(
                {
                    "2026-09-30": [80_000_000_000.0, 100_000_000_000.0],
                },
                index=["Total Debt", "Stockholders Equity"],
            )

        def history(self, period: str = "3mo"):
            dates = pd.to_datetime(["2026-12-19", "2026-12-20"])
            return pd.DataFrame({"Close": [335.0, 340.0], "Volume": [100, 200]}, index=dates)

    monkeypatch.setattr(market_data.yf, "Ticker", BlockedInfoTicker)

    quote = market_data.fetch_market_quote("AAPL", market="SEC")
    assert quote.company_name == "Apple Inc."
    assert quote.market_cap == 5_000_000_000_000.0
    assert quote.fifty_two_week_high == 360.0
    assert quote.fifty_two_week_low == 240.0
    assert quote.pe_ratio == 50.0  # 5T / (25+22+23+30 = 100B)
    assert quote.price_to_book == 50.0
    assert quote.debt_to_equity == 0.8
    assert quote.roe == 1.0
    assert quote.profit_margin == 0.25
