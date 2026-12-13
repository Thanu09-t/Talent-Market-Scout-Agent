"""Unit tests for deterministic Pandas & NumPy market analysis."""

from app.processing.analytics import compute_market_statistics
from app.schemas.posting import StructuredJobPosting


def test_compute_market_statistics_metrics_and_salary_by_currency():
    postings = [
        StructuredJobPosting(
            id="1",
            job_title="Generative AI Engineer",
            company_name="A",
            location="Bengaluru, India",
            is_remote=False,
            experience_band="Fresher / Entry (0-2 yrs)",
            required_skills=["Python", "LangGraph", "RAG"],
            preferred_skills=["Docker"],
            salary_range="INR 10-14 LPA",
            salary_currency="INR",
            salary_normalized_annual=1_200_000.0,
            source_platform="Sample Dataset",
            data_origin="sample_dataset",
            is_sample_data=True,
            retrieval_date="2026-12-13T00:00:00Z",
        ),
        StructuredJobPosting(
            id="2",
            job_title="Generative AI Engineer",
            company_name="B",
            location="Bengaluru, India",
            is_remote=True,
            experience_band="Fresher / Entry (0-2 yrs)",
            required_skills=["Python", "RAG", "FastAPI"],
            salary_range="INR 14-18 LPA",
            salary_currency="INR",
            salary_normalized_annual=1_600_000.0,
            source_platform="Remotive",
            data_origin="live_api",
            is_sample_data=False,
            retrieval_date="2026-12-13T00:00:00Z",
        ),
        StructuredJobPosting(
            id="3",
            job_title="AI Agent Engineer",
            company_name="C",
            location="Remote",
            is_remote=True,
            experience_band="Mid-level (2-5 yrs)",
            required_skills=["Python", "LangGraph"],
            salary_range=None,
            source_platform="Remotive",
            data_origin="live_api",
            is_sample_data=False,
            retrieval_date="2026-12-13T00:00:00Z",
        ),
    ]

    stats = compute_market_statistics(postings, total_collected=4, duplicates_removed=1)
    assert stats.total_collected == 4
    assert stats.duplicates_removed == 1
    assert stats.unique_postings == 3
    assert stats.live_postings_count == 2
    assert stats.sample_postings_count == 1
    assert stats.entry_level_count == 2
    assert stats.entry_level_percentage == 66.7
    assert stats.top_skills[0].skill == "Python"
    assert stats.top_skills[0].count == 3
    assert stats.salary_summary.disclosed_count == 2
    assert stats.salary_summary.missing_count == 1
    assert len(stats.salary_summary.by_currency) == 1
    inr = stats.salary_summary.by_currency[0]
    assert inr.currency == "INR"
    assert inr.mean_salary == 1_400_000.0
    assert inr.median_salary == 1_400_000.0


def test_compute_market_statistics_handles_empty_input():
    stats = compute_market_statistics([], total_collected=0, duplicates_removed=0)
    assert stats.unique_postings == 0
    assert stats.salary_summary.disclosed_count == 0
    assert stats.salary_summary.insufficient_data_note is not None
