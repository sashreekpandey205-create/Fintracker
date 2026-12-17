"""SEC EDGAR, NSE India, and PDF filing ingestion formatted with page markers."""

from io import BytesIO
import re
from typing import Optional
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import httpx
from pypdf import PdfReader

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from app.config import settings
from app.schemas.market import FilingDocument
from app.services.market_data import extract_yfinance_statements_text, normalize_ticker

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_ARCHIVES_URL = "https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession}/{doc}"

# Simple in-memory cache so we do not re-download SEC's ticker list on every call.
_SEC_CIK_CACHE: dict[str, tuple[str, str]] = {}


def _sec_headers() -> dict[str, str]:
    return {
        "User-Agent": settings.sec_user_agent,
        "Accept-Encoding": "gzip, deflate",
    }


def _clean_pdf_page_text(raw_text: str) -> str:
    """Normalize PDF-extracted text by stripping control characters and collapsing excess spaces."""
    # Remove invisible control chars except newline/tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", raw_text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_text_from_pdf_bytes(
    pdf_bytes: bytes,
    max_pages: int = 60,
) -> tuple[str, int]:
    """Extract text from a PDF file and tag each page with '--- PAGE N ---'."""
    reader = PdfReader(BytesIO(pdf_bytes))
    total_pdf_pages = len(reader.pages)
    if total_pdf_pages == 0:
        raise ValueError("The uploaded PDF contains no pages.")

    pages_out: list[str] = []
    limit = min(total_pdf_pages, max_pages)
    for page_idx in range(limit):
        raw_text = reader.pages[page_idx].extract_text() or ""
        cleaned = _clean_pdf_page_text(raw_text)
        if cleaned:
            pages_out.append(f"--- PAGE {page_idx + 1} ---\n{cleaned}")

    if not pages_out:
        raise ValueError("Could not extract readable text from the PDF (it may be scanned images).")

    return "\n\n".join(pages_out), len(pages_out)


def html_to_paged_text(
    html_content: str,
    chars_per_page: int = 3500,
    max_pages: int = 60,
) -> tuple[str, int]:
    """
    Convert SEC HTML/iXBRL filing into clean table-friendly text split into page chunks.
    Preserves pipe-delimited table rows so Hybrid RAG (BM25 + embeddings) can read numbers.
    """
    soup = BeautifulSoup(html_content, "lxml")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    # Hide inline XBRL metadata blocks that repeat raw XML values
    for hidden in soup.find_all(["ix:header", "ix:hidden"]):
        hidden.decompose()

    for cell in soup.find_all(["td", "th"]):
        cell.append(" | ")
    for block in soup.find_all(["tr", "p", "div", "h1", "h2", "h3", "h4", "li"]):
        block.append("\n")

    raw_text = soup.get_text(separator=" ")
    lines = [re.sub(r"[ \t]+", " ", line).strip(" |") for line in raw_text.splitlines()]
    clean_lines = [line for line in lines if line]
    full_text = "\n".join(clean_lines)

    if not full_text:
        raise ValueError("Filing HTML contained no readable text.")

    pages: list[str] = []
    cursor = 0
    page_num = 1
    while cursor < len(full_text) and page_num <= max_pages:
        end = min(cursor + chars_per_page, len(full_text))
        if end < len(full_text):
            newline_pos = full_text.rfind("\n", cursor, end)
            if newline_pos > cursor + int(chars_per_page * 0.5):
                end = newline_pos
        chunk = full_text[cursor:end].strip()
        if chunk:
            pages.append(f"--- PAGE {page_num} ---\n{chunk}")
            page_num += 1
        cursor = end

    return "\n\n".join(pages), len(pages)


def lookup_sec_cik(
    ticker: str,
    client: Optional[httpx.Client] = None,
) -> tuple[str, str]:
    """Look up a company's 10-digit SEC CIK and official title from SEC EDGAR."""
    symbol = ticker.strip().upper().replace(".", "-")
    if symbol in _SEC_CIK_CACHE:
        return _SEC_CIK_CACHE[symbol]

    owns_client = client is None
    http = client or httpx.Client(headers=_sec_headers(), timeout=20.0, follow_redirects=True)
    try:
        resp = http.get(SEC_TICKERS_URL)
        resp.raise_for_status()
        data = resp.json()
        for entry in data.values():
            entry_ticker = str(entry.get("ticker", "")).upper()
            cik_padded = str(entry.get("cik_str", "")).zfill(10)
            title = str(entry.get("title", entry_ticker))
            _SEC_CIK_CACHE[entry_ticker] = (cik_padded, title)

        if symbol not in _SEC_CIK_CACHE:
            raise ValueError(f"Ticker '{ticker}' was not found in SEC EDGAR company list.")
        return _SEC_CIK_CACHE[symbol]
    finally:
        if owns_client:
            http.close()


