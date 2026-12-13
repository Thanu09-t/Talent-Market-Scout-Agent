# Agent Workflow Explanation — LangGraph Orchestration

Talent Market Scout Agent orchestrates **8 logical agents** inside a stateful LangGraph `StateGraph` (`backend/app/agents/workflow.py`) using a shared `ScoutGraphState` (`backend/app/agents/state.py`).

## Workflow Topology & Conditional Routing

1. **Entry Router (`_route_entry`)**
   - On a new research session, execution enters `understand_request`.
   - When resuming after user clarification (`clarification_completed = True`), execution jumps directly to `plan_search`, ensuring clarified questions are never asked twice.

2. **Node 1 — Request Understanding Agent (`understand_request_node`)**
   - Normalizes role title, location, country hint, experience bounds, and canonical skill names.
   - Identifies missing or genuinely ambiguous facets (`employment_type`, `include_remote`, `experience_flexible`, `include_related_titles`, `location`, `skills`).
   - Validates `is_supported_category`: non-career or nonsensical requests route via `_route_after_understand` to `finalize_unsupported`, returning helpful guidance without wasting search calls.

3. **Node 2 — Clarification Agent (`clarify_request_node`)**
   - Inspects only the facets flagged as missing/ambiguous.
   - Never re-asks questions for fields the user already supplied.
   - If questions remain (and `skip_clarification` is false), sets `phase = "awaiting_clarification"`, persists the questions and `graph_state_json` to SQLite, and routes cleanly to `END`.
   - Upon `POST /api/research/{id}/clarify`, answers are merged into `normalized_requirements` and execution resumes from `plan_search`.

4. **Node 3 — Search Planning Agent (`plan_search_node`)**
   - Expands closely related job titles (when `include_related_titles` is enabled), constructs 3–5 API-friendly search queries, and selects eligible source adapters based on `source_mode` (`auto`, `live_only`, `sample_only`) and remote preferences.

5. **Node 4 — Job Discovery and Collection Agent (`discover_postings_node`)**
   - Uses LangChain `@tool` bindings (`search_remotive_jobs`, `search_arbeitnow_jobs`, `search_hackernews_jobs`, `search_jobicy_jobs`, `search_himalayas_jobs`, plus `search_adzuna_jobs` when Adzuna credentials are set — **6 active default sources**, **7 with Adzuna**) when an LLM key is active, paired with parallel adapter execution fallback for guaranteed coverage.
   - Applies strict role-focused `compute_query_overlap` filtering (filtering non-engineering/unrequested roles and isolating generic skill tokens from role matching).
   - Preserves per-source status (`success`, `empty`, `rate_limited`, `network_error`, `skipped`), latency, fetched counts, and matched counts.
   - Executes exact-URL + fuzzy company/title/location deduplication (`deduplicate_postings`), ranks unique records by query relevance (prioritizing live postings over sample fallback), and trims cleanly to `postings_limit` while disclosing total collected vs. unique vs. selected counts.
   - In `auto` mode, if live public APIs are unreachable or return insufficient postings for regional queries (e.g., Bengaluru-specific listings), supplements transparently with `SampleDatasetAdapter` while recording exact live vs. sample counts.
   - Conditional edge `_route_after_discover`: if 0 unique postings were retrieved, routes to `handle_empty_results` to issue a zero-fabrication warning report.

6. **Node 5 — Data Extraction Agent (`extract_information_node`)**
   - Cleans HTML descriptions via BeautifulSoup and validates HTTP/HTTPS application URLs.
   - Runs deterministic extraction first for required vs. preferred skills (matching strictly against canonical `SKILL_CATALOG` entries so noisy job-board category/title tags never contaminate Top Skills), experience bands, salary ranges, completeness status, confidence score, and query relevance score.
   - When an LLM provider is configured (`gemini-3.5-flash` with `thinking_budget=0`), runs at most 1 concise batched structured enrichment pass (`BatchPostingEnrichment` up to 10 genuinely incomplete postings) without making excessive independent LLM calls or overwriting verified deterministic fields.

7. **Node 6 — Market Analysis Agent (`analyze_market_node`)**
   - Runs 100% deterministic Pandas and NumPy calculations (`compute_market_statistics`): job title distribution, source origin split, remote vs. onsite/hybrid counts, skill counts and co-occurring pairs, emerging technologies, experience breakdown, and per-currency salary statistics.

8. **Node 7 — Report Generation Agent (`generate_report_node`)**
   - Generates the 12-section `MarketIntelligenceReport`, enforcing explicit separation between `observed_facts` and `ai_interpretation` items, and anchoring sections 2, 3, 11, and 12 directly to deterministic metadata.

9. **Node 8 — Quality Validation Agent (`validate_results_node`)**
   - Audits report counts against `MarketStatistics`, verifies sample-data disclosures when `sample_postings_count > 0`, checks for fabricated salary claims when `disclosed_count == 0`, and validates section completeness.
   - Uses conditional edge `_route_after_validate` to trigger up to 1 automated repair pass back to `generate_report` if discrepancies are detected.
