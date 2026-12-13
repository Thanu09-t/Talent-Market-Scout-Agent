"""Pydantic schemas for deterministic market analysis computed via Pandas & NumPy."""

from typing import Optional

from pydantic import BaseModel, Field


class DistributionItem(BaseModel):
    label: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)


class SourceDistributionItem(BaseModel):
    source_platform: str
    data_origin: str
    is_sample_data: bool
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)
    status: str = "success"


class SkillCountItem(BaseModel):
    skill: str
    category: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)
    required_count: int = Field(ge=0)
    preferred_count: int = Field(ge=0)


class SkillPairItem(BaseModel):
    skill_a: str
    skill_b: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)


class SalaryGroupStats(BaseModel):
    group_label: str
    sample_size: int = Field(ge=0)
    min_salary: float
    max_salary: float
    mean_salary: float
    median_salary: float


class CurrencySalaryStats(BaseModel):
    currency: str
    sample_size: int = Field(ge=0)
    min_salary: float
    max_salary: float
    mean_salary: float
    median_salary: float
    p25_salary: Optional[float] = None
    p75_salary: Optional[float] = None
    by_experience_band: list[SalaryGroupStats] = Field(default_factory=list)
    by_role: list[SalaryGroupStats] = Field(default_factory=list)


class SalaryInsightsData(BaseModel):
    disclosed_count: int = 0
    missing_count: int = 0
    disclosed_percentage: float = 0.0
    by_currency: list[CurrencySalaryStats] = Field(default_factory=list)
    insufficient_data_note: Optional[str] = None


class MarketStatistics(BaseModel):
    """100% deterministic metrics computed from validated postings."""

    total_collected: int = 0
    duplicates_removed: int = 0
    unique_postings: int = 0
    live_postings_count: int = 0
    sample_postings_count: int = 0
    job_title_distribution: list[DistributionItem] = Field(default_factory=list)
    source_distribution: list[SourceDistributionItem] = Field(default_factory=list)
    location_distribution: list[DistributionItem] = Field(default_factory=list)
    employment_type_distribution: list[DistributionItem] = Field(default_factory=list)
    remote_breakdown: dict[str, int] = Field(default_factory=dict)
    experience_distribution: list[DistributionItem] = Field(default_factory=list)
    entry_level_count: int = 0
    entry_level_percentage: float = 0.0
    top_skills: list[SkillCountItem] = Field(default_factory=list)
    skills_by_category: dict[str, list[SkillCountItem]] = Field(default_factory=dict)
    skill_combinations: list[SkillPairItem] = Field(default_factory=list)
    emerging_technologies: list[SkillCountItem] = Field(default_factory=list)
    salary_summary: SalaryInsightsData = Field(default_factory=SalaryInsightsData)
    completeness_distribution: list[DistributionItem] = Field(default_factory=list)
    average_confidence_score: float = 0.0
    average_relevance_score: float = 0.0
