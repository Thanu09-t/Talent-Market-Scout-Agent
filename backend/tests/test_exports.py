"""Unit tests for CSV and PDF export generation."""

from app.processing.analytics import compute_market_statistics
from app.schemas.posting import StructuredJobPosting
from app.schemas.report import (
    DataCollectionSection,
    EvidenceBackedObservation,
    LimitationsSection,
    MarketIntelligenceReport,
    RecommendationItem,
    ReportSection,
    SearchCriteriaSection,
    SourceReferenceItem,
)
from app.services.export_service import generate_postings_csv, generate_report_pdf


def test_csv_and_pdf_exports_render_cleanly():
    postings = [
        StructuredJobPosting(
            id="exp-1",
            job_title="Generative AI Engineer",
            company_name="Sample Co",
            location="Bengaluru, India",
            employment_type="Full-time",
            experience_requirement="0-2 years",
            experience_band="Fresher / Entry (0-2 yrs)",
            required_skills=["Python", "LangGraph", "RAG"],
            salary_range="INR 12-18 LPA",
            salary_currency="INR",
            salary_normalized_annual=1_500_000.0,
            application_url="https://example.org/job-1",
            url_valid=True,
            source_platform="Sample Dataset (Curated Benchmark)",
            data_origin="sample_dataset",
            is_sample_data=True,
            retrieval_date="2026-12-13T10:00:00Z",
        )
    ]
    csv_bytes = generate_postings_csv(postings)
    decoded = csv_bytes.decode("utf-8-sig")
    assert "Generative AI Engineer" in decoded
    assert "Sample Co" in decoded

    stats = compute_market_statistics(postings, total_collected=1, duplicates_removed=0)
    sec = ReportSection(narrative="Test narrative", observed_facts=["Fact 1"], interpretations=["Interp 1"])
    report = MarketIntelligenceReport(
        title="Test Market Intelligence Report",
        generated_at="2026-12-13T10:00:00Z",
        research_id="res-export-test",
        executive_summary=sec,
        search_criteria=SearchCriteriaSection(
            target_role="Generative AI Engineer",
            related_titles=["Generative AI Engineer"],
            location="Bengaluru, India",
            include_remote=True,
            experience_level="0-2 years",
            experience_flexible=True,
            employment_type="Full-time",
            priority_skills=["Python", "LangGraph"],
            requested_postings=10,
        ),
        data_collection_summary=DataCollectionSection(
            total_collected=1,
            duplicates_removed=0,
            unique_postings_analysed=1,
            live_postings_count=0,
            sample_postings_count=1,
            sources_queried=["Sample Dataset"],
            retrieval_timestamp="2026-12-13T10:00:00Z",
            data_origin_summary="1 sample posting.",
        ),
        job_demand_analysis=sec,
        most_in_demand_skills=sec,
        experience_distribution=sec,
        salary_insights=sec,
        emerging_technologies=sec,
        key_market_observations=[
            EvidenceBackedObservation(statement="Obs 1", kind="observed_fact", evidence_citation="n=1")
        ],
        recommendations_and_actions=[
            RecommendationItem(focus_area="Skills", action="Learn RAG", rationale="High demand", supporting_evidence="n=1")
        ],
        sources_and_references=[
            SourceReferenceItem(
                source_platform="Sample Dataset",
                data_origin="sample_dataset",
                is_sample_data=True,
                posting_count=1,
                collection_status="success",
                sample_urls=["https://example.org/job-1"],
            )
        ],
        limitations_and_data_quality=LimitationsSection(
            limitations=["Sample data only"],
            missing_data_disclosures=["None"],
            sample_data_disclosure="All records are sample data.",
            llm_processing_mode="deterministic_fallback",
            validation_status="passed",
        ),
    )

    pdf_bytes = generate_report_pdf(report, stats)
    assert pdf_bytes.startswith(b"%PDF-1.")
    assert len(pdf_bytes) > 1500
