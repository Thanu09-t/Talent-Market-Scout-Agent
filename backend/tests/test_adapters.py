"""Tests for source adapter error handling, query filtering, and new live adapters."""

import httpx
import pytest

from app.adapters.base import compute_query_overlap
from app.adapters.himalayas import HimalayasAdapter
from app.adapters.jobicy import JobicyAdapter
from app.adapters.registry import get_active_live_keys, list_available_sources
from app.adapters.remotive import RemotiveAdapter
from app.adapters.sample_dataset import SampleDatasetAdapter
from app.config import get_settings


@pytest.mark.asyncio
async def test_adapter_handles_rate_limit_429_gracefully(monkeypatch):
    adapter = RemotiveAdapter()

    async def fake_get(self, url, params=None, headers=None):
        req = httpx.Request("GET", url)
        return httpx.Response(429, headers={"Retry-After": "0.01"}, request=req)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)
    out = await adapter.search(
        queries=["Generative AI"],
        skills=["Python"],
        location="Remote",
        include_remote=True,
        limit=10,
    )
    assert out.postings == []
    assert out.status.status == "rate_limited"
    assert "429" in (out.status.error_message or "")


@pytest.mark.asyncio
async def test_adapter_handles_network_timeout_gracefully(monkeypatch):
    adapter = RemotiveAdapter()

    async def fake_get(self, url, params=None, headers=None):
        raise httpx.ConnectTimeout("Timed out connecting to Remotive")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)
    out = await adapter.search(
        queries=["Generative AI"],
        skills=["Python"],
        location="Remote",
        include_remote=True,
        limit=10,
    )
    assert out.postings == []
    assert out.status.status == "network_error"
    assert "Network error" in (out.status.error_message or "")


@pytest.mark.asyncio
async def test_sample_dataset_adapter_labels_sample_data_explicitly():
    adapter = SampleDatasetAdapter()
    out = await adapter.search(
        queries=["Generative AI Engineer"],
        skills=["Python", "LangGraph", "RAG"],
        location="Bengaluru, India",
        include_remote=True,
        limit=20,
    )
    assert len(out.postings) >= 10
    assert out.status.is_sample_data is True
    assert all(p.is_sample_data is True and p.data_origin == "sample_dataset" for p in out.postings)


def test_compute_query_overlap_rejects_non_tech_roles_with_ai_boilerplate():
    queries = ["genAI developer", "Generative AI", "LLM Engineer", "RAG AI", "AI Agents"]
    assert (
        compute_query_overlap(
            "Account Executive - Public Sector",
            "Our company builds enterprise AI agents and generative AI automation.",
            ["Sales"],
            queries,
            [],
        )
        == 0
    )
    assert (
        compute_query_overlap(
            "Python Tutorial Writer",
            "Write Python and Django tutorials.",
            ["Writing"],
            ["python developer", "Python Backend"],
            [],
        )
        == 0
    )
    assert (
        compute_query_overlap(
            "Founding Product Engineer, AI & Full-stack",
            "Build LLM workflows with Python and RAG.",
            ["Engineering"],
            queries,
            [],
        )
        >= 1
    )


@pytest.mark.asyncio
async def test_jobicy_and_himalayas_adapters_parse_payloads(monkeypatch):
    async def fake_jobicy(self, url, params=None, headers=None):
        req = httpx.Request("GET", url)
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 991,
                        "url": "https://jobicy.com/jobs/991",
                        "jobTitle": "Generative AI Engineer",
                        "companyName": "JobicyCo",
                        "jobGeo": "Worldwide",
                        "jobType": ["Full-Time"],
                        "jobLevel": "Midweight",
                        "jobIndustry": ["Engineering"],
                        "jobDescription": "<p>Build RAG pipelines with Python and LangGraph.</p>",
                        "pubDate": "2026-12-10T10:00:00+00:00",
                        "salaryMin": 90000,
                        "salaryMax": 120000,
                        "salaryCurrency": "USD",
                        "salaryPeriod": "year",
                    }
                ]
            },
            request=req,
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_jobicy)
    j_out = await JobicyAdapter().search(
        queries=["Generative AI"], skills=["Python"], location=None, include_remote=True, limit=5
    )
    assert j_out.status.status == "success"
    assert len(j_out.postings) == 1
    assert j_out.postings[0].salary_raw == "USD 90,000 - 120,000/year"

    async def fake_himalayas(self, url, params=None, headers=None):
        req = httpx.Request("GET", url)
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "guid": "https://himalayas.app/jobs/1",
                        "applicationLink": "https://himalayas.app/jobs/1",
                        "title": "LLM Backend Engineer",
                        "companyName": "HimCo",
                        "locationRestrictions": ["India"],
                        "employmentType": "Full Time",
                        "seniority": ["Entry-level"],
                        "categories": ["AI-Engineer"],
                        "description": "<p>Python, FastAPI, LLMs.</p>",
                        "pubDate": 1797175106,
                        "minSalary": 80000,
                        "maxSalary": 110000,
                        "currency": "USD",
                        "salaryPeriod": "year",
                    }
                ]
            },
            request=req,
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_himalayas)
    h_out = await HimalayasAdapter().search(
        queries=["LLM Engineer"], skills=["Python"], location=None, include_remote=True, limit=5
    )
    assert h_out.status.status == "success"
    assert len(h_out.postings) == 1
    assert h_out.postings[0].job_title == "LLM Backend Engineer"


def test_unconfigured_adzuna_excluded_from_active_sources_until_keys_set(monkeypatch):
    monkeypatch.delenv("ADZUNA_APP_ID", raising=False)
    monkeypatch.delenv("ADZUNA_APP_KEY", raising=False)
    get_settings.cache_clear()
    try:
        assert "adzuna" not in get_active_live_keys()
        assert all(s["key"] != "adzuna" for s in list_available_sources())

        monkeypatch.setenv("ADZUNA_APP_ID", "demo-id")
        monkeypatch.setenv("ADZUNA_APP_KEY", "demo-key")
        get_settings.cache_clear()
        assert "adzuna" in get_active_live_keys()
        assert any(s["key"] == "adzuna" for s in list_available_sources())
    finally:
        get_settings.cache_clear()


def test_compute_query_overlap_prevents_generic_skill_pollution():
    genai_queries = ["Generative AI Engineer", "LLM Engineer", "RAG AI"]
    genai_skills = ["Python", "LangGraph", "RAG"]

    assert (
        compute_query_overlap(
            "Software Engineer - Python - Container Images",
            "Build Ubuntu container images using Python, Docker, and Kubernetes.",
            ["Engineering"],
            genai_queries,
            genai_skills,
        )
        == 0
    )
    assert (
        compute_query_overlap(
            "Senior QA Engineer",
            "Write Playwright tests; we use Anthropic Claude and AI agents internally.",
            ["QA"],
            genai_queries,
            genai_skills,
        )
        == 0
    )
    assert (
        compute_query_overlap(
            "Senior Python Backend Engineer",
            "Build scalable microservices with Python, FastAPI, and PostgreSQL.",
            ["Backend"],
            ["Python Developer", "Python Backend Engineer"],
            ["Python", "FastAPI"],
        )
        >= 1
    )
