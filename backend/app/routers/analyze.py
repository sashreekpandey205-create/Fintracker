"""Due diligence analysis endpoints (direct sync + background job polling)."""

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.schemas.analysis import AnalysisResult
from app.schemas.market import AnalysisJobStatus, AnalyzeRequest
from app.services.job_store import (
    cancel_job,
    create_job,
    execute_analysis_pipeline,
    get_job,
    run_analysis_job,
)
from app.services.market_data import normalize_ticker

router = APIRouter(prefix="/api/analyze", tags=["AI Analysis"])


@router.post("", response_model=AnalysisResult)
def analyze_sync(req: AnalyzeRequest) -> AnalysisResult:
    """
    Run market ingestion -> filing extraction -> AI bridge in one request.
    Best for quick API / Swagger testing.
    """
    try:
        return execute_analysis_pipeline(req)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@router.post("/start", response_model=AnalysisJobStatus)
def start_analysis_job(
    req: AnalyzeRequest,
    background_tasks: BackgroundTasks,
) -> AnalysisJobStatus:
    """
    Start an asynchronous analysis job and return a job_id immediately
    so the Next.js UI can poll progress without timing out.
    """
    try:
        symbol = normalize_ticker(req.ticker, req.market)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = create_job(ticker=symbol, market=req.market)
    background_tasks.add_task(run_analysis_job, job.job_id, req)
    return job


@router.get("/status/{job_id}", response_model=AnalysisJobStatus)
def get_analysis_job_status(job_id: str) -> AnalysisJobStatus:
    """Poll the current stage, progress percentage, and final result for a job."""
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job


@router.post("/cancel/{job_id}", response_model=AnalysisJobStatus)
def cancel_analysis_job(job_id: str) -> AnalysisJobStatus:
    """Cancel an in-flight analysis job when the user switches tickers."""
    job = cancel_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job
