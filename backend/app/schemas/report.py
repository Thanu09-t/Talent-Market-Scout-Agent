"""Pydantic schemas for the 12-section Market Intelligence Report."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ReportSection(BaseModel):
    """Narrative section separating observed data facts from AI interpretations."""

    narrative: str = Field(..., min_length=1)
    observed_facts: list[str] = Field(default_factory=list)
    interpretations: list[str] = Field(default_factory=list)


class SearchCriteriaSection(BaseModel):
    target_role: str
    related_titles: list[str] = Field(default_factory=list)
    location: str
    include_remote: bool
    experience_level: str
    experience_flexible: bool
    employment_type: str
    priority_skills: list[str] = Field(default_factory=list)
    requested_postings: int
    salary_expectation: Optional[str] = None
    clarifications_applied: dict[str, str] = Field(default_factory=dict)


class DataCollectionSection(BaseModel):
    total_collected: int
    duplicates_removed: int
    unique_postings_analysed: int
    live_postings_count: int
    sample_postings_count: int
    sources_queried: list[str] = Field(default_factory=list)
    retrieval_timestamp: str
    data_origin_summary: str


class EvidenceBackedObservation(BaseModel):
    statement: str
    kind: Literal["observed_fact", "ai_interpretation"]
    evidence_citation: str


class RecommendationItem(BaseModel):
    focus_area: str
    action: str
    rationale: str
    supporting_evidence: str


class SourceReferenceItem(BaseModel):
    source_platform: str
    data_origin: Literal["live_api", "sample_dataset"]
    is_sample_data: bool
    posting_count: int
    collection_status: str
    sample_urls: list[str] = Field(default_factory=list)


class LimitationsSection(BaseModel):
    limitations: list[str] = Field(default_factory=list)
    missing_data_disclosures: list[str] = Field(default_factory=list)
    sample_data_disclosure: Optional[str] = None
    llm_processing_mode: str
    validation_status: Literal["passed", "passed_with_warnings", "repaired"] = "passed"
    validation_notes: list[str] = Field(default_factory=list)


class MarketIntelligenceReport(BaseModel):
    """Complete 12-section Talent Market Intelligence Report."""

    title: str
    generated_at: str
    research_id: str

    # 1. Executive Summary
    executive_summary: ReportSection
    # 2. Search Criteria
    search_criteria: SearchCriteriaSection
    # 3. Data Collection Summary
    data_collection_summary: DataCollectionSection
    # 4. Job Demand Analysis
    job_demand_analysis: ReportSection
    # 5. Most In-Demand Skills
    most_in_demand_skills: ReportSection
    # 6. Experience Distribution
    experience_distribution: ReportSection
    # 7. Salary Insights
    salary_insights: ReportSection
    # 8. Emerging Technologies
    emerging_technologies: ReportSection
    # 9. Key Market Observations
    key_market_observations: list[EvidenceBackedObservation] = Field(default_factory=list)
    # 10. Recommendations and Actionable Insights
    recommendations_and_actions: list[RecommendationItem] = Field(default_factory=list)
    # 11. Sources and References
    sources_and_references: list[SourceReferenceItem] = Field(default_factory=list)
    # 12. Limitations and Data Quality
    limitations_and_data_quality: LimitationsSection
