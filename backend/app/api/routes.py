"""FastAPI REST endpoints for Talent Market Scout Agent."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.adapters.registry import list_available_sources
from app.config import get_settings
from app.db.database import get_db
from app.db.repository import (
    build_detail_response,
    build_status_response,
    get_postings_for_research,
    get_session_by_id,
    list_research_sessions,
)
from app.schemas.analysis import MarketStatistics
from app.schemas.report import MarketIntelligenceReport
from app.schemas.research import (
    ClarificationSubmitRequest,
    ResearchCreateRequest,
    ResearchDetailResponse,
    ResearchStatusResponse,
    ResearchSummaryResponse,
)
from app.services.export_service import generate_postings_csv, generate_report_pdf
from app.services.research_service import (
    start_research_session_and_maybe_run_sync,
    submit_clarifications_and_resume,
)

router = APIRouter(prefix="/api", tags=["Talent Market Scout"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Health check verifying database connectivity, LLM config status, and source adapters."""
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model if settings.llm_provider == "gemini" else settings.openai_model,
        "llm_configured": settings.llm_configured,
        "default_source_mode": settings.default_source_mode,
        "sources_count": len(list_available_sources()),
        "version": "1.0.0",
    }


@router.get("/sources")
def get_sources() -> dict:
    """List configured job platform adapters and clearly labelled sample datasets."""
    return {"sources": list_available_sources()}


@router.post("/research", response_model=ResearchStatusResponse, status_code=status.HTTP_201_CREATED)
async def create_research(
    payload: ResearchCreateRequest,
    db: Session = Depends(get_db),
) -> ResearchStatusResponse:
    """Start a new Talent Market Scout research session."""
    settings = get_settings()
    research_id = await start_research_session_and_maybe_run_sync(
        db,
        payload,
        run_sync=settings.is_vercel,
    )
    db.expire_all()
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=500, detail="Failed to persist research session.")
    return build_status_response(session)


@router.post("/research/{research_id}/clarify", response_model=ResearchStatusResponse)
async def clarify_research(
    research_id: str,
    payload: ClarificationSubmitRequest,
    db: Session = Depends(get_db),
) -> ResearchStatusResponse:
    """Submit clarification answers and resume the LangGraph workflow."""
    settings = get_settings()
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")

    resumed = await submit_clarifications_and_resume(
        db,
        research_id,
        payload,
        run_in_background=not settings.is_vercel,
    )
    if resumed is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")

    db.expire_all()
    refreshed = get_session_by_id(db, research_id)
    assert refreshed is not None
    return build_status_response(refreshed)


@router.get("/research", response_model=list[ResearchSummaryResponse])
def list_research(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ResearchSummaryResponse]:
    """List persisted research sessions ordered newest first."""
    return list_research_sessions(db, limit=limit, offset=offset)


@router.get("/research/{research_id}", response_model=ResearchDetailResponse)
def get_research(research_id: str, db: Session = Depends(get_db)) -> ResearchDetailResponse:
    """Retrieve complete research session details, statistics, and generated report."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")
    return build_detail_response(session)


@router.get("/research/{research_id}/status", response_model=ResearchStatusResponse)
def get_research_status(research_id: str, db: Session = Depends(get_db)) -> ResearchStatusResponse:
    """Poll live workflow execution progress and any pending clarification questions."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")
    return build_status_response(session)


@router.get("/research/{research_id}/postings")
def get_research_postings(
    research_id: str,
    search: Optional[str] = Query(default=None),
    source_platform: Optional[str] = Query(default=None),
    experience_band: Optional[str] = Query(default=None),
    skill: Optional[str] = Query(default=None),
    remote_only: Optional[bool] = Query(default=None),
    sort_by: str = Query(default="relevance_score"),
    sort_dir: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> dict:
    """Explore, search, filter, and sort extracted structured job postings."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")

    items = get_postings_for_research(
        db,
        research_id,
        search=search,
        source_platform=source_platform,
        experience_band=experience_band,
        skill=skill,
        remote_only=remote_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return {
        "research_id": research_id,
        "total": len(items),
        "items": [item.model_dump() for item in items],
    }


@router.get("/research/{research_id}/report")
def get_research_report(research_id: str, db: Session = Depends(get_db)) -> dict:
    """Retrieve the 12-section Market Intelligence Report for a completed session."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")
    if session.report is None:
        raise HTTPException(
            status_code=409,
            detail=f"Report is not yet available (current phase: {session.phase}).",
        )
    return session.report.report_json


@router.get("/research/{research_id}/export/csv")
def export_postings_csv(research_id: str, db: Session = Depends(get_db)) -> Response:
    """Download structured job postings as CSV."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")

    postings = get_postings_for_research(db, research_id)
    csv_bytes = generate_postings_csv(postings)
    filename = f"talent-market-postings-{research_id}.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/research/{research_id}/export/pdf")
def export_report_pdf(research_id: str, db: Session = Depends(get_db)) -> Response:
    """Download the 12-section Market Intelligence Report as a formatted PDF."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")
    if session.report is None:
        raise HTTPException(
            status_code=409,
            detail=f"Report is not yet ready for PDF export (current phase: {session.phase}).",
        )

    report = MarketIntelligenceReport.model_validate(session.report.report_json)
    stats = (
        MarketStatistics.model_validate(session.analysis_result.statistics_json)
        if session.analysis_result
        else None
    )
    pdf_bytes = generate_report_pdf(report, stats)
    filename = f"talent-market-report-{research_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/research/{research_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_research(research_id: str, db: Session = Depends(get_db)) -> None:
    """Delete a persisted research session and all associated records."""
    session = get_session_by_id(db, research_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Research session '{research_id}' not found.")
    db.delete(session)
    db.commit()
