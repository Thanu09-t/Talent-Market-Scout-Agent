"""Pydantic schemas for raw & structured job postings and collection metadata."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


ExperienceBand = Literal[
    "Fresher / Entry (0-2 yrs)",
    "Mid-level (2-5 yrs)",
    "Senior (5-8 yrs)",
    "Lead / Principal (8+ yrs)",
    "Not specified",
]

CompletenessStatus = Literal["complete", "partial", "minimal"]
DataOrigin = Literal["live_api", "sample_dataset"]
ExtractionMethod = Literal["llm_structured", "deterministic_parser", "hybrid"]


class RawJobPosting(BaseModel):
    """Raw job posting captured by a source adapter before extraction & validation."""

    raw_id: str
    job_title: str
    company_name: str
    location: str = "Not specified"
    employment_type: Optional[str] = None
    experience_raw: Optional[str] = None
    salary_raw: Optional[str] = None
    raw_description: str = ""
    cleaned_description: str = ""
    tags: list[str] = Field(default_factory=list)
    application_url: str = ""
    source_platform: str
    data_origin: DataOrigin = "live_api"
    is_sample_data: bool = False
    posting_date: Optional[str] = None
    retrieval_date: str
    collection_status: str = "collected"


class StructuredJobPosting(BaseModel):
    """Validated structured posting schema (Section 5 of specification)."""

    id: str
    job_title: str = Field(..., min_length=1)
    company_name: str = Field(..., min_length=1)
    location: str = Field(default="Not specified")
    is_remote: bool = False
    employment_type: str = Field(default="Not specified")
    experience_requirement: str = Field(default="Not specified")
    experience_min_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    experience_max_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    experience_band: ExperienceBand = "Not specified"
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    salary_range: Optional[str] = None
    salary_min: Optional[float] = Field(default=None, ge=0.0)
    salary_max: Optional[float] = Field(default=None, ge=0.0)
    salary_currency: Optional[str] = None
    salary_period: Optional[Literal["year", "month", "hour"]] = None
    salary_normalized_annual: Optional[float] = Field(default=None, ge=0.0)
    job_description: str = Field(default="")
    application_url: str = Field(default="")
    url_valid: bool = False
    source_platform: str
    data_origin: DataOrigin = "live_api"
    is_sample_data: bool = False
    posting_date: Optional[str] = None
    retrieval_date: str
    collection_status: str = "collected"
    confidence_score: float = Field(default=0.5, ge=0.0, le=1.0)
    completeness_status: CompletenessStatus = "partial"
    extraction_method: ExtractionMethod = "hybrid"
    relevance_score: float = Field(default=0.5, ge=0.0, le=1.0)

    @field_validator("job_title", "company_name", "source_platform")
    @classmethod
    def non_empty_cleaned(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        return cleaned or "Unknown"

    @field_validator("required_skills", "preferred_skills")
    @classmethod
    def dedup_skill_list(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in values:
            cleaned = " ".join(str(item).strip().split())
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result


class SourceCollectionStatus(BaseModel):
    """Per-source adapter execution status and provenance telemetry."""

    source_name: str
    data_origin: DataOrigin
    is_sample_data: bool = False
    status: Literal["success", "empty", "rate_limited", "network_error", "skipped", "disabled"]
    fetched_count: int = 0
    matched_count: int = 0
    duration_ms: int = 0
    error_message: Optional[str] = None
    queries_used: list[str] = Field(default_factory=list)


class DeduplicationSummary(BaseModel):
    """Summary of duplicate detection across collected postings."""

    total_before_dedup: int
    duplicates_removed: int
    unique_count: int
    url_duplicates: int = 0
    fuzzy_duplicates: int = 0
    duplicate_examples: list[str] = Field(default_factory=list)