def fetch_sec_latest_filing(
    ticker: str,
    form_types: tuple[str, ...] = ("10-Q", "10-K"),
    max_pages: int = 80,
    client: Optional[httpx.Client] = None,
) -> FilingDocument:
    """Download and extract the latest 10-Q or 10-K filing from SEC EDGAR."""
    symbol = normalize_ticker(ticker, market="SEC")
    owns_client = client is None
    http = client or httpx.Client(headers=_sec_headers(), timeout=30.0, follow_redirects=True)

    try:
        cik, company_name = lookup_sec_cik(symbol, client=http)
        sub_resp = http.get(SEC_SUBMISSIONS_URL.format(cik=cik))
        sub_resp.raise_for_status()
        sub_json = sub_resp.json()

        company_name = sub_json.get("name") or company_name
        recent = sub_json.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        filing_dates = recent.get("filingDate", [])
        primary_docs = recent.get("primaryDocument", [])

        selected_idx: Optional[int] = None
        for idx, form in enumerate(forms):
            if form in form_types:
                selected_idx = idx
                break

        if selected_idx is None:
            raise ValueError(f"No recent {form_types} filing found on SEC EDGAR for '{symbol}'.")

        accession_raw = accessions[selected_idx]
        accession_clean = accession_raw.replace("-", "")
        primary_doc = primary_docs[selected_idx]
        filing_date = filing_dates[selected_idx]
        form_type = forms[selected_idx]

        doc_url = SEC_ARCHIVES_URL.format(
            cik_int=int(cik),
            accession=accession_clean,
            doc=primary_doc,
        )
        doc_resp = http.get(doc_url)
        doc_resp.raise_for_status()

        paged_text, total_pages = html_to_paged_text(doc_resp.text, max_pages=max_pages)

        return FilingDocument(
            ticker=symbol,
            company_name=company_name,
            market="SEC",
            form_type=form_type,
            filing_date=filing_date,
            source_url=doc_url,
            total_pages=total_pages,
            text_with_pages=paged_text,
        )
    finally:
        if owns_client:
            http.close()


def _score_nse_announcement(item: dict) -> int:
    """Rank NSE corporate announcements so financial statement PDFs beat notices/presentations."""
    att = str(item.get("attchmntFile") or "").lower()
    if not att.endswith(".pdf"):
        return -100

    desc = str(item.get("desc") or "").lower()
    text = str(item.get("attchmntText") or "").lower()
    combined = f"{desc} {text}"

    # Exclude non-statement disclosures unless nothing else exists
    for negative in (
        "intimation",
        "analyst",
        "investor meet",
        "presentation",
        "transcript",
        "conference call",
        "audio",
        "press release",
        "notice",
    ):
        if negative in combined:
            return -10

    score = 0
    for kw, pts in (
        ("financial result", 5),
        ("unaudited", 4),
        ("audited", 4),
        ("consolidated", 3),
        ("standalone", 3),
        ("statement", 2),
        ("quarter", 2),
        ("result", 1),
    ):
        if kw in combined:
            score += pts
    return score


def fetch_nse_filing(ticker: str, max_pages: int = 60) -> FilingDocument:
    """
    Attempt to fetch the latest NSE corporate financial result PDF.
    Ranks candidate PDFs to prefer actual financial results over meeting notices/presentations.
    Falls back cleanly to structured yfinance quarterly statement tables if unavailable.
    """
    symbol_yf = normalize_ticker(ticker, market="NSE")
    nse_symbol = symbol_yf.replace(".NS", "").replace(".BO", "")

    nse_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.nseindia.com/",
    }

    try:
        with httpx.Client(headers=nse_headers, timeout=12.0, follow_redirects=True) as http:
            http.get("https://www.nseindia.com")
            ann_url = (
                f"https://www.nseindia.com/api/corporate-announcements"
                f"?index=equities&symbol={nse_symbol}"
            )
            resp = http.get(ann_url)
            if resp.status_code == 200:
                items = resp.json()
                candidates = [
                    (item, _score_nse_announcement(item))
                    for item in (items if isinstance(items, list) else [])
                    if isinstance(item, dict)
                ]
                candidates = [pair for pair in candidates if pair[1] > 0]
                candidates.sort(key=lambda pair: pair[1], reverse=True)

                for item, _ in candidates[:3]:
                    att = str(item.get("attchmntFile") or "")
                    pdf_resp = http.get(att)
                    if pdf_resp.status_code == 200 and pdf_resp.content[:4] == b"%PDF":
                        paged_text, total_pages = extract_text_from_pdf_bytes(
                            pdf_resp.content, max_pages=max_pages
                        )
                        return FilingDocument(
                            ticker=symbol_yf,
                            company_name=item.get("sm_name") or nse_symbol,
                            market="NSE",
                            form_type="NSE-Financial-Results-PDF",
                            filing_date=str(item.get("an_dt") or "Recent"),
                            source_url=att,
                            total_pages=total_pages,
                            text_with_pages=paged_text,
                        )
    except Exception:
        # Gracefully fall back to yfinance financial tables below
        pass

    fallback_text = extract_yfinance_statements_text(symbol_yf, market="NSE")
    page_count = fallback_text.count("--- PAGE ")
    return FilingDocument(
        ticker=symbol_yf,
        company_name=nse_symbol,
        market="NSE",
        form_type="NSE-Statements-Fallback",
        filing_date="Latest-Quarterly",
        source_url=f"https://finance.yahoo.com/quote/{symbol_yf}/financials",
        total_pages=max(1, page_count),
        text_with_pages=fallback_text,
    )


def fetch_latest_filing(ticker: str, market: str = "SEC") -> FilingDocument:
    """Unified filing fetcher routing to SEC EDGAR or NSE India."""
    if market == "NSE":
        return fetch_nse_filing(ticker)
    return fetch_sec_latest_filing(ticker)
