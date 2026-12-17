"""API & Bridge tests for Part 3 using FastAPI TestClient (offline via monkeypatch)."""

import sys
import types

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import (
    AnalysisResult,
    ComparisonResponse,
    FilingDocument,
    InvestmentMemo,
    MarketQuote,
    PricePoint,
    VerificationReport,
)
from app.services import analyzer_bridge, job_store

client = TestClient(app)


def _sample_quote(ticker: str = "AAPL", market: str = "SEC") -> MarketQuote:
    return MarketQuote(
        ticker=ticker,
        company_name="Apple Inc." if ticker == "AAPL" else "TCS Ltd",
        market=market,  # type: ignore[arg-type]
        currency="USD" if market == "SEC" else "INR",
        current_price=225.5,
        previous_close=220.0,
        change_percent=2.5,
        market_cap=3_400_000_000_000,
        pe_ratio=31.2,
        debt_to_equity=1.45,
        roe=0.28,
        profit_margin=0.24,
        revenue_growth=0.07,
        history=[PricePoint(date="2026-10-01", close=220.0, volume=10000)],
    )


def _sample_filing(ticker: str = "AAPL", market: str = "SEC") -> FilingDocument:
    return FilingDocument(
        ticker=ticker,
        company_name="Apple Inc.",
        market=market,  # type: ignore[arg-type]
        form_type="10-Q",
        filing_date="2026-11-01",
        source_url="https://www.sec.gov/example",
        total_pages=2,
        text_with_pages=(
            "--- PAGE 1 ---\n"
            "Total net sales increased 7% year over year driven by Services growth.\n\n"
            "--- PAGE 2 ---\n"
            "Total debt stood at $104.6 billion with strong operating cash flow."
        ),
    )


def test_health_endpoint(monkeypatch):
    monkeypatch.setattr("app.main.settings.ai_engine_mode", "demo")
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["ai_engine_mode"] == "demo"


def test_market_endpoints(monkeypatch):
    monkeypatch.setattr(
        "app.routers.market.fetch_market_quote",
        lambda ticker, market="SEC", history_period="3mo": _sample_quote(ticker.upper(), market),
    )
    monkeypatch.setattr(
        "app.routers.market.compare_tickers",
        lambda tickers, market="SEC": ComparisonResponse(
            quotes=[_sample_quote(t.upper(), market) for t in tickers],
            failed_tickers=[],
        ),
    )

    q_resp = client.get("/api/market/quote?ticker=AAPL&market=SEC")
    assert q_resp.status_code == 200
    assert q_resp.json()["current_price"] == 225.5

    c_resp = client.get("/api/market/compare?tickers=AAPL,MSFT&market=SEC")
    assert c_resp.status_code == 200
    assert len(c_resp.json()["quotes"]) == 2


def test_filings_endpoints(monkeypatch):
    monkeypatch.setattr(
        "app.routers.filings.fetch_latest_filing",
        lambda ticker, market="SEC": _sample_filing(ticker.upper(), market),
    )

    resp = client.get("/api/filings/fetch?ticker=AAPL&market=SEC")
    assert resp.status_code == 200
    assert resp.json()["form_type"] == "10-Q"

    bad_upload = client.post(
        "/api/filings/upload",
        data={"ticker": "TCS", "market": "NSE"},
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )
    assert bad_upload.status_code == 400


def test_analyze_sync_and_async_job(monkeypatch):
    monkeypatch.setattr(analyzer_bridge.settings, "ai_engine_mode", "demo")
    monkeypatch.setattr(
        job_store,
        "fetch_market_quote",
        lambda ticker, market="SEC", history_period="3mo": _sample_quote(ticker, market),
    )
    monkeypatch.setattr(
        job_store,
        "fetch_latest_filing",
        lambda ticker, market="SEC": _sample_filing(ticker, market),
    )

    sync_resp = client.post("/api/analyze", json={"ticker": "AAPL", "market": "SEC"})
    assert sync_resp.status_code == 200
    data = sync_resp.json()
    assert data["engine_mode"] == "demo"
    assert len(data["ratios"]) == 5
    assert data["ratios"][0]["citation"]["page_number"] >= 1
    assert any("Elevated Financial Leverage" in a["title"] for a in data["anomalies"])

    start_resp = client.post("/api/analyze/start", json={"ticker": "AAPL", "market": "SEC"})
    assert start_resp.status_code == 200
    job_id = start_resp.json()["job_id"]

    status_resp = client.get(f"/api/analyze/status/{job_id}")
    assert status_resp.status_code == 200
    job_data = status_resp.json()
    assert job_data["status"] == "completed"
    assert job_data["progress"] == 100
    assert job_data["result"]["ticker"] == "AAPL"

    missing_resp = client.get("/api/analyze/status/doesnotexist")
    assert missing_resp.status_code == 404


def test_cancel_analysis_job_endpoint():
    job = job_store.create_job("TCS.NS", "NSE")
    cancel_resp = client.post(f"/api/analyze/cancel/{job.job_id}")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"
    assert job_store.is_job_cancelled(job.job_id) is True

    missing_cancel = client.post("/api/analyze/cancel/doesnotexist")
    assert missing_cancel.status_code == 404


def test_bridge_local_langgraph_mode(monkeypatch):
    monkeypatch.setattr(analyzer_bridge.settings, "ai_engine_mode", "local_langgraph")

    # Simulate Person A's module plugged into backend/ai_engine/pipeline.py
    fake_module = types.ModuleType("ai_engine.pipeline")

    def fake_run_due_diligence(ticker, market, filing_text, market_metrics):
        return AnalysisResult(
            ticker=ticker,
            company_name="Plugged AI Corp",
            market=market,
            filing_period="Q4 2025",
            engine_mode="local_langgraph",
            ratios=[],
            anomalies=[],
            investment_memo=InvestmentMemo(
                executive_summary="Generated by Person A's local LangGraph pipeline.",
                verdict="BUY",
                confidence_score=0.91,
            ),
            verification=VerificationReport(
                total_claims=0,
                verified_claims=0,
                unverified_claims=0,
                hallucination_rate=0.0,
                citation_coverage=1.0,
            ),
        )

    fake_module.run_due_diligence = fake_run_due_diligence  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ai_engine.pipeline", fake_module)

    res = analyzer_bridge.analyze_with_bridge(
        ticker="AAPL",
        market="SEC",
        filing_text="--- PAGE 1 ---\nSample text.",
        market_metrics={"company_name": "Apple Inc."},
    )
    assert res.engine_mode == "local_langgraph"
    assert res.investment_memo.verdict == "BUY"
