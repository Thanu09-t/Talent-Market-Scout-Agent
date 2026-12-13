# Technical Write-Up: Talent Market Scout Agent

## Problem & Design Philosophy
Career planning and workforce research rely heavily on fragmented job boards where descriptions are unstructured HTML, compensation is frequently omitted, and roles appear under inconsistent titles. Naive LLM wrappers that directly summarize raw snippets frequently hallucinate statistics, blend incompatible currencies, or fail silently when external APIs rate-limit or time out.

**Talent Market Scout Agent** solves this by combining **LangGraph multi-agent orchestration** with **deterministic Python data engineering**: LLMs handle semantic intent normalization, tool selection, batched field extraction, and narrative synthesis, while **Pandas, NumPy, and Pydantic v2** exclusively own validation, deduplication, and statistical aggregation.

## Key Engineering Decisions

1. **Human-in-the-Loop Clarification Without Redundancy**
   The `understand_request` and `clarify_request` nodes inspect only genuinely missing or ambiguous facets (such as employment type, remote inclusion, experience flexibility, or related title expansion). Confirmed fields are never re-asked. Graph state snapshots are serialized into SQLite (`research_sessions.graph_state_json`), enabling seamless resumption via `POST /api/research/{id}/clarify` even across backend restarts.

2. **Resilient Pluggable Adapters & Anti-Contamination Filtering**
   Five live public REST APIs (Remotive, Arbeitnow, Hacker News Algolia Jobs, Jobicy, Himalayas) plus the labelled `SampleDatasetAdapter` form **6 active default sources** (expanding to 7 when `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` are configured). Adapters share an async `BaseSourceAdapter` with exponential backoff for HTTP `429` rate limits, a `<=365`-day HN recency filter, and role-focused `compute_query_overlap` gating that prevents generic skills (e.g., Python) or non-engineering roles from polluting specialized role searches. Unique records are relevance-ranked before applying `postings_limit`, and every record carries explicit `data_origin` / `is_sample_data` provenance tags.

3. **Hybrid Extraction, Low-Latency Gemini 3.5 Flash & Deterministic Analytics**
   Every posting passes through BeautifulSoup sanitization, URL validation, and deterministic taxonomy extraction (rejecting unverified board category/title tags so "Top Skills" charts stay strictly factual) before optional single-batch LLM enrichment (`BatchPostingEnrichment`, <=10 incomplete postings). Setting `thinking_budget=0` on `gemini-3.5-flash` reduces structured call latency from ~25s to ~2s and conserves API quota. All counts, skill frequencies, co-occurrences, and per-currency salary metrics (`min`, `median`, `mean`, `P25`, `P75`) are computed strictly in Pandas/NumPy.

4. **Fact vs. Interpretation Separation, Self-Auditing & Vercel Services Deployment**
   The 12-section `MarketIntelligenceReport` schema enforces separate `observed_facts` and `interpretations` arrays per section, backed by a dedicated `validate_results` node that verifies numerical consistency and triggers an automated repair edge if any discrepancy is detected. `vercel.json` deploys the React/Vite UI and FastAPI backend as Vercel Services, automatically switching to inline synchronous execution (`VERCEL` env) and `/tmp/talent_scout.db` SQLite fallback when no external database URL is set.

## Reliability & Verification
Automated pytest suites (**29 tests**) cover Pydantic validation, HTML/URL/salary/tag extraction, URL + fuzzy deduplication, Pandas/NumPy aggregations, adapter HTTP 429/timeout/query-overlap handling, malformed LLM JSON repair, LangGraph conditional branching (clarification pause/resume, unsupported roles, zero search results), FastAPI endpoints, Vercel synchronous mode flow, SQLite persistence, and CSV/PDF export integrity.
