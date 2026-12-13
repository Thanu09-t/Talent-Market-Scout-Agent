"""SQLAlchemy ORM models for research sessions, postings, skills, analysis, reports, and events."""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ResearchSession(Base):
    __tablename__ = "research_sessions"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    role: Mapped[str] = mapped_column(String(150), index=True)
    location: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    experience_level: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    postings_limit: Mapped[int] = mapped_column(Integer, default=50)
    source_mode: Mapped[str] = mapped_column(String(32), default="auto")

    request_criteria_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    normalized_requirements_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    search_plan_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    clarification_required: Mapped[bool] = mapped_column(Boolean, default=False)
    clarification_questions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    clarification_answers_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)

    phase: Mapped[str] = mapped_column(String(48), default="queued", index=True)
    status_message: Mapped[str] = mapped_column(String(500), default="Queued")
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)

    source_statuses_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    deduplication_summary_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    graph_state_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    llm_mode: Mapped[str] = mapped_column(String(64), default="pending")
    warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    errors_json: Mapped[list[str]] = mapped_column(JSON, default=list)

    total_collected: Mapped[int] = mapped_column(Integer, default=0)
    unique_postings: Mapped[int] = mapped_column(Integer, default=0)
    live_postings_count: Mapped[int] = mapped_column(Integer, default=0)
    sample_postings_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    postings: Mapped[list["JobPostingRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    skills: Mapped[list["ExtractedSkillRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    analysis_result: Mapped[Optional["AnalysisResultRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )
    report: Mapped[Optional["MarketReportRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )
    execution_events: Mapped[list["ExecutionEventRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ExecutionEventRecord.id"
    )


class JobPostingRecord(Base):
    __tablename__ = "job_postings"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    research_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("research_sessions.id", ondelete="CASCADE"), index=True
    )
    job_title: Mapped[str] = mapped_column(String(255), index=True)
    company_name: Mapped[str] = mapped_column(String(255), index=True)
    location: Mapped[str] = mapped_column(String(255), default="Not specified")
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False)
    employment_type: Mapped[str] = mapped_column(String(100), default="Not specified")
    experience_requirement: Mapped[str] = mapped_column(String(150), default="Not specified")
    experience_min_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    experience_max_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    experience_band: Mapped[str] = mapped_column(String(64), default="Not specified", index=True)

    required_skills_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferred_skills_json: Mapped[list[str]] = mapped_column(JSON, default=list)

    salary_range: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    salary_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    salary_period: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    salary_normalized_annual: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    job_description: Mapped[str] = mapped_column(Text, default="")
    application_url: Mapped[str] = mapped_column(String(1000), default="")
    url_valid: Mapped[bool] = mapped_column(Boolean, default=False)

    source_platform: Mapped[str] = mapped_column(String(120), index=True)
    data_origin: Mapped[str] = mapped_column(String(32), default="live_api")
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=False)
    posting_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    retrieval_date: Mapped[str] = mapped_column(String(64))
    collection_status: Mapped[str] = mapped_column(String(64), default="collected")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.5)
    completeness_status: Mapped[str] = mapped_column(String(32), default="partial")
    extraction_method: Mapped[str] = mapped_column(String(32), default="hybrid")
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)

    session: Mapped["ResearchSession"] = relationship(back_populates="postings")
    posting_skills: Mapped[list["ExtractedSkillRecord"]] = relationship(
        back_populates="posting", cascade="all, delete-orphan"
    )


class ExtractedSkillRecord(Base):
    __tablename__ = "extracted_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("research_sessions.id", ondelete="CASCADE"), index=True
    )
    posting_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("job_postings.id", ondelete="CASCADE"), index=True
    )
    skill_name: Mapped[str] = mapped_column(String(120), index=True)
    category: Mapped[str] = mapped_column(String(64), default="tools_other")
    requirement_type: Mapped[str] = mapped_column(String(24), default="required")

    session: Mapped["ResearchSession"] = relationship(back_populates="skills")
    posting: Mapped["JobPostingRecord"] = relationship(back_populates="posting_skills")


class AnalysisResultRecord(Base):
    __tablename__ = "analysis_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("research_sessions.id", ondelete="CASCADE"), unique=True
    )
    statistics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    session: Mapped["ResearchSession"] = relationship(back_populates="analysis_result")


class MarketReportRecord(Base):
    __tablename__ = "market_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("research_sessions.id", ondelete="CASCADE"), unique=True
    )
    title: Mapped[str] = mapped_column(String(300))
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    validation_status: Mapped[str] = mapped_column(String(32), default="passed")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    session: Mapped["ResearchSession"] = relationship(back_populates="report")


class ExecutionEventRecord(Base):
    __tablename__ = "execution_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("research_sessions.id", ondelete="CASCADE"), index=True
    )
    step_key: Mapped[str] = mapped_column(String(64))
    step_label: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(32))
    message: Mapped[str] = mapped_column(String(500), default="")
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    started_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    session: Mapped["ResearchSession"] = relationship(back_populates="execution_events")
