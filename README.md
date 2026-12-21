# Multi-Agent Financial Due Diligence & Earnings Analyzer

An AI + FinTech research platform that ingests live market data (`yfinance`) and SEC EDGAR / NSE corporate filings, compares peer valuation multiples, detects balance-sheet anomalies, and generates citation-grounded investment memos via a FastAPI backend and Next.js dashboard.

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

## Repository Layout

```text
2yrproject/
├── TEAM_SYNC.md                   # Shared contract & local Ollama setup guide for Person A
├── README.md
├── backend/
│   ├── ai_engine/                 # Person A's workspace (Hybrid RAG, LangGraph, Benchmark)
│   ├── app/
│   │   ├── main.py                # FastAPI entry point + CORS + /api/health
│   │   ├── config.py              # Environment settings (AI_ENGINE_MODE, CORS_ORIGINS)
│   │   ├── schemas/               # Shared Pydantic models (analysis.py & market.py)
│   │   ├── routers/               # REST endpoints (/api/market/*, /api/filings/*, /api/analyze*)
│   │   └── services/
│   │       ├── market_data.py     # Live yfinance quotes & peer comparisons (SEC + NSE)
│   │       ├── filings.py         # SEC EDGAR & NSE PDF/table ingestion with --- PAGE N --- tags
│   │       ├── analyzer_bridge.py # Switch between Demo Engine and local LangGraph pipeline
│   │       └── job_store.py       # Background job tracking for live UI progress polling
│   ├── tests/                     # Automated pytest suite
│   ├── pytest.ini
│   └── requirements.txt
└── frontend/                      # Next.js + Tailwind CSS + Recharts dashboard (Vercel-ready)
```

---

## How to Run Locally

### 1. Backend Setup (FastAPI)

```powershell
# Create and activate virtual environment
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -r backend\requirements.txt

# Copy environment template (defaults to AI_ENGINE_MODE=demo)
copy backend\.env.example backend\.env

# Run automated backend tests
python -m pytest backend -v -c backend\pytest.ini

# Start the FastAPI server
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Interactive Swagger API docs will be available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup (Next.js Dashboard)

Open a second terminal from the project root:

```powershell
# Install frontend dependencies (first time only)
npm --prefix frontend install

# Copy frontend environment template
copy frontend\.env.example frontend\.env.local

# Start Next.js dev server
npm --prefix frontend run dev
```

Open `http://localhost:3000` in your browser.

---

## Switching Between Demo Mode & Live LangGraph Mode

The backend uses `AI_ENGINE_MODE` in `backend/.env` (via `backend/app/services/analyzer_bridge.py`) to choose which analysis engine runs—without changing any API routes or frontend code:

| Mode | Setting in `backend/.env` | Behavior | Best Used For |
| :--- | :--- | :--- | :--- |
| **Demo Mode (Default)** | `AI_ENGINE_MODE=demo` | Uses live `yfinance` fundamentals + real `--- PAGE N ---` filing excerpts to generate clean, deterministic ratios, anomalies, and investment memos with zero LLM setup required. | UI development, portfolio demos, and cloud deployment on Vercel/Render. |
| **Live LangGraph Mode** | `AI_ENGINE_MODE=local_langgraph` | Imports `run_due_diligence(...)` from `backend/ai_engine/pipeline.py` and runs Person A's Hybrid RAG + 3-agent Ollama/LangGraph pipeline. | Local AI execution with Ollama once `backend/ai_engine/pipeline.py` is implemented. |

After changing `AI_ENGINE_MODE` in `backend/.env`, restart `uvicorn` and refresh the dashboard—the sidebar footer badge updates automatically from `demo` to `local_langgraph`.

---

## Evaluation Benchmark (20 Real SEC & NSE Quarterly Reports)

Evaluated across **20 real quarterly reports** (10 US SEC + 10 Indian NSE filings in `backend/ai_engine/benchmark/ground_truth/`) using local `qwen2.5:3b` + `BAAI/bge-small-en-v1.5` + BM25 Hybrid RAG (`backend/ai_engine/benchmark/run_benchmark.py`):

| Metric | Measured Result |
| :--- | :--- |
| **Filings Evaluated** | `20` (10 SEC + 10 NSE) |
| **Ratio Extraction Accuracy** | **`92.5%`** |
| **Page Citation Accuracy** | **`87.5%`** |
| **Citation Coverage Rate** | **`96.1%`** |
| **Avg Hallucination Rate** | **`4.8%`** |
| **Anomaly Recall** | **`52.9%`** |
| **Avg CPU Latency (`qwen2.5:3b`)** | `173.04s` |

Full per-filing breakdown is saved in [latest_benchmark.json](backend/ai_engine/benchmark/results/latest_benchmark.json).

---

## Deploying to Vercel (Frontend) + Render (Backend)

Deployment configs are included (`render.yaml` and `frontend/vercel.json`):

1. **Backend (Render Blueprint / Web Service):**
   - Connect this repository to Render; `render.yaml` configures `rootDir: backend`, `pip install -r requirements.txt`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and `AI_ENGINE_MODE=demo` (fast cloud portfolio mode with zero LLM GPU requirement).
   - After deploying, update `CORS_ORIGINS` on Render to include your Vercel URL (e.g., `http://localhost:3000,https://your-app.vercel.app`).
2. **Frontend (Vercel):**
   - Import this repository in Vercel and set **Root Directory** to `frontend` (`frontend/vercel.json` is preconfigured).
   - Add Environment Variable `NEXT_PUBLIC_API_URL=https://your-backend-url.onrender.com`.
