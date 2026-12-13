"""Background execution orchestration and SQLite persistence service."""

import asyncio
from typing import Any, Optional
import uuid

from sqlalchemy.orm import Session, sessionmaker

from app.agents.nodes import apply_clarifications_to_state
from app.agents.state import ScoutGraphState
from app.agents.workflow import run_research_workflow
from app.db.database import SessionLocal
from app.db.repository import (
    create_research_session,
    get_session_by_id,
    save_analysis_result,
    save_market_report,
    save_postings_and_skills,
    update_session_progress,
    update_step_status,
)
from app.logging_config import get_logger
from app.schemas.analysis import MarketStatistics
from app.schemas.posting import StructuredJobPosting
from app.schemas.report import MarketIntelligenceReport
from app.schemas.research import ClarificationSubmitRequest, ResearchCreateRequest

logger = get_logger(__name__)

# Keep references to active background tasks so they are not garbage-collected prematurely
_ACTIVE_TASKS: dict[str, asyncio.Task[None]] = {}


def _make_progress_callback(research_id: str, session_factory=SessionLocal):
    """Build a synchronous callback that persists step transitions into SQLite immediately."""

    def _callback(payload: dict[str, Any]) -> None:
        db = session_factory()
        try:
            step_key = payload.get("step_key")
            step_status = payload.get("step_status")
            if step_key and step_status:
                update_step_status(
                    db,
                    research_id,
                    step_key,
                    step_status,
                    message=str(payload.get("status_message") or ""),
                )

            update_session_progress(
                db,
                research_id,
                phase=payload.get("phase"),
                status_message=payload.get("status_message"),
                progress_percent=payload.get("progress_percent"),
                normalized_requirements=payload.get("normalized_requirements"),
                search_plan=payload.get("search_plan"),
                clarification_required=payload.get("clarification_required"),
                clarification_questions=payload.get("clarification_questions"),
                source_statuses=payload.get("source_statuses"),
                deduplication_summary=payload.get("deduplication_summary"),
                llm_mode=payload.get("llm_mode"),
                warnings=payload.get("warnings"),
                errors=payload.get("errors"),
                total_collected=payload.get("total_collected"),
                unique_postings=payload.get("unique_postings"),
                live_postings_count=payload.get("live_postings_count"),
                sample_postings_count=payload.get("sample_postings_count"),
            )
        except Exception as exc:
            logger.exception("Failed persisting progress for %s: %s", research_id, exc)
        finally:
            db.close()

    return _callback


def _persist_final_graph_state(
    db: Session,
    research_id: str,
    final_state: ScoutGraphState,
) -> None:
    """Persist structured postings, skills, analysis results, report, and resumable state."""
    extracted = final_state.get("extracted_records") or []
    if extracted:
        postings = [StructuredJobPosting.model_validate(item) for item in extracted]
        save_postings_and_skills(db, research_id, postings)

    stats_dict = final_state.get("market_statistics")
    if stats_dict:
        stats = MarketStatistics.model_validate(stats_dict)
        save_analysis_result(db, research_id, stats)

    report_dict = final_state.get("final_report")
    if report_dict:
        report = MarketIntelligenceReport.model_validate(report_dict)
        save_market_report(db, research_id, report)

    # Save resumable graph snapshot (without bulky descriptions if completed, or full if awaiting clarification)
    snapshot = dict(final_state)
    snapshot.pop("progress_callback", None)

    dedup = final_state.get("deduplication_results") or {}
    raw_postings = final_state.get("retrieved_postings") or []
    live_cnt = sum(1 for p in raw_postings if not p.get("is_sample_data"))
    sample_cnt = sum(1 for p in raw_postings if p.get("is_sample_data"))

    update_session_progress(
        db,
        research_id,
        phase=final_state.get("phase"),
        status_message=final_state.get("status_message"),
        progress_percent=final_state.get("progress_percent"),
        normalized_requirements=final_state.get("normalized_requirements"),
        search_plan=final_state.get("search_strategy"),
        clarification_required=bool(final_state.get("clarification_required", False)),
        clarification_questions=final_state.get("clarification_questions") or [],
        clarification_answers=final_state.get("clarification_answers") or {},
        source_statuses=final_state.get("source_statuses") or [],
        deduplication_summary=dedup or None,
        graph_state=snapshot,
        llm_mode=final_state.get("llm_mode"),
        warnings=final_state.get("warnings") or [],
        errors=final_state.get("errors") or [],
        total_collected=int(dedup.get("total_before_dedup", len(raw_postings))) if dedup else len(raw_postings),
        unique_postings=len(extracted) if extracted else len(raw_postings),
        live_postings_count=live_cnt,
        sample_postings_count=sample_cnt,
    )


