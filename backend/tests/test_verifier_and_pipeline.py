from app.schemas.analysis import Citation, FinancialRatio
from ai_engine.pipeline import run_due_diligence
from ai_engine.rag.chunker import split_into_pages
from ai_engine.verifier import verify_citations

SAMPLE_FILING = """--- PAGE 1 ---
Statement of Unaudited Financial Results for Q2 FY26
Revenue from operations stood at INR 4,210 Cr.
--- PAGE 2 ---
Balance Sheet: Trade receivables 880 Cr. Total borrowings 1,500 Cr."""


def test_verifier_catches_hallucinated_quote():
    chunks = split_into_pages(SAMPLE_FILING)
    valid_ratio = FinancialRatio(
        name="Revenue",
        value=4210.0,
        display_value="4,210 Cr",
        unit="INR_Cr",
        period="Q2 FY26",
        citation=Citation(page_number=1, quote="Revenue from operations stood at INR 4,210 Cr."),
    )
    fake_ratio = FinancialRatio(
        name="Fake Metric",
        value=999.0,
        display_value="999 Cr",
        unit="INR_Cr",
        period="Q2 FY26",
        citation=Citation(page_number=1, quote="Operating cash flow was 999 Cr."),
    )

    report = verify_citations(chunks, [valid_ratio, fake_ratio], [])
    assert report.total_claims == 2
    assert report.verified_claims == 1
    assert report.unverified_claims == 1
    assert report.hallucination_rate == 0.5


def test_pipeline_returns_valid_analysis_result():
    result = run_due_diligence(
        ticker="TCS",
        market="NSE",
        filing_text=SAMPLE_FILING,
        market_metrics={"company_name": "Tata Consultancy Services", "pe_ratio": 28.5},
    )
    assert result.engine_mode == "local_langgraph"
    assert result.filing_period == "Q2 FY26"
    assert result.verification.hallucination_rate == 0.0