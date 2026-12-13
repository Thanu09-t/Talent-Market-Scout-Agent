"""Pydantic schemas for research intake, clarification, search planning, and status."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

WorkflowPhase = Literal[
    "queued",
    "understanding_request",
    "awaiting_clarification",
    "planning_search",
    "discovering_postings",
    "extracting_information",
    "analysing_market",
    "generating_report",
    "validating_results",
    "completed",
    "completed_with_warnings",
    "failed",
]

SourceMode = Literal["auto", "live_only", "sample_only"]


class ResearchCreateRequest(BaseModel):
    """Step 1 intake request schema from user or API client."""

    role: str = Field(..., min_length=2, max_length=150, description="Target job title or role")
    location: Optional[str] = Field(default=None, max_length=150, description="Preferred location")
    experience_level: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Experience level (e.g., Fresher / 0-2 years, Mid-level, Senior)",
    )
    employment_type: Optional[str] = Field(
        default=None,
        max_length=80,
        description="Employment type (e.g., Full-time, Internship, Contract)",
    )
    skills: list[str] = Field(
        default_factory=list,
        description="Priority skills or technologies",
    )
    postings_limit: int = Field(
        default=50,
        ge=5,
        le=150,
        description="Target number of postings to collect and analyse",
    )
    salary_expectation: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Optional salary expectation (e.g., 12-20 LPA, $120k+)",
    )
    include_remote: Optional[bool] = Field(
        default=None,
        description="Whether remote opportunities should be included",
    )
    experience_flexible: Optional[bool] = Field(
        default=None,
        description="Whether adjacent experience bands should be included",
    )
    include_related_titles: Optional[bool] = Field(
        default=None,
        description="Whether closely related job titles should be searched",
    )
    source_mode: SourceMode = Field(
        default="auto",
        description="auto queries live APIs and falls back to clearly labelled sample data when unavailable/insufficient",
    )
    skip_clarification: bool = Field(
        default=False,
        description="When true, uses sensible defaults for ambiguous fields instead of pausing for clarification",
    )

    @field_validator("role")
    @classmethod
    def clean_role(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Role must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("location", "experience_level", "employment_type", "salary_expectation")
    @classmethod
    def clean_optional_str(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        return cleaned or None

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in values:
            cleaned = " ".join(item.strip().split())
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result


class ClarificationQuestion(BaseModel):
    """Single clarifying question raised by the Clarification Agent."""

    question_id: str
    field_name: str
    question: str
    reason: str
    options: list[str] = Field(default_factory=list)
    allow_custom: bool = True
    default_answer: Optional[str] = None


class ClarificationAnswer(BaseModel):
    """Answer to one clarification question."""

    question_id: str
    answer: str = Field(..., min_length=1, max_length=250)


class ClarificationSubmitRequest(BaseModel):
    """Payload submitted to POST /api/research/{research_id}/clarify."""

    answers: list[ClarificationAnswer] = Field(default_factory=list)
    proceed_with_defaults: bool = False


class NormalizedRequirements(BaseModel):
    """Normalized representation produced by the Request Understanding Agent."""

    target_role: str
    role_category: str
    is_supported_category: bool = True
    unsupported_reason: Optional[str] = None
    location: Optional[str] = None
    country_hint: Optional[str] = None
    experience_level: Optional[str] = None
    experience_min_years: Optional[float] = None
    experience_max_years: Optional[float] = None
    employment_type: Optional[str] = None
    skills: list[str] = Field(default_factory=list)
    postings_limit: int = 50
    salary_expectation: Optional[str] = None
    include_remote: Optional[bool] = None
    experience_flexible: Optional[bool] = None
    include_related_titles: Optional[bool] = None
    ambiguous_facets: list[str] = Field(default_factory=list)
    understanding_notes: list[str] = Field(default_factory=list)


class SearchStrategyPlan(BaseModel):
    """Search plan produced by the Search Planning Agent."""

    primary_role: str
    related_titles: list[str] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    target_skills: list[str] = Field(default_factory=list)
    location_filters: list[str] = Field(default_factory=list)
    include_remote: bool = True
    selected_sources: list[str] = Field(default_factory=list)
    source_mode: SourceMode = "auto"
    rationale: str = ""


class ExecutionStepEvent(BaseModel):
    """Structured workflow execution step / event."""

    step_key: str
    step_label: str
    status: Literal["pending", "in_progress", "completed", "warning", "failed", "skipped"]
    message: str = ""
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    details: dict[str, Any] = Field(default_factory=dict)


class ResearchStatusResponse(BaseModel):
    """Response for GET /api/research/{research_id}/status."""

    research_id: str
    phase: WorkflowPhase
    status_message: str
    progress_percent: int = Field(ge=0, le=100)
    clarification_required: bool = False
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list)
    steps: list[ExecutionStepEvent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    updated_at: datetime


class ResearchSummaryResponse(BaseModel):
    """Compact summary item for dashboard and history views."""

    research_id: str
    role: str
    location: Optional[str] = None
    experience_level: Optional[str] = None
    employment_type: Optional[str] = None
    postings_limit: int
    phase: WorkflowPhase
    total_collected: int = 0
    unique_postings: int = 0
    live_postings_count: int = 0
    sample_postings_count: int = 0
    llm_mode: str = "pending"
    has_report: bool = False
    created_at: datetime
    updated_at: datetime


class ResearchDetailResponse(BaseModel):
    """Full research session response for GET /api/research/{research_id}."""

    research_id: str
    request_criteria: ResearchCreateRequest
    normalized_requirements: Optional[NormalizedRequirements] = None
    search_plan: Optional[SearchStrategyPlan] = None
    phase: WorkflowPhase
    status_message: str
    progress_percent: int
    clarification_required: bool = False
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list)
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    steps: list[ExecutionStepEvent] = Field(default_factory=list)
    source_statuses: list[dict[str, Any]] = Field(default_factory=list)
    deduplication_summary: Optional[dict[str, Any]] = None
    statistics: Optional[dict[str, Any]] = None
    report: Optional[dict[str, Any]] = None
    llm_mode: str = "pending"
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
