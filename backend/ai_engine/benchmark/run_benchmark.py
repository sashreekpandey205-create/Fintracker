from __future__ import annotations

import argparse
import inspect
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "into", "is", "it", "of", "on", "or", "that", "the", "to",
    "was", "were", "with",
}


def normalize_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in normalize_label(text).split()
        if len(tok) > 1 and tok not in STOPWORDS
    }


def _anomaly_matches(expected: str, detected_texts: list[str], min_ratio: float = 0.6) -> bool:
    exp_norm = normalize_label(expected)
    if not exp_norm:
        return False

    exp_tokens = _content_tokens(expected)
    if not exp_tokens:
        return any(exp_norm in det for det in detected_texts)

    for det in detected_texts:
        if exp_norm in det:
            return True
        det_tokens = _content_tokens(det)
        if not det_tokens:
            continue
        if len(exp_tokens & det_tokens) / len(exp_tokens) >= min_ratio:
            return True

    return False


def parse_numeric_value(item: dict[str, Any]) -> float | None:
    raw_val = item.get("value")
    if raw_val is not None:
        try:
            return float(raw_val)
        except (TypeError, ValueError):
            pass

    display = item.get("display_value")
    if display is not None:
        match = re.search(r"-?\d+(?:\.\d+)?", str(display).replace(",", ""))
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                return None
    return None


def _ensure_page_markers(text: str) -> str:
    if re.search(r"^---\s*PAGE\s+\d+\s*---", text, flags=re.MULTILINE | re.IGNORECASE):
        return text
    return f"--- PAGE 1 ---\n{text.strip()}"


def _resolve_filing_path(filing_path: str) -> Path | None:
    cleaned = (filing_path or "").strip().rstrip("/\\")
    if not cleaned:
        return None

    p = Path(cleaned)
    if p.is_absolute():
        return p.resolve() if p.exists() else None

    repo_root = BACKEND_ROOT.parent
    rel_to_backend = Path(*p.parts[1:]) if p.parts and p.parts[0].lower() == "backend" else p

    for candidate in (
        BACKEND_ROOT / rel_to_backend,
        BACKEND_ROOT / p,
        repo_root / p,
        Path.cwd() / p,
    ):
        if candidate.exists():
            return candidate.resolve()

    return None


def _load_filing_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        pages_text: list[str] = []
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(str(path))
            for idx, page in enumerate(reader.pages, start=1):
                content = (page.extract_text() or "").strip()
                if content:
                    pages_text.append(f"--- PAGE {idx} ---\n{content}")
        except ImportError:
            try:
                import fitz  # type: ignore

                doc = fitz.open(str(path))
                for idx, page in enumerate(doc, start=1):
                    content = (page.get_text() or "").strip()
                    if content:
                        pages_text.append(f"--- PAGE {idx} ---\n{content}")
            except ImportError as exc:
                raise RuntimeError(
                    f"Cannot read PDF {path}: install pypdf or pymupdf, or provide 'filing_text'."
                ) from exc

        if not pages_text:
            raise ValueError(f"No non-empty page text extracted from PDF: {path}")
        return "\n\n".join(pages_text)

    raw = path.read_text(encoding="utf-8", errors="replace")
    return _ensure_page_markers(raw)


def run_pipeline_on_filing(
    filing_path: str,
    ticker: str,
    filing_period: str,
    filing_text: str | None = None,
    market: Any = None,
    market_metrics: Any = None,
) -> dict[str, Any]:
    from ai_engine.pipeline import run_due_diligence

    resolved_path = _resolve_filing_path(filing_path)
    if resolved_path is not None:
        text = _load_filing_text(resolved_path)
    elif filing_text:
        text = _ensure_page_markers(filing_text)
    else:
        raise FileNotFoundError(
            f"Filing not found at '{filing_path}' and no 'filing_text' provided in ground truth."
        )

    market_val = market if market is not None else {}
    metrics_val = market_metrics if market_metrics is not None else {}

    sig = inspect.signature(run_due_diligence)
    candidate_kwargs: dict[str, Any] = {
        "filing_text": text,
        "filing_path": str(resolved_path) if resolved_path else filing_path,
        "ticker": ticker,
        "filing_period": filing_period,
        "period": filing_period,
        "market": market_val,
        "market_metrics": metrics_val,
    }
    accepted_kwargs = {
        k: v
        for k, v in candidate_kwargs.items()
        if k in sig.parameters
    }

    result = run_due_diligence(**accepted_kwargs)

    if hasattr(result, "model_dump"):
        return result.model_dump()
    if isinstance(result, dict):
        return result
    raise TypeError(f"Unsupported pipeline return type: {type(result).__name__}")


@dataclass
class FilingEvalResult:
    filing_id: str
    ticker: str
    latency_sec: float
    ratios_matched: int
    ratios_total: int
    page_hits: int
    cited_items: int
    total_items: int
    anomalies_hit: int
    anomalies_total: int
    hallucination_rate: float | None = None


