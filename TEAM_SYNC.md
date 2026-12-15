# Team Sync Contract (Person A <-> Person B)

This repository is split cleanly so **Person A (AI & Retrieval)** and **Person B (Data Pipeline, FastAPI & UI)** can build in parallel without breaking each other's code.

## Folder & Branch Ownership
- **Person A owns:** `backend/ai_engine/` (Hybrid RAG, 3-agent LangGraph pipeline, citation verifier, 20-report evaluation benchmark) — work on branch `feat/ai-engine`
- **Person B owns:** `backend/app/services/`, `backend/app/routers/`, `backend/app/main.py`, `frontend/` — work on branch `feat/backend-ui`
- **Shared Contract (edit together):** `backend/app/schemas/analysis.py`

> **Rule:** Never edit outside your owned folders without coordinating first, and keep `backend/app/schemas/analysis.py` locked unless both teammates agree on a schema change.

---

## What Person A Needs to Implement

Create `backend/ai_engine/pipeline.py` with this exact function signature:

```python
from app.schemas.analysis import AnalysisResult

def run_due_diligence(
    ticker: str,
    market: str,          # "SEC" or "NSE"
    filing_text: str,     # Text tagged with "--- PAGE 1 ---", "--- PAGE 2 ---", etc.
    market_metrics: dict  # Live price, PE, ROE, etc. from Person B's MarketQuote.model_dump()
) -> AnalysisResult:
    ...
```

Person B's `backend/app/services/analyzer_bridge.py` will import `run_due_diligence` when `AI_ENGINE_MODE=local_langgraph` is enabled.

---

## Free Local AI Stack for Person A (Zero API Cost)

1. **Install Ollama:** Download from https://ollama.com
2. **Pull a local model:**
   ```bash
   ollama pull qwen2.5:3b   # Use qwen2.5:7b if your laptop has 16GB+ RAM
   ```
3. **Install AI Python libraries inside `backend/.venv`:**
   ```bash
   pip install langgraph langchain-ollama langchain-huggingface sentence-transformers rank-bm25 faiss-cpu
   ```
4. **How the 3-Agent Pipeline Works:**
   - **Hybrid Retrieval (`ai_engine/rag/`):** Split `filing_text` into chunks keeping track of `page_number`. Index chunks with **both** `rank_bm25` (exact numbers/tables) and `HuggingFaceEmbeddings("BAAI/bge-small-en-v1.5")` + `FAISS` (semantic meaning). Combine top results with Reciprocal Rank Fusion (RRF).
   - **Agent 1 (Ratio Extractor):** Uses `ChatOllama(model="qwen2.5:3b", temperature=0).with_structured_output(...)` to return `list[FinancialRatio]` with `Citation(page_number, quote)`.
   - **Agent 2 (Anomaly Hunter):** Checks extracted ratios + cash flow / receivables / debt sections to return `list[BalanceSheetAnomaly]`.
   - **Agent 3 (Memo Synthesizer + Verifier):** Writes `InvestmentMemo`, then verifies every `citation.quote` exists in the cited page of `filing_text` to compute `VerificationReport`.
