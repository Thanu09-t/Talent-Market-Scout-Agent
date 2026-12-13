# Technical Write-Up: Talent Market Scout Agent

## Problem & Design Philosophy
Career planning and workforce research rely heavily on fragmented job boards where descriptions are unstructured HTML, compensation is frequently omitted, and roles appear under inconsistent titles. Naive LLM wrappers that directly summarize raw snippets frequently hallucinate statistics, blend incompatible currencies, or fail silently when external APIs rate-limit or time out.

**Talent Market Scout Agent** solves this by combining **LangGraph multi-agent orchestration** with **deterministic Python data engineering**: LLMs handle semantic intent normalization, tool selection, batched field extraction, and narrative synthesis, while **Pandas, NumPy, and Pydantic v2** exclusively own validation, deduplication, and statistical aggregation.

## Key Engineering Decisions

1. **Human-in-the-Loop Clarification Without Redundancy**
   The `understand_request` and `clarify_request` nodes inspect only genuinely missing or ambiguous facets (such as employment type, remote inclusion, experience flexibility, or related title expansion). Confirmed fields are never re-asked. Graph state snapshots are serialized into SQLite (`research_sessions.graph_state_json`), enabling seamless resumption via `POST /api/research/{id}/clarify` even across backend restarts.

2. **Resilient Pluggable Adapters & Honest Provenance**
   Live public REST APIs (Remotive, Arbeitnow, Hacker News Algolia Jobs, Jobicy, Himalayas, and optional Adzuna) share an async `BaseSourceAdapter` with exponential backoff for HTTP `429` rate limits and network errors. Where live APIs are offline or lack regional density, `auto` mode supplements with a curated `SampleDatasetAdapter` while tagging every record (`data_origin`, `is_sample_data`) and displaying prominent provenance disclosures in the UI, CSV, and PDF exports.

3. **Hybrid Extraction & Deterministic Analytics**
   Every posting passes through BeautifulSoup sanitization, URL validation, and deterministic regex/taxonomy extraction before optional batched LLM enrichment (`BatchPostingEnrichment`, 8 postings per structured call). Minimizing independent LLM calls reduces latency and cost while preserving strict Pydantic guarantees. All counts, skill frequencies, co-occurrences, and per-currency salary metrics (`min`, `median`, `mean`, `P25`, `P75`) are computed strictly in Pandas/NumPy.

4. **Fact vs. Interpretation Separation & Self-Auditing**
   The 12-section `MarketIntelligenceReport` schema enforces separate `observed_facts` and `interpretations` arrays per section, backed by a dedicated `validate_results` node that verifies numerical consistency and triggers an automated repair edge if any discrepancy is detected.

## Reliability & Verification
Automated pytest suites cover Pydantic validation, HTML/URL/salary extraction, URL + fuzzy deduplication, Pandas/NumPy aggregations, adapter HTTP 429 and timeout handling, malformed LLM JSON repair, LangGraph conditional branching (clarification pause/resume, unsupported roles, zero search results), FastAPI endpoints, SQLite persistence, and CSV/PDF export integrity.
