"""In-memory job store and background runner for progress polling in the Next.js UI."""

from threading import Lock
from uuid import uuid4

from app.schemas.analysis import AnalysisResult
from app.schemas.market import AnalysisJobStatus, AnalyzeRequest, JobStage
from app.services.analyzer_bridge import analyze_with_bridge
from app.services.filings import fetch_latest_filing
from app.services.market_data import fetch_market_quote, normalize_ticker

_JOBS: dict[str, AnalysisJobStatus] = {}
_JOBS_LOCK = Lock()
_MAX_STORED_JOBS = 100


def create_job(ticker: str, market: str) -> AnalysisJobStatus:
    """Register a new queued analysis job and return its initial status."""
    job_id = uuid4().hex[:10]
    job = AnalysisJobStatus(
        job_id=job_id,
        ticker=ticker,
        market=market,  # type: ignore[arg-type]
        status="queued",
        progress=5,
        message="Job queued. Preparing market data lookup...",
    )
    with _JOBS_LOCK:
        if len(_JOBS) >= _MAX_STORED_JOBS:
            oldest_key = next(iter(_JOBS))
            _JOBS.pop(oldest_key, None)
        _JOBS[job_id] = job
    return job


def update_job(
    job_id: str,
    *,
    status: JobStage,
    progress: int,
    message: str,
    result: AnalysisResult | None = None,
    error: str | None = None,
) -> None:
    """Update an existing job's stage and progress safely."""
    with _JOBS_LOCK:
        existing = _JOBS.get(job_id)
        if existing is None:
            return
        _JOBS[job_id] = existing.model_copy(
            update={
                "status": status,
                "progress": progress,
                "message": message,
                "result": result,
                "error": error,
            }
        )


def get_job(job_id: str) -> AnalysisJobStatus | None:
    """Look up a job status by ID."""
    with _JOBS_LOCK:
        return _JOBS.get(job_id)


def execute_analysis_pipeline(req: AnalyzeRequest) -> AnalysisResult:
    """Run the full market -> filing -> AI bridge flow synchronously."""
    symbol = normalize_ticker(req.ticker, req.market)
    quote = fetch_market_quote(symbol, market=req.market)

    if req.filing_text and req.filing_text.strip():
        filing_text = req.filing_text
        period_label = req.filing_period or "Uploaded Filing"
        form_type = None
        filing_date = None
    else:
        filing_doc = fetch_latest_filing(symbol, market=req.market)
        filing_text = filing_doc.text_with_pages
        period_label = req.filing_period or f"{filing_doc.form_type} ({filing_doc.filing_date})"
        form_type = filing_doc.form_type
        filing_date = filing_doc.filing_date

    return analyze_with_bridge(
        ticker=quote.ticker,
        market=req.market,
        filing_text=filing_text,
        market_metrics=quote.model_dump(),
        filing_period=period_label,
        form_type=form_type,
        filing_date=filing_date,
    )


def run_analysis_job(job_id: str, req: AnalyzeRequest) -> None:
    """Background task executing each stage while updating progress for UI polling."""
    try:
        symbol = normalize_ticker(req.ticker, req.market)

        update_job(
            job_id,
            status="fetching_market",
            progress=20,
            message=f"Fetching live market price & ratios for {symbol}...",
        )
        quote = fetch_market_quote(symbol, market=req.market)

        if req.filing_text and req.filing_text.strip():
            filing_text = req.filing_text
            period_label = req.filing_period or "Uploaded Filing"
            form_type = None
            filing_date = None
        else:
            update_job(
                job_id,
                status="fetching_filing",
                progress=45,
                message=f"Downloading & parsing {req.market} filing pages for {symbol}...",
            )
            filing_doc = fetch_latest_filing(symbol, market=req.market)
            filing_text = filing_doc.text_with_pages
            period_label = req.filing_period or f"{filing_doc.form_type} ({filing_doc.filing_date})"
            form_type = filing_doc.form_type
            filing_date = filing_doc.filing_date

        update_job(
            job_id,
            status="running_agents",
            progress=75,
            message="Running 3-agent ratio, anomaly, and memo synthesis...",
        )
        result = analyze_with_bridge(
            ticker=quote.ticker,
            market=req.market,
            filing_text=filing_text,
            market_metrics=quote.model_dump(),
            filing_period=period_label,
            form_type=form_type,
            filing_date=filing_date,
        )

        update_job(
            job_id,
            status="completed",
            progress=100,
            message="Due diligence analysis complete.",
            result=result,
        )
    except Exception as exc:
        update_job(
            job_id,
            status="failed",
            progress=100,
            message="Analysis failed.",
            error=str(exc),
        )