def evaluate_one(gt: dict[str, Any], output: dict[str, Any], latency_sec: float) -> FilingEvalResult:
    expected_ratios = gt.get("expected_ratios", [])
    extracted_ratios = output.get("ratios", [])

    extracted_by_name: dict[str, dict[str, Any]] = {}
    for item in extracted_ratios:
        key = normalize_label(str(item.get("name", "")))
        if key:
            extracted_by_name[key] = item

    ratios_matched = 0
    page_hits = 0

    for exp in expected_ratios:
        exp_name = normalize_label(exp["name"])
        exp_val = float(exp["value"])
        tol = float(exp.get("tolerance_abs", 0.2))
        exp_page = exp.get("expected_page")

        match = extracted_by_name.get(exp_name)
        if not match:
            for k, v in extracted_by_name.items():
                if exp_name in k or k in exp_name:
                    match = v
                    break

        if match is not None:
            actual_val = parse_numeric_value(match)
            if actual_val is not None and abs(actual_val - exp_val) <= tol:
                ratios_matched += 1

            citation = match.get("citation") or {}
            if exp_page is not None and citation.get("page_number") == exp_page:
                page_hits += 1

    anomalies_list = output.get("anomalies", [])
    claims = output.get("claims", [])
    verification = output.get("verification") or {}

    if verification.get("citation_coverage") is not None and not claims:
        total_items = len(extracted_ratios) + len(anomalies_list)
        cited_items = round(float(verification["citation_coverage"]) * total_items) if total_items else 0
    else:
        total_items = len(extracted_ratios) + len(claims)
        cited_items = 0
        for r in extracted_ratios:
            cit = r.get("citation") or {}
            if cit.get("quote") and cit.get("page_number") is not None:
                cited_items += 1
        for c in claims:
            if c.get("verified") is True or (c.get("quote") and c.get("page_number") is not None):
                cited_items += 1

    expected_anomalies = gt.get("expected_anomalies", [])
    detected_texts = [
        a
        if isinstance(a, str)
        else " ".join(
            str(a.get(k, ""))
            for k in ("title", "explanation", "description", "category", "metric_involved")
        )
        for a in anomalies_list
    ]
    anomalies_hit = sum(1 for target in expected_anomalies if _anomaly_matches(str(target), detected_texts))

    hallucination_rate = verification.get("hallucination_rate")
    if hallucination_rate is not None:
        hallucination_rate = (
            round(float(hallucination_rate) * 100, 1)
            if float(hallucination_rate) <= 1.0
            else round(float(hallucination_rate), 1)
        )

    return FilingEvalResult(
        filing_id=gt["filing_id"],
        ticker=gt["ticker"],
        latency_sec=round(latency_sec, 2),
        ratios_matched=ratios_matched,
        ratios_total=len(expected_ratios),
        page_hits=page_hits,
        cited_items=cited_items,
        total_items=total_items,
        anomalies_hit=anomalies_hit,
        anomalies_total=len(expected_anomalies),
        hallucination_rate=hallucination_rate,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run multi-filing due diligence benchmark.")
    parser.add_argument(
        "--gt-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "ground_truth",
        help="Directory containing ground-truth JSON files",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "results",
        help="Directory to write benchmark reports",
    )
    args = parser.parse_args()

    gt_files = sorted(args.gt_dir.glob("*.json"))
    if not gt_files:
        raise SystemExit(f"No ground-truth JSON files found in {args.gt_dir}")

    results: list[FilingEvalResult] = []
    for gt_path in gt_files:
        gt = json.loads(gt_path.read_text(encoding="utf-8-sig"))
        t0 = time.perf_counter()
        output = run_pipeline_on_filing(
            filing_path=gt.get("filing_path", ""),
            ticker=gt["ticker"],
            filing_period=gt.get("filing_period", ""),
            filing_text=gt.get("filing_text"),
            market=gt.get("market"),
            market_metrics=gt.get("market_metrics"),
        )
        elapsed = time.perf_counter() - t0
        results.append(evaluate_one(gt, output, elapsed))

    total_ratio_matches = sum(r.ratios_matched for r in results)
    total_ratios = sum(r.ratios_total for r in results)
    total_page_hits = sum(r.page_hits for r in results)
    total_cited = sum(r.cited_items for r in results)
    total_items = sum(r.total_items for r in results)
    total_anom_hits = sum(r.anomalies_hit for r in results)
    total_anoms = sum(r.anomalies_total for r in results)
    avg_latency = sum(r.latency_sec for r in results) / len(results)
    hallucination_vals = [r.hallucination_rate for r in results if r.hallucination_rate is not None]

    summary = {
        "filings_evaluated": len(results),
        "ratio_extraction_accuracy": round((total_ratio_matches / total_ratios) * 100, 1) if total_ratios else None,
        "page_citation_accuracy": round((total_page_hits / total_ratios) * 100, 1) if total_ratios else None,
        "citation_coverage_rate": round((total_cited / total_items) * 100, 1) if total_items else None,
        "anomaly_recall": round((total_anom_hits / total_anoms) * 100, 1) if total_anoms else None,
        "avg_hallucination_rate_pct": round(sum(hallucination_vals) / len(hallucination_vals), 1) if hallucination_vals else None,
        "avg_latency_sec": round(avg_latency, 2),
        "per_filing": [r.__dict__ for r in results],
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.out_dir / "latest_benchmark.json"
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    print(f"\nSaved report to: {report_path}")


if __name__ == "__main__":
    main()