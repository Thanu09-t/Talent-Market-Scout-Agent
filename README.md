<p align="left">
  <img src="docs/logo-banner.svg" alt="Talent Market Scout Agent Logo" width="420" />
</p>

# Talent Market Scout Agent

An end-to-end, multi-agent AI system that discovers, collects, validates, analyses, and synthesizes job market intelligence into an interactive enterprise dashboard and a 12-section evidence-backed **Market Intelligence Report**.

---

## Key Capabilities

- **8-Agent LangGraph Orchestration:** Request Understanding, Interactive Clarification, Search Planning, Tool-Calling Job Discovery, Hybrid Structured Extraction, Deterministic Pandas/NumPy Analysis, Report Generation, and Quality Validation with automated repair routing.
- **Non-Redundant Clarification Agent:** Detects missing or ambiguous search parameters (employment type, remote inclusion, experience flexibility, related titles) and pauses via persisted SQLite state until confirmed—without repeating already-supplied inputs.
- **Pluggable Source Adapters + Transparent Provenance:** Integrates **6 active default sources**—5 live public REST APIs (`Remotive`, `Arbeitnow`, `Hacker News Jobs`, `Jobicy`, `Himalayas`) alongside the labelled `Sample Dataset` (`backend/app/data/sample_job_postings.json`), expanding to **7 active sources** when optional `Adzuna` credentials (`ADZUNA_APP_ID` / `ADZUNA_APP_KEY`) are provided. Live API records and sample benchmark records are strictly separated across the UI, database, CSV, and PDF exports.
- **Accuracy & Anti-Contamination Safeguards:** Enforces role-focused query-overlap filtering (preventing generic skills like Python or non-engineering titles from polluting specialized searches), strict taxonomy-verified tag extraction, relevance-ranked pre-limit selection, and transparent Pandas/NumPy statistics (`min`, `median`, `mean`, `P25`, `P75`) grouped separately by original currency.
- **Enterprise SaaS Frontend & Exports:** React, TypeScript, Tailwind CSS, Recharts, Lucide Icons, and custom Talent Market Scout vector branding with live workflow tracking, interactive visualizations, searchable Job Postings Explorer, 12-section Market Intelligence Report, CSV download, and multi-page ReportLab PDF export.

---

## Project Structure

```text
talent-market/
├── .env.example
├── vercel.json                      # Vercel Services config (frontend + FastAPI backend)
├── README.md
├── docs/
│   ├── logo-banner.svg              # Custom Talent Market Scout SVG banner
│   ├── ARCHITECTURE.md
│   ├── AGENT_WORKFLOW.md
│   ├── TECHNICAL_WRITEUP.md
│   ├── DEMO_WALKTHROUGH.md
│   └── SAMPLE_REPORT.md
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt             # Production dependencies
│   ├── requirements-dev.txt         # Dev & pytest dependencies
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint
│   │   ├── config.py                # Pydantic settings (Gemini 3.5 Flash & Vercel /tmp DB fallback)
│   │   ├── logging_config.py        # Structured JSON logging
│   │   ├── api/routes.py            # REST endpoints
│   │   ├── db/                      # SQLAlchemy ORM & SQLite repository
│   │   ├── schemas/                 # Pydantic v2 models
│   │   ├── adapters/                # Remotive, Arbeitnow, HN, Jobicy, Himalayas, Adzuna, Sample
│   │   ├── data/sample_job_postings.json
│   │   ├── processing/              # Cleaner, deduplicator, taxonomy-validated extractor, Pandas analytics
│   │   ├── llm/                     # Configurable Gemini/OpenAI/Ollama + thinking_budget=0 + repair fallback
│   │   ├── agents/                  # LangGraph StateGraph, tools, 8 nodes
│   │   └── services/                # Background/sync execution & CSV/PDF exports
│   └── tests/                       # Pytest unit & integration suite
└── frontend/
    ├── package.json
    ├── public/logo.svg              # Custom app icon & favicon
    └── src/
        ├── api/client.ts
        ├── components/              # BrandLogo, Layout, Stepper, Clarification, Charts, Table, Report
        └── pages/                   # Dashboard, Create Research, Detail, History
```

