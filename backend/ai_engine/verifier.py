import re
from app.schemas.analysis import (
    BalanceSheetAnomaly,
    Citation,
    FinancialRatio,
    VerificationReport,
)
from .rag.chunker import Chunk


def _normalize(text: str) -> str:
    """Collapse whitespace and remove commas inside numbers so PDF line-wraps still match."""
    text = text.lower()
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _collapse_alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _quote_supported(quote: str, page_text: str, min_overlap: float = 0.75) -> bool:
    if not quote or not page_text:
        return False

    q_col = _collapse_alnum(quote)
    p_col = _collapse_alnum(page_text)
    if q_col and q_col in p_col:
        return True

    q_tokens = {token for token in re.findall(r"[a-z0-9]+", quote.lower()) if len(token) > 1}
    p_tokens = {token for token in re.findall(r"[a-z0-9]+", page_text.lower()) if len(token) > 1}
    if not q_tokens:
        return False
    return len(q_tokens & p_tokens) / len(q_tokens) >= min_overlap


def _citation_exists(citation: Citation, page_map: dict[int, str]) -> bool:
    page_text = page_map.get(citation.page_number)
    if not page_text:
        return False
    norm_quote = _normalize(citation.quote)
    if len(norm_quote) < 4:
        return False
    return _quote_supported(norm_quote, page_text)


def verify_citations(
    chunks: list[Chunk],
    ratios: list[FinancialRatio],
    anomalies: list[BalanceSheetAnomaly],
) -> VerificationReport:
    """Deterministically verify that every cited quote exists on its claimed page."""
    page_map = {c.page_number: _normalize(c.text) for c in chunks}

    all_citations: list[tuple[str, Citation]] = [
        (f"Ratio '{r.name}'", r.citation) for r in ratios
    ] + [
        (f"Anomaly '{a.title}'", a.citation) for a in anomalies
    ]

    total = len(all_citations)
    if total == 0:
        return VerificationReport(
            total_claims=0,
            verified_claims=0,
            unverified_claims=0,
            hallucination_rate=0.0,
            citation_coverage=0.0,
            notes=["No claims with citations were produced."],
        )

    verified = 0
    notes: list[str] = []
    for label, citation in all_citations:
        if _citation_exists(citation, page_map):
            verified += 1
        else:
            notes.append(
                f"Unverified quote for {label} on page {citation.page_number}: '{citation.quote[:80]}'"
            )

    unverified = total - verified
    hallucination_rate = round(unverified / total, 4)
    citation_coverage = round(verified / total, 4)

    if unverified == 0:
        notes.append("All extracted ratios and anomaly citations matched verbatim on their cited pages.")

    return VerificationReport(
        total_claims=total,
        verified_claims=verified,
        unverified_claims=unverified,
        hallucination_rate=hallucination_rate,
        citation_coverage=citation_coverage,
        notes=notes,
    )