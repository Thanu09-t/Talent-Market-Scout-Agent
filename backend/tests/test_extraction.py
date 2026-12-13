"""Unit tests for HTML cleaning, URL validation, experience, salary, and skill extraction."""

from app.processing.cleaner import clean_html_description, validate_and_normalize_url
from app.processing.deterministic_extractor import (
    deterministically_structure_posting,
    parse_experience,
    parse_salary,
)
from app.processing.skills_taxonomy import extract_skills_from_text
from app.schemas.posting import RawJobPosting
from app.schemas.research import NormalizedRequirements


def test_clean_html_removes_scripts_and_tags():
    raw = "<div><h2>Role</h2><p>Build <b>RAG</b> &amp; LLMs.</p><script>alert(1)</script></div>"
    cleaned = clean_html_description(raw)
    assert "alert" not in cleaned
    assert "Build RAG & LLMs." in cleaned


def test_url_validation_handles_valid_and_invalid_urls():
    assert validate_and_normalize_url("https://example.com/jobs/123?utm_source=x")[1] is True
    assert validate_and_normalize_url("http://localhost:8000/job")[1] is True
    assert validate_and_normalize_url("not-a-url")[1] is False
    assert validate_and_normalize_url("ftp://example.com/file")[1] is False
    assert validate_and_normalize_url("")[1] is False


def test_parse_experience_bands():
    label, lo, hi, band = parse_experience("Looking for 0-2 years of Python experience.")
    assert lo == 0.0 and hi == 2.0
    assert band == "Fresher / Entry (0-2 yrs)"

    label2, lo2, hi2, band2 = parse_experience("3 to 5 years in ML systems")
    assert lo2 == 3.0 and hi2 == 5.0
    assert band2 == "Mid-level (2-5 yrs)"

    label3, lo3, hi3, band3 = parse_experience("No numbers mentioned", title="Generative AI Engineer")
    assert band3 == "Not specified"


def test_parse_salary_inr_lpa_and_usd_and_missing():
    fmt, lo, hi, cur, period, annual = parse_salary("INR 12-18 LPA", "")
    assert cur == "INR"
    assert lo == 1_200_000 and hi == 1_800_000
    assert annual == 1_500_000

    fmt2, lo2, hi2, cur2, period2, annual2 = parse_salary(None, "Compensation: $120,000 - $150,000/year plus equity")
    assert cur2 == "USD"
    assert annual2 == 135_000

    fmt3, *_ = parse_salary(None, "Competitive salary and great benefits.")
    assert fmt3 is None


def test_deterministic_structure_posting_splits_required_and_preferred_skills():
    raw = RawJobPosting(
        raw_id="raw-1",
        job_title="Generative AI Engineer",
        company_name="Acme AI",
        location="Bengaluru, India",
        raw_description=(
            "<p>Must have: Python, LangGraph, RAG, FastAPI. "
            "Preferred qualifications: Docker and Kubernetes.</p>"
        ),
        application_url="invalid-url",
        source_platform="TestSource",
        data_origin="sample_dataset",
        is_sample_data=True,
        retrieval_date="2026-12-13T12:00:00Z",
    )
    norm = NormalizedRequirements(
        target_role="Generative AI Engineer",
        role_category="AI / Machine Learning",
        location="Bengaluru, India",
        skills=["Python", "LangGraph", "RAG"],
    )
    structured = deterministically_structure_posting(raw, norm, ["Generative AI Engineer"])
    assert structured.url_valid is False
    assert "Python" in structured.required_skills
    assert "LangGraph" in structured.required_skills
    assert "Docker" in structured.preferred_skills
    assert "Kubernetes" in structured.preferred_skills
    assert structured.is_sample_data is True
    assert structured.relevance_score > 0.7


def test_extract_skills_filters_non_skill_board_tags():
    skills = extract_skills_from_text(
        "Build RAG agents with Python and FastAPI.",
        extra_tags=[
            "Sonder Health",
            "Technology",
            "Generative AI Engineer",
            "AI Product Manager",
            "Software Engineering",
            "node.js",
            "postgres",
            "Databricks",
        ],
    )
    assert "Python" in skills
    assert "RAG" in skills
    assert "FastAPI" in skills
    assert "JavaScript" in skills
    assert "PostgreSQL" in skills
    assert "Databricks" in skills
    for noise in ("Sonder Health", "Technology", "Generative AI Engineer", "AI Product Manager", "Software Engineering"):
        assert noise not in skills
