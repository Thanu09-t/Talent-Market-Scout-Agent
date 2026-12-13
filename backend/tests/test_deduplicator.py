"""Unit tests for URL and fuzzy job posting duplicate detection."""

from app.processing.deduplicator import deduplicate_postings
from app.schemas.posting import RawJobPosting


def _make_raw(
    raw_id: str,
    title: str,
    company: str,
    url: str,
    location: str = "Bengaluru, India",
    desc: str = "Build LLM systems",
    is_sample: bool = False,
) -> RawJobPosting:
    return RawJobPosting(
        raw_id=raw_id,
        job_title=title,
        company_name=company,
        location=location,
        cleaned_description=desc,
        application_url=url,
        source_platform="Test",
        data_origin="sample_dataset" if is_sample else "live_api",
        is_sample_data=is_sample,
        retrieval_date="2026-12-13T00:00:00Z",
    )


def test_deduplicate_exact_url_with_tracking_params():
    p1 = _make_raw("1", "AI Engineer", "Acme", "https://jobs.acme.com/ai-1?utm_source=remotive", desc="Short")
    p2 = _make_raw("2", "AI Engineer", "Acme", "https://jobs.acme.com/ai-1/", desc="Much longer detailed description")

    unique, summary = deduplicate_postings([p1, p2])
    assert len(unique) == 1
    assert unique[0].raw_id == "2"  # keeps richer description
    assert summary.url_duplicates == 1
    assert summary.duplicates_removed == 1


def test_deduplicate_fuzzy_company_title_location_prefers_live_over_sample():
    live = _make_raw(
        "live-1",
        "Generative AI Engineer",
        "Krutrim Labs",
        "https://live.example.com/1",
        is_sample=False,
    )
    sample = _make_raw(
        "sample-1",
        "Generative AI Engineer",
        "Krutrim Labs",
        "https://sample.example.com/1",
        is_sample=True,
    )
    different = _make_raw(
        "live-2",
        "Backend Python Engineer",
        "Krutrim Labs",
        "https://live.example.com/2",
        is_sample=False,
    )

    unique, summary = deduplicate_postings([sample, live, different])
    assert len(unique) == 2
    assert any(p.raw_id == "live-1" for p in unique)
    assert not any(p.raw_id == "sample-1" for p in unique)
    assert summary.fuzzy_duplicates == 1
