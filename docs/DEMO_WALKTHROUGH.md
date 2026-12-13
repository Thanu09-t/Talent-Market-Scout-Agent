# 2–3 Minute Demo Walkthrough Plan — Talent Market Scout Agent

**Total Duration:** ~2 minutes 45 seconds  
**Target Scenario:** *Generative AI Engineer | Bengaluru, India | Fresher / 0–2 years | Python, LangGraph, RAG, LLMs*

---

### 0:00 – 0:25 | System Overview & Enterprise Dashboard
1. Open the **Dashboard** (`http://localhost:5173`, or the deployed Vercel URL `https://talent-market-scout-agent-zeta.vercel.app`).
2. Highlight the left sidebar **System Status** panel verifying live SQLite persistence, configured LLM engine (`gemini-3.5-flash` with deterministic fallback transparency), and 6 active default source adapters (5 live public APIs + Sample Dataset; 7 when optional Adzuna keys are set).
3. Show **Recent Research Sessions** persisted across server restarts.
4. Click **New Market Research**.

### 0:25 – 0:55 | Step 1 Intake & Interactive Clarification Agent
1. Click **Fill Example: GenAI Engineer (Bengaluru)** to populate `Generative AI Engineer`, `Bengaluru, India`, `Fresher / 0-2 years`, `Python, LangGraph, RAG, LLMs`, and `50 postings` — leaving `Include Remote?`, `Experience Flexible?`, and `Include Related Titles?` unspecified.
2. Click **Start Research**.
3. Show the **Agent Execution** tab transitioning through `Understanding Request` and pausing cleanly at `Needs Clarification` (`22%`).
4. Point out that the Clarification Agent asks **only** about missing preferences without repeating already-supplied fields (`location`, `skills`, `experience_level`).
5. Select answers (e.g., *Yes, include remote roles*, *Yes, include adjacent experience levels*, *Yes, include closely related titles*) and click **Submit & Continue Search**.

### 0:55 – 1:35 | Live Multi-Agent Execution & Source Telemetry
1. Observe the 8-step **LangGraph Orchestration Steps** progress in real time: *Planning Search -> Discovering Postings -> Extracting Information -> Analysing Market -> Generating Report -> Validating Results*.
2. Scroll to **Source Collection Telemetry** to demonstrate live API attempts (`Remotive`, `Arbeitnow`, `Hacker News Jobs`, `Jobicy`, `Himalayas`, plus `Adzuna` when configured) alongside transparent `Sample Dataset` fallback badges, exact fetched/matched counts, and deduplication telemetry.

### 1:35 – 2:15 | Research Results Dashboard & Job Postings Explorer
1. Switch to **Market Analytics**:
   - Point out KPIs: Total Collected vs. Unique Deduplicated Postings, Live vs. Sample split, Entry-Level share (`0–2 yrs`), and Salary Disclosure coverage.
   - Walk through the interactive Recharts graphs: Required vs. Preferred Skills, Job Title Clusters, Experience Distribution, Source Distribution, and per-currency INR/USD Salary Breakdown.
2. Switch to **Job Postings**:
   - Filter by skill (`LangGraph`) or toggle `Remote only`, sort by relevance or salary, and click a row to open the **Posting Detail Drawer** showing preserved job description, completeness score, provenance, and original link.

### 2:15 – 2:45 | 12-Section Market Intelligence Report & Exports
1. Switch to **Intelligence Report**.
2. Highlight the **Data Provenance Notice** (transparently distinguishing live API vs. sample records) and the side-by-side **Observed Facts (Verified Data)** vs. **AI Interpretations** blocks across all 12 sections.
3. Click **Download CSV** and **Export PDF** to show production-ready structured deliverables generated directly from the backend.