---

## Setup & Running Locally

### Prerequisites
- Python **3.11+** (tested on Python 3.12)
- Node.js **18+** & npm

### 1. Environment Configuration
Copy `.env.example` to `.env` in the repository root and optionally add your `GEMINI_API_KEY` (or `OPENAI_API_KEY` / `ADZUNA_APP_ID` + `ADZUNA_APP_KEY`):

```powershell
Copy-Item .env.example .env
```

> **Note:** Default LLM configuration targets `gemini-3.5-flash` with `thinking_budget=0` for fast low-latency structured outputs. If `GEMINI_API_KEY` is omitted, the backend transparently runs in `deterministic_fallback` mode and discloses this in the UI and Section 12 of generated reports.

### 2. Backend Setup (FastAPI + LangGraph)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API interactive documentation is available at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup (React + TypeScript + Vite)

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the application at `http://127.0.0.1:5173`.

### 4. Cloud Deployment (Vercel Services)

`vercel.json` configures **Vercel Services** to build the `frontend` Vite bundle and deploy `backend/app/main.py` as a Python FastAPI serverless service (`maxDuration: 300`):
- **Execution Mode:** When `VERCEL` is set, `/api/research` and `/api/research/{id}/clarify` execute the LangGraph workflow inline before returning so serverless invocations never terminate background tasks early.
- **Database Persistence:** Deployed Vercel environments connect to a shared managed **Supabase PostgreSQL** database (`POSTGRES_URL` / `DATABASE_URL` via `psycopg[binary]`) so sessions persist across serverless instances and reloads, falling back to ephemeral `/tmp/talent_scout.db` only if unconfigured.
- **Required Environment Secret:** Configure `GEMINI_API_KEY` (and `LLM_MODEL=gemini-3.5-flash`) in Vercel Project Environment Variables.

---

## Running Tests

Run the full backend unit and integration test suite from `backend/`:

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

Verify the frontend TypeScript types and production bundle from `frontend/`:

```powershell
cd frontend
npm run build
```

---

## REST API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health, SQLite DB status, LLM configuration, and source adapter count |
| `GET` | `/api/sources` | Registered job platform adapters and sample dataset metadata |
| `POST` | `/api/research` | Create and launch a new market research workflow |
| `POST` | `/api/research/{research_id}/clarify` | Submit clarification answers and resume workflow |
| `GET` | `/api/research` | List persisted research sessions |
| `GET` | `/api/research/{research_id}` | Full session details, statistics, and report |
| `GET` | `/api/research/{research_id}/status` | Live workflow execution steps and pending clarifications |
| `GET` | `/api/research/{research_id}/postings` | Search, filter, and sort extracted structured job postings |
| `GET` | `/api/research/{research_id}/report` | Retrieve the 12-section Market Intelligence Report |
| `GET` | `/api/research/{research_id}/export/csv` | Download structured job postings as CSV |
| `GET` | `/api/research/{research_id}/export/pdf` | Download formatted 12-section PDF Market Report |
| `DELETE` | `/api/research/{research_id}` | Delete a persisted research session |

---

## Sample Dataset & Documentation

- **Curated Sample Dataset:** `backend/app/data/sample_job_postings.json` (50 clearly labelled sample records with `"Sample"` company markers and `is_sample_data=True` metadata—never disguised as live data).
- **Architecture:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Agent Workflow:** [docs/AGENT_WORKFLOW.md](docs/AGENT_WORKFLOW.md)
- **Example Generated Report:** [docs/SAMPLE_REPORT.md](docs/SAMPLE_REPORT.md)
- **One-Page Technical Write-Up:** [docs/TECHNICAL_WRITEUP.md](docs/TECHNICAL_WRITEUP.md)
- **Demo Walkthrough Plan:** [docs/DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md)
