"""Repository functions for persisting and querying research data in SQLite."""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    AnalysisResultRecord,
    ExecutionEventRecord,
    ExtractedSkillRecord,
    JobPostingRecord,
    MarketReportRecord,
    ResearchSession,
)
from app.processing.skills_taxonomy import categorize_skill
from app.schemas.analysis import MarketStatistics
from app.schemas.posting import StructuredJobPosting
from app.schemas.report import MarketIntelligenceReport
from app.schemas.research import (
    ExecutionStepEvent,
    ResearchCreateRequest,
    ResearchDetailResponse,
    ResearchStatusResponse,
    ResearchSummaryResponse,
)

DEFAULT_WORKFLOW_STEPS: list[tuple[str, str]] = [
    ("understanding_request", "Understanding Request"),
    ("clarifying_requirements", "Clarifying Requirements"),
    ("planning_search", "Planning Search"),
    ("discovering_postings", "Discovering Postings"),
    ("extracting_information", "Extracting Information"),
    ("analysing_market", "Analysing Market"),
    ("generating_report", "Generating Report"),
    ("validating_results", "Validating Results"),
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_research_session(
    db: Session,
    research_id: str,
    request_data: ResearchCreateRequest,
) -> ResearchSession:
    """Create a new ResearchSession and seed initial workflow steps."""
    session = ResearchSession(
        id=research_id,
        role=request_data.role,
        location=request_data.location,
        experience_level=request_data.experience_level,
        employment_type=request_data.employment_type,
        postings_limit=request_data.postings_limit,
        source_mode=request_data.source_mode,
        request_criteria_json=request_data.model_dump(),
        phase="queued",
        status_message="Research request queued for execution.",
        progress_percent=5,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(session)
    for step_key, step_label in DEFAULT_WORKFLOW_STEPS:
        db.add(
            ExecutionEventRecord(
                research_id=research_id,
                step_key=step_key,
                step_label=step_label,
                status="pending",
                message="Waiting",
            )
        )
    db.commit()
    db.refresh(session)
    return session


def get_session_by_id(db: Session, research_id: str) -> Optional[ResearchSession]:
    stmt = (
        select(ResearchSession)
        .options(
            joinedload(ResearchSession.analysis_result),
            joinedload(ResearchSession.report),
            joinedload(ResearchSession.execution_events),
        )
        .where(ResearchSession.id == research_id)
    )
    return db.execute(stmt).unique().scalar_one_or_none()


def list_research_sessions(db: Session, limit: int = 50, offset: int = 0) -> list[ResearchSummaryResponse]:
    stmt = (
        select(ResearchSession)
        .options(joinedload(ResearchSession.report))
        .order_by(ResearchSession.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).unique().scalars().all()
    return [
        ResearchSummaryResponse(
            research_id=row.id,
            role=row.role,
            location=row.location,
            experience_level=row.experience_level,
            employment_type=row.employment_type,
            postings_limit=row.postings_limit,
            phase=row.phase,  # type: ignore[arg-type]
            total_collected=row.total_collected,
            unique_postings=row.unique_postings,
            live_postings_count=row.live_postings_count,
            sample_postings_count=row.sample_postings_count,
            llm_mode=row.llm_mode,
            has_report=row.report is not None,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


def update_step_status(
    db: Session,
    research_id: str,
    step_key: str,
    status: str,
    message: str = "",
    details: Optional[dict[str, Any]] = None,
) -> None:
    """Update a single workflow step event and commit."""
    stmt = select(ExecutionEventRecord).where(
        ExecutionEventRecord.research_id == research_id,
        ExecutionEventRecord.step_key == step_key,
    )
    event_row = db.execute(stmt).scalar_one_or_none()
    now_iso = _utcnow().isoformat()
    if event_row is not None:
        if status == "in_progress" and not event_row.started_at:
            event_row.started_at = now_iso
        if status in ("completed", "warning", "failed", "skipped"):
            if not event_row.started_at:
                event_row.started_at = now_iso
            event_row.completed_at = now_iso
        event_row.status = status
        event_row.message = message[:500]
        if details is not None:
            event_row.details_json = details
        db.commit()


def update_session_progress(
    db: Session,
    research_id: str,
    *,
    phase: Optional[str] = None,
    status_message: Optional[str] = None,
    progress_percent: Optional[int] = None,
    normalized_requirements: Optional[dict[str, Any]] = None,
    search_plan: Optional[dict[str, Any]] = None,
    clarification_required: Optional[bool] = None,
    clarification_questions: Optional[list[dict[str, Any]]] = None,
    clarification_answers: Optional[dict[str, str]] = None,
    source_statuses: Optional[list[dict[str, Any]]] = None,
    deduplication_summary: Optional[dict[str, Any]] = None,
    graph_state: Optional[dict[str, Any]] = None,
    llm_mode: Optional[str] = None,
    warnings: Optional[list[str]] = None,
    errors: Optional[list[str]] = None,
    total_collected: Optional[int] = None,
    unique_postings: Optional[int] = None,
    live_postings_count: Optional[int] = None,
    sample_postings_count: Optional[int] = None,
) -> None:
    """Update research session metadata fields."""
    session = db.get(ResearchSession, research_id)
    if session is None:
        return

    if phase is not None:
        session.phase = phase
    if status_message is not None:
        session.status_message = status_message[:500]
    if progress_percent is not None:
        session.progress_percent = max(0, min(100, progress_percent))
    if normalized_requirements is not None:
        session.normalized_requirements_json = normalized_requirements
    if search_plan is not None:
        session.search_plan_json = search_plan
    if clarification_required is not None:
        session.clarification_required = clarification_required
    if clarification_questions is not None:
        session.clarification_questions_json = clarification_questions
    if clarification_answers is not None:
        session.clarification_answers_json = clarification_answers
    if source_statuses is not None:
        session.source_statuses_json = source_statuses
    if deduplication_summary is not None:
        session.deduplication_summary_json = deduplication_summary
    if graph_state is not None:
        session.graph_state_json = graph_state
    if llm_mode is not None:
        session.llm_mode = llm_mode
    if warnings is not None:
        session.warnings_json = warnings
    if errors is not None:
        session.errors_json = errors
    if total_collected is not None:
        session.total_collected = total_collected
    if unique_postings is not None:
        session.unique_postings = unique_postings
    if live_postings_count is not None:
        session.live_postings_count = live_postings_count
    if sample_postings_count is not None:
        session.sample_postings_count = sample_postings_count

    session.updated_at = _utcnow()
    db.commit()


def save_postings_and_skills(
    db: Session,
    research_id: str,
    postings: list[StructuredJobPosting],
) -> None:
    """Persist structured job postings and normalized extracted skill records."""
    db.execute(delete(ExtractedSkillRecord).where(ExtractedSkillRecord.research_id == research_id))
    db.execute(delete(JobPostingRecord).where(JobPostingRecord.research_id == research_id))

    seen_db_ids: set[str] = set()
    for posting in postings:
        raw_id = posting.id
        db_posting_id = raw_id if raw_id.startswith(f"{research_id}:") else f"{research_id}:{raw_id}"
        if db_posting_id in seen_db_ids:
            continue
        seen_db_ids.add(db_posting_id)

        record = JobPostingRecord(
            id=db_posting_id,
            research_id=research_id,
            job_title=posting.job_title,
            company_name=posting.company_name,
            location=posting.location,
            is_remote=posting.is_remote,
            employment_type=posting.employment_type,
            experience_requirement=posting.experience_requirement,
            experience_min_years=posting.experience_min_years,
            experience_max_years=posting.experience_max_years,
            experience_band=posting.experience_band,
            required_skills_json=posting.required_skills,
            preferred_skills_json=posting.preferred_skills,
            salary_range=posting.salary_range,
            salary_min=posting.salary_min,
            salary_max=posting.salary_max,
            salary_currency=posting.salary_currency,
            salary_period=posting.salary_period,
            salary_normalized_annual=posting.salary_normalized_annual,
            job_description=posting.job_description,
            application_url=posting.application_url,
            url_valid=posting.url_valid,
            source_platform=posting.source_platform,
            data_origin=posting.data_origin,
            is_sample_data=posting.is_sample_data,
            posting_date=posting.posting_date,
            retrieval_date=posting.retrieval_date,
            collection_status=posting.collection_status,
            confidence_score=posting.confidence_score,
            completeness_status=posting.completeness_status,
            extraction_method=posting.extraction_method,
            relevance_score=posting.relevance_score,
        )
        db.add(record)

        for skill in posting.required_skills:
            db.add(
                ExtractedSkillRecord(
                    research_id=research_id,
                    posting_id=db_posting_id,
                    skill_name=skill,
                    category=categorize_skill(skill),
                    requirement_type="required",
                )
            )
        for skill in posting.preferred_skills:
            db.add(
                ExtractedSkillRecord(
                    research_id=research_id,
                    posting_id=db_posting_id,
                    skill_name=skill,
                    category=categorize_skill(skill),
                    requirement_type="preferred",
                )
            )

    db.commit()


def save_analysis_result(
    db: Session,
    research_id: str,
    statistics: MarketStatistics,
) -> None:
    existing = db.execute(
        select(AnalysisResultRecord).where(AnalysisResultRecord.research_id == research_id)
    ).scalar_one_or_none()
    payload = statistics.model_dump()
    if existing:
        existing.statistics_json = payload
        existing.computed_at = _utcnow()
    else:
        db.add(
            AnalysisResultRecord(
                research_id=research_id,
                statistics_json=payload,
                computed_at=_utcnow(),
            )
        )
    db.commit()


def save_market_report(
    db: Session,
    research_id: str,
    report: MarketIntelligenceReport,
) -> None:
    existing = db.execute(
        select(MarketReportRecord).where(MarketReportRecord.research_id == research_id)
    ).scalar_one_or_none()
    payload = report.model_dump()
    validation_status = report.limitations_and_data_quality.validation_status
    if existing:
        existing.title = report.title
        existing.report_json = payload
        existing.validation_status = validation_status
        existing.generated_at = _utcnow()
    else:
        db.add(
            MarketReportRecord(
                research_id=research_id,
                title=report.title,
                report_json=payload,
                validation_status=validation_status,
                generated_at=_utcnow(),
            )
        )
    db.commit()


def get_postings_for_research(
    db: Session,
    research_id: str,
    *,
    search: Optional[str] = None,
    source_platform: Optional[str] = None,
    experience_band: Optional[str] = None,
    skill: Optional[str] = None,
    remote_only: Optional[bool] = None,
    sort_by: str = "relevance_score",
    sort_dir: str = "desc",
) -> list[StructuredJobPosting]:
    """Query structured postings for a session with optional filtering & sorting."""
    stmt = select(JobPostingRecord).where(JobPostingRecord.research_id == research_id)
    if source_platform:
        stmt = stmt.where(JobPostingRecord.source_platform == source_platform)
    if experience_band:
        stmt = stmt.where(JobPostingRecord.experience_band == experience_band)
    if remote_only is True:
        stmt = stmt.where(JobPostingRecord.is_remote.is_(True))

    rows = db.execute(stmt).scalars().all()
    postings = [
        StructuredJobPosting(
            id=row.id.split(":", 1)[1] if row.id.startswith(f"{research_id}:") else row.id,
            job_title=row.job_title,
            company_name=row.company_name,
            location=row.location,
            is_remote=row.is_remote,
            employment_type=row.employment_type,
            experience_requirement=row.experience_requirement,
            experience_min_years=row.experience_min_years,
            experience_max_years=row.experience_max_years,
            experience_band=row.experience_band,  # type: ignore[arg-type]
            required_skills=row.required_skills_json or [],
            preferred_skills=row.preferred_skills_json or [],
            salary_range=row.salary_range,
            salary_min=row.salary_min,
            salary_max=row.salary_max,
            salary_currency=row.salary_currency,
            salary_period=row.salary_period,  # type: ignore[arg-type]
            salary_normalized_annual=row.salary_normalized_annual,
            job_description=row.job_description,
            application_url=row.application_url,
            url_valid=row.url_valid,
            source_platform=row.source_platform,
            data_origin=row.data_origin,  # type: ignore[arg-type]
            is_sample_data=row.is_sample_data,
            posting_date=row.posting_date,
            retrieval_date=row.retrieval_date,
            collection_status=row.collection_status,
            confidence_score=row.confidence_score,
            completeness_status=row.completeness_status,  # type: ignore[arg-type]
            extraction_method=row.extraction_method,  # type: ignore[arg-type]
            relevance_score=row.relevance_score,
        )
        for row in rows
    ]

    if search:
        q = search.strip().lower()
        postings = [
            p
            for p in postings
            if q in p.job_title.lower()
            or q in p.company_name.lower()
            or q in p.location.lower()
            or q in p.job_description.lower()
            or any(q in s.lower() for s in p.required_skills + p.preferred_skills)
        ]

    if skill:
        sq = skill.strip().lower()
        postings = [
            p for p in postings if any(sq == s.lower() or sq in s.lower() for s in p.required_skills + p.preferred_skills)
        ]

    reverse = sort_dir.lower() != "asc"
    sort_key_map = {
        "relevance_score": lambda p: p.relevance_score,
        "confidence_score": lambda p: p.confidence_score,
        "job_title": lambda p: p.job_title.lower(),
        "company_name": lambda p: p.company_name.lower(),
        "location": lambda p: p.location.lower(),
        "salary_normalized_annual": lambda p: p.salary_normalized_annual or -1.0,
        "experience_min_years": lambda p: p.experience_min_years if p.experience_min_years is not None else 99.0,
        "source_platform": lambda p: p.source_platform.lower(),
    }
    key_fn = sort_key_map.get(sort_by, sort_key_map["relevance_score"])
    postings.sort(key=key_fn, reverse=reverse)
    return postings


def build_status_response(session: ResearchSession) -> ResearchStatusResponse:
    events = [
        ExecutionStepEvent(
            step_key=e.step_key,
            step_label=e.step_label,
            status=e.status,  # type: ignore[arg-type]
            message=e.message,
            started_at=e.started_at,
            completed_at=e.completed_at,
            details=e.details_json or {},
        )
        for e in session.execution_events
    ]
    return ResearchStatusResponse(
        research_id=session.id,
        phase=session.phase,  # type: ignore[arg-type]
        status_message=session.status_message,
        progress_percent=session.progress_percent,
        clarification_required=session.clarification_required,
        clarification_questions=session.clarification_questions_json or [],
        steps=events,
        warnings=session.warnings_json or [],
        errors=session.errors_json or [],
        updated_at=session.updated_at,
    )


def build_detail_response(session: ResearchSession) -> ResearchDetailResponse:
    status_obj = build_status_response(session)
    return ResearchDetailResponse(
        research_id=session.id,
        request_criteria=ResearchCreateRequest.model_validate(session.request_criteria_json),
        normalized_requirements=session.normalized_requirements_json,
        search_plan=session.search_plan_json,
        phase=status_obj.phase,
        status_message=status_obj.status_message,
        progress_percent=status_obj.progress_percent,
        clarification_required=status_obj.clarification_required,
        clarification_questions=status_obj.clarification_questions,
        clarification_answers=session.clarification_answers_json or {},
        steps=status_obj.steps,
        source_statuses=session.source_statuses_json or [],
        deduplication_summary=session.deduplication_summary_json,
        statistics=session.analysis_result.statistics_json if session.analysis_result else None,
        report=session.report.report_json if session.report else None,
        llm_mode=session.llm_mode,
        warnings=status_obj.warnings,
        errors=status_obj.errors,
        created_at=session.created_at,
        updated_at=status_obj.updated_at,
    )
