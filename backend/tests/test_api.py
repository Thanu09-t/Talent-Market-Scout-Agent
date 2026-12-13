"""Integration tests for FastAPI REST endpoints and SQLite persistence."""

import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db
from app.main import create_app
from app.services.research_service import execute_research_task


@pytest.fixture()
def api_client(temp_db_session_factory):
    _engine, SessionFactory = temp_db_session_factory
    app = create_app()

    def override_get_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, SessionFactory


def test_health_and_sources_endpoints(api_client):
    client, _ = api_client
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["sources_count"] >= 5

    src_resp = client.get("/api/sources")
    assert src_resp.status_code == 200
    assert any(s["key"] == "sample_dataset" for s in src_resp.json()["sources"])


def test_not_found_returns_404(api_client):
    client, _ = api_client
    assert client.get("/api/research/nonexistent-id").status_code == 404
    assert client.get("/api/research/nonexistent-id/status").status_code == 404
    assert client.get("/api/research/nonexistent-id/postings").status_code == 404
    assert client.get("/api/research/nonexistent-id/report").status_code == 404


@pytest.mark.asyncio
async def test_full_api_lifecycle_persistence_and_exports(api_client):
    client, SessionFactory = api_client

    # Run via service directly against the test DB so test doesn't race background tasks
    from app.db.repository import create_research_session
    from app.schemas.research import ResearchCreateRequest

    research_id = "res-api-int-001"
    req = ResearchCreateRequest(
        role="Generative AI Engineer",
        location="Bengaluru, India",
        experience_level="Fresher / 0-2 years",
        employment_type="Full-time",
        skills=["Python", "LangGraph", "RAG", "LLMs"],
        postings_limit=20,
        source_mode="sample_only",
        skip_clarification=True,
    )
    db = SessionFactory()
    create_research_session(db, research_id, req)
    db.close()

    await execute_research_task(research_id, request_data=req, session_factory=SessionFactory)

    # Verify list, detail, status, postings filtering, report, CSV & PDF exports
    list_resp = client.get("/api/research")
    assert list_resp.status_code == 200
    assert any(item["research_id"] == research_id for item in list_resp.json())

    det_resp = client.get(f"/api/research/{research_id}")
    assert det_resp.status_code == 200
    detail = det_resp.json()
    assert detail["phase"] in ("completed", "completed_with_warnings")
    assert detail["statistics"]["unique_postings"] > 0

    postings_resp = client.get(f"/api/research/{research_id}/postings?skill=LangGraph")
    assert postings_resp.status_code == 200
    p_data = postings_resp.json()
    assert p_data["total"] >= 1
    assert all("LangGraph" in (p["required_skills"] + p["preferred_skills"]) for p in p_data["items"])

    report_resp = client.get(f"/api/research/{research_id}/report")
    assert report_resp.status_code == 200
    assert "executive_summary" in report_resp.json()

    csv_resp = client.get(f"/api/research/{research_id}/export/csv")
    assert csv_resp.status_code == 200
    assert "Job Title,Company,Location" in csv_resp.text

    pdf_resp = client.get(f"/api/research/{research_id}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-1.")

    # Second research session with overlapping sample postings must persist cleanly without PK collision
    research_id_2 = "res-api-int-002"
    db = SessionFactory()
    create_research_session(db, research_id_2, req)
    db.close()
    await execute_research_task(research_id_2, request_data=req, session_factory=SessionFactory)

    det_resp_2 = client.get(f"/api/research/{research_id_2}")
    assert det_resp_2.status_code == 200
    assert det_resp_2.json()["phase"] in ("completed", "completed_with_warnings")
    assert det_resp_2.json()["statistics"]["unique_postings"] > 0


def test_vercel_serverless_sync_mode_flow(api_client, monkeypatch):
    client, _SessionFactory = api_client
    monkeypatch.setenv("VERCEL", "1")
    from app.config import get_settings
    get_settings.cache_clear()
    try:
        create_resp = client.post(
            "/api/research",
            json={
                "role": "Generative AI Engineer",
                "location": "Bengaluru, India",
                "experience_level": "Fresher / 0-2 years",
                "skills": ["Python", "LangGraph"],
                "postings_limit": 15,
                "source_mode": "sample_only",
                "skip_clarification": False,
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        assert created["phase"] == "awaiting_clarification"
        rid = created["research_id"]

        clarify_resp = client.post(
            f"/api/research/{rid}/clarify",
            json={"answers": [], "proceed_with_defaults": True},
        )
        assert clarify_resp.status_code == 200
        resumed = clarify_resp.json()
        assert resumed["phase"] in ("completed", "completed_with_warnings")
        assert client.get(f"/api/research/{rid}/report").status_code == 200
    finally:
        monkeypatch.delenv("VERCEL", raising=False)
        get_settings.cache_clear()


def test_normalize_database_url_and_postgres_engine():
    from app.config import normalize_database_url
    from app.db.database import _make_engine

    norm = normalize_database_url(
        "postgres://user:pass@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require&supa=base-pooler.x&pgbouncer=true"
    )
    assert norm.startswith("postgresql+psycopg://user:pass@")
    assert "sslmode=require" in norm
    assert "supa=" not in norm
    assert "pgbouncer=" not in norm

    eng = _make_engine(norm)
    try:
        assert eng.dialect.name == "postgresql"
    finally:
        eng.dispose()
