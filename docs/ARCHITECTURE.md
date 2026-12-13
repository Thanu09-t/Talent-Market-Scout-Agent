# System Architecture — Talent Market Scout Agent

## 1. Architectural Overview

Talent Market Scout Agent follows a clean, decoupled **Client–Server + Multi-Agent Orchestration** architecture separating the React/TypeScript SaaS frontend from the FastAPI/LangGraph Python backend and SQLite persistence layer.

```
+-------------------------------------------------------------------------+
|                        React + TypeScript Frontend                      |
|  Dashboard | Create Research | Agent Execution | Analytics | Explorer   |
|         Report View (12 Sections) | PDF & CSV Export Actions            |
+------------------------------------+------------------------------------+
                                     | REST API (/api/*)
                                     v
+-------------------------------------------------------------------------+
|                           FastAPI Backend                               |
|  app/api/routes.py  |  app/services/research_service.py                 |
|                     |  app/services/export_service.py (CSV + ReportLab) |
+------------------------------------+------------------------------------+
                                     |
         +---------------------------+---------------------------+
         v                                                       v
+------------------------------------+      +-----------------------------+
|     LangGraph StateGraph Engine    |      |   SQLite + SQLAlchemy ORM   |
|  1. Request Understanding          |      |  - research_sessions        |
|  2. Clarification Agent (Pause)    |<---->|  - job_postings             |
|  3. Search Planning                |      |  - extracted_skills         |
|  4. Job Discovery (Tool Calling)   |      |  - analysis_results         |
|  5. Data Extraction                |      |  - market_reports           |
|  6. Market Analysis (Pandas/NumPy) |      |  - execution_events         |
|  7. Report Generation              |      +-----------------------------+
|  8. Quality Validation             |
+------------------+-----------------+
                   |
                   v
+-------------------------------------------------------------------------+
|                    Pluggable Source Adapters                            |
|  Live Public APIs: Remotive, Arbeitnow, HN, Jobicy, Himalayas (+Adzuna) |
|  Fallback / Benchmark: SampleDatasetAdapter (Explicitly Labelled)       |
+-------------------------------------------------------------------------+
```

## 2. Backend Module Design

| Layer | Directory / File | Responsibility |
| :--- | :--- | :--- |
| **API & App** | `backend/app/main.py`, `backend/app/api/routes.py` | FastAPI lifespan, CORS, REST endpoints (`/api/research`, `/status`, `/postings`, `/report`, `/export/csv`, `/export/pdf`, `/health`). |
| **Schemas** | `backend/app/schemas/` | Strict Pydantic v2 models for intake criteria, clarification, structured job postings, deterministic statistics, and the 12-section report. |
| **Database** | `backend/app/db/` | SQLAlchemy 2.x models with foreign-key relationships, cascade deletes, SQLite WAL mode, and repository helpers. |
| **Source Adapters** | `backend/app/adapters/` | Pluggable `BaseSourceAdapter` implementations with HTTP retry/backoff for 429 rate limits and network errors, plus `SampleDatasetAdapter`. |
| **Data Processing** | `backend/app/processing/` | BeautifulSoup HTML sanitization, URL validation, URL + fuzzy deduplication, deterministic skill/salary/experience parsing, and Pandas/NumPy market analytics. |
| **LLM Provider** | `backend/app/llm/` | Configurable `ChatGoogleGenerativeAI` (`gemini-3.5-flash`, `thinking_budget=0` fast path) / `ChatOpenAI` / Ollama factory, retry logic, JSON repair for malformed structured outputs, and transparent deterministic fallback. |
| **Agent Engine** | `backend/app/agents/` | Shared `ScoutGraphState`, LangChain `@tool` definitions, 8 logical agent nodes, and LangGraph `StateGraph` conditional routing. |
| **Exports** | `backend/app/services/export_service.py` | UTF-8 BOM CSV postings exporter and ReportLab multi-page enterprise PDF report builder. |
| **Deployment** | `vercel.json` | Vercel Services multi-service config composing the React static frontend (`/`) and Python FastAPI serverless backend (`/api/*`, `maxDuration: 300`). |

## 3. Data Integrity & Provenance Design

- **Zero Fabricated Metrics:** All volume counts, distributions, skill frequencies, co-occurrences, and salary statistics (min, median, mean, P25, P75) are computed deterministically by Pandas and NumPy (`backend/app/processing/analytics.py`) before report synthesis.
- **Anti-Contamination Filtering:** Query overlap matching isolates role query tokens from generic language/tool skills, filters non-engineering roles (e.g., QA/sales/content reviewer unless requested), and restricts tag promotion exclusively to canonical `SKILL_CATALOG` entries.
- **Currency Separation:** Salaries are grouped strictly by original currency (`INR`, `USD`, `EUR`, `GBP`) and never converted with guessed exchange rates or averaged across currencies.
- **Live vs. Sample Transparency:** Every posting carries `data_origin` (`live_api` vs. `sample_dataset`) and `is_sample_data` flags across the database, API responses, UI badges, charts, CSV export, and report limitations section. **`AdzunaAdapter` activates automatically only when `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` are set**, keeping **6 active default sources** cleanly reported.
- **Local vs. Serverless Execution:** Locally, FastAPI executes LangGraph workflows asynchronously with SQLite WAL persistence across restarts. Under Vercel (`VERCEL` env), execution runs synchronously inline within the request handler backed by shared **Supabase PostgreSQL** (`POSTGRES_URL` / `psycopg[binary]`, falling back to `/tmp/talent_scout.db` only when no external database URL is set).
