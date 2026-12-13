"""Unit tests for Pydantic schemas and validation rules."""

import pytest
from pydantic import ValidationError

from app.schemas.posting import StructuredJobPosting
from app.schemas.research import ResearchCreateRequest


def test_research_create_request_normalizes_and_dedups_skills():
    req = ResearchCreateRequest(
        role="  Generative   AI Engineer ",
        location="  Bengaluru, India  ",
        skills=[" Python ", "python", "LangGraph", "RAG ", ""],
        postings_limit=50,
    )
    assert req.role == "Generative AI Engineer"
    assert req.location == "Bengaluru, India"
    assert req.skills == ["Python", "LangGraph", "RAG"]


def test_research_create_request_rejects_invalid_role_and_bounds():
    with pytest.raises(ValidationError):
        ResearchCreateRequest(role="A", postings_limit=50)

    with pytest.raises(ValidationError):
        ResearchCreateRequest(role="AI Engineer", postings_limit=2)

    with pytest.raises(ValidationError):
        ResearchCreateRequest(role="AI Engineer", postings_limit=500)


def test_structured_job_posting_dedups_skills_and_bounds():
    posting = StructuredJobPosting(
        id="p-1",
        job_title="  AI Engineer  ",
        company_name="Acme",
        source_platform="Remotive",
        retrieval_date="2026-12-13T10:00:00Z",
        required_skills=["Python", "python", "LangGraph"],
        preferred_skills=["Docker", "docker"],
        confidence_score=0.85,
        relevance_score=0.9,
    )
    assert posting.job_title == "AI Engineer"
    assert posting.required_skills == ["Python", "LangGraph"]
    assert posting.preferred_skills == ["Docker"]

    with pytest.raises(ValidationError):
        StructuredJobPosting(
            id="p-2",
            job_title="AI Engineer",
            company_name="Acme",
            source_platform="Remotive",
            retrieval_date="2026-12-13T10:00:00Z",
            confidence_score=1.5,
        )
