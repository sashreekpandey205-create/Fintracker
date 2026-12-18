"""In-memory job store and background runner for progress polling in the Next.js UI."""

from threading import Lock
from uuid import uuid4

from app.schemas.analysis import AnalysisResult
from app.schemas.market import AnalysisJobStatus, AnalyzeRequest, JobStage
from app.services.analyzer_bridge import analyze_with_bridge
from app.services.filings import fetch_latest_filing
from app.services.market_data import fetch_market_quote, normalize_ticker

_JOBS: dict[str, AnalysisJobStatus] = {}
_CANCELLED_JOBS: set[str] = set()
_JOBS_LOCK = Lock()
_MAX_STORED_JOBS = 100


def create_job(ticker: str, market: str) -> AnalysisJobStatus:
    """Register a new queued analysis job, cancelling any prior in-flight jobs."""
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
        # Cancel any prior non-terminal jobs so stale requests do not queue behind Ollama
        for existing_id, existing_job in list(_JOBS.items()):
            if existing_job.status not in ("completed", "cancelled", "failed"):
                _CANCELLED_JOBS.add(existing_id)
                _JOBS[existing_id] = existing_job.model_copy(
                    update={
                        "status": "cancelled",
                        "progress": 100,
                        "message": "Cancelled by newer request.",
                    }
                )

        if len(_JOBS) >= _MAX_STORED_JOBS:
            oldest_key = next(iter(_JOBS))
            _JOBS.pop(oldest_key, None)
            _CANCELLED_JOBS.discard(oldest_key)
        _JOBS[job_id] = job
    return job


def cancel_job(job_id: str) -> AnalysisJobStatus | None:
    """Mark an in-flight job as cancelled so it aborts before heavy AI inference."""
    with _JOBS_LOCK:
        existing = _JOBS.get(job_id)
        if existing is None:
            return None
        _CANCELLED_JOBS.add(job_id)
        if existing.status in ("completed", "cancelled", "failed"):
            return existing
        updated = existing.model_copy(
            update={
                "status": "cancelled",
                "progress": 100,
                "message": "Analysis cancelled.",
            }
        )
        _JOBS[job_id] = updated
        return updated


def is_job_cancelled(job_id: str) -> bool:
    """Check whether a job was cancelled by the client or superseded."""
    with _JOBS_LOCK:
        return job_id in _CANCELLED_JOBS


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
    """Background task executing each stage while checking for cancellation."""
    try:
        if is_job_cancelled(job_id):
            return

        symbol = normalize_ticker(req.ticker, req.market)

        update_job(
            job_id,
            status="fetching_market",
            progress=20,
            message=f"Fetching live market price & ratios for {symbol}...",
        )
        quote = fetch_market_quote(symbol, market=req.market)
        if is_job_cancelled(job_id):
            return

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

        if is_job_cancelled(job_id):
            return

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

        if is_job_cancelled(job_id):
            return

        update_job(
            job_id,
            status="completed",
            progress=100,
            message="Due diligence analysis complete.",
            result=result,
        )
    except Exception as exc:
        if is_job_cancelled(job_id):
            return
        update_job(
            job_id,
            status="failed",
            progress=100,
            message="Analysis failed.",
            error=str(exc),
        )
