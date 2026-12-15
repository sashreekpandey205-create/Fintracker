"""Filing ingestion endpoints (SEC EDGAR, NSE, and PDF uploads)."""

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from app.schemas.analysis import MarketType
from app.schemas.market import FilingDocument
from app.services.filings import extract_text_from_pdf_bytes, fetch_latest_filing
from app.services.market_data import normalize_ticker

router = APIRouter(prefix="/api/filings", tags=["Filings"])


@router.get("/fetch", response_model=FilingDocument)
def get_latest_filing(
    ticker: str = Query(..., min_length=1, description="Stock ticker, e.g. AAPL or TCS"),
    market: MarketType = Query("SEC", description="Market: SEC (US) or NSE (India)"),
) -> FilingDocument:
    """Download and extract page-tagged text from the latest SEC or NSE filing."""
    try:
        return fetch_latest_filing(ticker=ticker, market=market)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Filing retrieval failed: {exc}") from exc


@router.post("/upload", response_model=FilingDocument)
async def upload_filing_pdf(
    file: UploadFile = File(..., description="Quarterly/Annual report PDF file"),
    ticker: str = Form(..., min_length=1),
    market: MarketType = Form("NSE"),
    filing_date: str = Form("Uploaded"),
) -> FilingDocument:
    """Extract page-tagged text from a user-uploaded PDF report (ideal for NSE PDFs)."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are supported.")

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")

    try:
        paged_text, total_pages = extract_text_from_pdf_bytes(pdf_bytes)
        symbol = normalize_ticker(ticker, market)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return FilingDocument(
        ticker=symbol,
        company_name=symbol,
        market=market,
        form_type="Uploaded-PDF",
        filing_date=filing_date,
        source_url=None,
        total_pages=total_pages,
        text_with_pages=paged_text,
    )