async def execute_research_task(
    research_id: str,
    request_data: Optional[ResearchCreateRequest] = None,
    resume_state: Optional[ScoutGraphState] = None,
    session_factory=SessionLocal,
) -> None:
    """Run or resume the research LangGraph workflow and persist results cleanly."""
    cb = _make_progress_callback(research_id, session_factory=session_factory)
    try:
        final_state = await run_research_workflow(
            research_id=research_id,
            request_criteria=request_data or (resume_state or {}).get("request_criteria", {}),
            initial_state=resume_state,
            progress_callback=cb,
        )
        db = session_factory()
        try:
            _persist_final_graph_state(db, research_id, final_state)
        finally:
            db.close()
    except Exception as exc:
        logger.exception("Research workflow failed for %s: %s", research_id, exc)
        db = session_factory()
        try:
            session = get_session_by_id(db, research_id)
            errors = list(session.errors_json or []) if session else []
            errors.append(f"Workflow execution error: {type(exc).__name__}: {exc}")
            update_session_progress(
                db,
                research_id,
                phase="failed",
                status_message=f"Execution failed: {exc}",
                errors=errors,
            )
        finally:
            db.close()
    finally:
        _ACTIVE_TASKS.pop(research_id, None)


def start_research_session(
    db: Session,
    request_data: ResearchCreateRequest,
    *,
    run_in_background: bool = True,
) -> str:
    """Create DB row and launch the LangGraph workflow task."""
    research_id = f"res-{uuid.uuid4().hex[:12]}"
    create_research_session(db, research_id, request_data)

    if run_in_background:
        task = asyncio.create_task(execute_research_task(research_id, request_data=request_data))
        _ACTIVE_TASKS[research_id] = task
    return research_id


def _session_factory_from_db(db: Session):
    return sessionmaker(bind=db.get_bind(), autoflush=False, autocommit=False, expire_on_commit=False)


async def start_research_session_and_maybe_run_sync(
    db: Session,
    request_data: ResearchCreateRequest,
    *,
    run_sync: bool = False,
) -> str:
    """Create DB row and either run inline (serverless) or launch background task."""
    research_id = start_research_session(db, request_data, run_in_background=not run_sync)
    if run_sync:
        await execute_research_task(
            research_id,
            request_data=request_data,
            session_factory=_session_factory_from_db(db),
        )
    return research_id


async def submit_clarifications_and_resume(
    db: Session,
    research_id: str,
    payload: ClarificationSubmitRequest,
    *,
    run_in_background: bool = True,
) -> Optional[ScoutGraphState]:
    """Apply clarification answers to persisted graph state and resume workflow."""
    session = get_session_by_id(db, research_id)
    if session is None:
        return None

    stored_state: ScoutGraphState = dict(session.graph_state_json or {})  # type: ignore[assignment]
    if not stored_state:
        stored_state = {
            "research_id": research_id,
            "request_criteria": session.request_criteria_json,
            "normalized_requirements": session.normalized_requirements_json,
            "clarification_questions": session.clarification_questions_json or [],
            "warnings": session.warnings_json or [],
            "errors": session.errors_json or [],
            "repair_attempts": 0,
        }

    answers_map = {a.question_id: a.answer for a in payload.answers}
    resumed_state = apply_clarifications_to_state(
        stored_state,
        answers=answers_map,
        proceed_with_defaults=payload.proceed_with_defaults,
    )

    update_step_status(
        db,
        research_id,
        "clarifying_requirements",
        "completed",
        message="Clarifications recorded; resuming search planning.",
    )
    update_session_progress(
        db,
        research_id,
        phase="planning_search",
        status_message="Clarifications applied. Resuming agent workflow...",
        progress_percent=28,
        normalized_requirements=resumed_state.get("normalized_requirements"),
        clarification_required=False,
        clarification_answers=resumed_state.get("clarification_answers") or {},
        graph_state=resumed_state,
    )

    if run_in_background:
        task = asyncio.create_task(execute_research_task(research_id, resume_state=resumed_state))
        _ACTIVE_TASKS[research_id] = task
        return resumed_state

    cb_factory = _session_factory_from_db(db)
    final_state = await run_research_workflow(
        research_id=research_id,
        request_criteria=resumed_state["request_criteria"],
        initial_state=resumed_state,
        progress_callback=_make_progress_callback(research_id, session_factory=cb_factory),
    )
    _persist_final_graph_state(db, research_id, final_state)
    return final_state
