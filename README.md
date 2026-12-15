# Multi-Agent Financial Due Diligence & Earnings Analyzer

An AI + FinTech research platform that fetches live market data (`yfinance`) and SEC EDGAR / NSE corporate filings, runs a 3-agent LangGraph pipeline (Hybrid RAG + Ollama + Pydantic structured outputs), detects balance-sheet anomalies, and renders interactive ratio comparisons in a Next.js dashboard.

---

## Team Ownership & Git Branch Rules

To avoid merge conflicts, **Person A** and **Person B** work in separate folders on separate branches:

| Role | Branch | Owned Folders | Responsibility |
| :--- | :--- | :--- | :--- |
| **Person A (AI & Retrieval)** | `feat/ai-engine` | `backend/ai_engine/` | Hybrid RAG (BM25 + HuggingFace embeddings), 3-agent LangGraph pipeline (Ollama), citation verifier, 20-report benchmark |
| **Person B (Data & UI)** | `feat/backend-ui` | `backend/app/services/`, `backend/app/routers/`, `backend/app/main.py`, `frontend/` | Live market data (`yfinance`), SEC/NSE filing ingestion, FastAPI server, Next.js + Tailwind dashboard |
| **Shared Contract** | `main` (agree first!) | `backend/app/schemas/analysis.py` | Locked Pydantic models connecting Person A's AI output to Person B's API & UI |

> **Important for Person A:** Before writing any code, read [TEAM_SYNC.md](TEAM_SYNC.md). It specifies the exact `run_due_diligence(...)` function signature you must implement in `backend/ai_engine/pipeline.py` and step-by-step instructions to run **Ollama + HuggingFace** 100% locally for free.

---

## Current Repository Layout

```text
2yrproject/
├── TEAM_SYNC.md                   # Exact contract & free local AI setup guide for Person A
├── README.md
└── backend/
    ├── ai_engine/                 # Person A's workspace (Hybrid RAG, LangGraph, Benchmark)
    ├── app/
    │   ├── config.py              # App settings & environment variables
    │   ├── schemas/               # Shared Pydantic models (analysis.py & market.py)
    │   └── services/
    │       ├── market_data.py     # Live yfinance quotes & comparisons (US SEC + India NSE)
    │       └── filings.py         # SEC EDGAR & NSE PDF/table ingestion with --- PAGE N --- tags
    ├── tests/                     # Automated pytest suite
    ├── pytest.ini
    └── requirements.txt
```

---

## Quick Local Setup (Python Backend)

```powershell
# 1. Create and activate virtual environment
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1

# 2. Install base backend dependencies
pip install -r backend\requirements.txt

# 3. Copy environment template
copy backend\.env.example backend\.env

# 4. Run tests to verify setup
python -m pytest backend -v -c backend\pytest.ini
```
