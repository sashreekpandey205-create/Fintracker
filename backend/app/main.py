"""FastAPI application entry point for Person B's backend."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import analyze, filings, market

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Person B's Data Pipeline & API Backend for Multi-Agent Financial Due Diligence "
        "(SEC EDGAR + NSE India + AI Bridge)."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(market.router)
app.include_router(filings.router)
app.include_router(analyze.router)


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Verify the backend is running and show which AI engine mode is active."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "ai_engine_mode": settings.ai_engine_mode,
    }
