"""Shared LangGraph workflow state schema (Section 4 of specification)."""

from typing import Any, Callable, Optional, TypedDict


class ScoutGraphState(TypedDict, total=False):
    """Shared state passed across all 8 LangGraph nodes."""

    # Identifiers & runtime callbacks
    research_id: str
    progress_callback: Optional[Callable[[dict[str, Any]], None]]

    # Step 1 & 2: User requirements & clarification
    request_criteria: dict[str, Any]
    normalized_requirements: Optional[dict[str, Any]]
    clarification_required: bool
    clarification_completed: bool
    clarification_questions: list[dict[str, Any]]
    clarification_answers: dict[str, str]

    # Step 3: Search planning & collection
    search_strategy: Optional[dict[str, Any]]
    search_queries: list[str]
    source_statuses: list[dict[str, Any]]
    retrieved_postings: list[dict[str, Any]]
    deduplication_results: Optional[dict[str, Any]]

    # Step 4: Structured extraction & deterministic analysis
    extracted_records: list[dict[str, Any]]
    market_statistics: Optional[dict[str, Any]]
    generated_insights: list[dict[str, Any]]

    # Step 5: Report & validation
    final_report: Optional[dict[str, Any]]
    validation_passed: bool
    validation_notes: list[str]
    repair_attempts: int

    # Execution telemetry & errors
    phase: str
    status_message: str
    progress_percent: int
    llm_mode: str
    warnings: list[str]
    errors: list[str]
