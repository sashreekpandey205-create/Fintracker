import sys
from types import SimpleNamespace

import pytest

from ai_engine import pipeline
from ai_engine.benchmark import run_benchmark


def test_ensure_page_markers_adds_header_and_preserves_existing_pages():
    assert run_benchmark._ensure_page_markers(" Filing excerpt \n") == (
        "--- PAGE 1 ---\nFiling excerpt"
    )
    marked = "--- PAGE 2 ---\nSecond page."
    assert run_benchmark._ensure_page_markers(marked) == marked


def test_load_filing_text_marks_raw_text_files(tmp_path):
    filing_path = tmp_path / "filing.txt"
    filing_path.write_text("Quarterly filing excerpt.", encoding="utf-8")

    assert run_benchmark._load_filing_text(filing_path) == (
        "--- PAGE 1 ---\nQuarterly filing excerpt."
    )


def test_load_filing_text_marks_pdf_pages_and_skips_empty_pages(tmp_path, monkeypatch):
    class FakePage:
        def __init__(self, content):
            self.content = content

        def extract_text(self):
            return self.content

    class FakeReader:
        def __init__(self, path):
            self.pages = [FakePage(" First page "), FakePage(" "), FakePage("Third page")]

    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=FakeReader))
    pdf_path = tmp_path / "filing.pdf"
    pdf_path.touch()

    assert run_benchmark._load_filing_text(pdf_path) == (
        "--- PAGE 1 ---\nFirst page\n\n--- PAGE 3 ---\nThird page"
    )


def test_load_filing_text_rejects_pdf_without_extractable_text(tmp_path, monkeypatch):
    class EmptyReader:
        def __init__(self, path):
            self.pages = [SimpleNamespace(extract_text=lambda: " \n")]

    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=EmptyReader))
    pdf_path = tmp_path / "empty.pdf"
    pdf_path.touch()

    with pytest.raises(ValueError, match="No non-empty page text"):
        run_benchmark._load_filing_text(pdf_path)


def test_run_pipeline_marks_fallback_filing_text(monkeypatch):
    def fake_run_due_diligence(filing_text):
        return {"filing_text": filing_text}

    monkeypatch.setattr(pipeline, "run_due_diligence", fake_run_due_diligence)

    result = run_benchmark.run_pipeline_on_filing(
        filing_path="",
        ticker="INFY",
        filing_period="Q1 FY26",
        filing_text="Operating margin was 20.8%.",
    )

    assert result["filing_text"] == "--- PAGE 1 ---\nOperating margin was 20.8%."
