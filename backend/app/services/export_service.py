"""CSV and PDF export generators for collected postings and Market Intelligence Reports."""

import csv
import io
from typing import Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.analysis import MarketStatistics
from app.schemas.posting import StructuredJobPosting
from app.schemas.report import MarketIntelligenceReport, ReportSection


def generate_postings_csv(postings: list[StructuredJobPosting]) -> bytes:
    """Export structured job postings as UTF-8 CSV with Excel-compatible BOM."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "Job Title",
            "Company",
            "Location",
            "Remote",
            "Employment Type",
            "Experience Requirement",
            "Experience Band",
            "Required Skills",
            "Preferred Skills",
            "Salary Range",
            "Salary Currency",
            "Normalized Annual Salary",
            "Source Platform",
            "Data Origin",
            "Is Sample Data",
            "Posting Date",
            "Retrieval Date",
            "Completeness Status",
            "Confidence Score",
            "Relevance Score",
            "Application URL",
        ]
    )

    for p in postings:
        writer.writerow(
            [
                p.id,
                p.job_title,
                p.company_name,
                p.location,
                "Yes" if p.is_remote else "No",
                p.employment_type,
                p.experience_requirement,
                p.experience_band,
                "; ".join(p.required_skills),
                "; ".join(p.preferred_skills),
                p.salary_range or "Not disclosed",
                p.salary_currency or "",
                f"{p.salary_normalized_annual:.0f}" if p.salary_normalized_annual else "",
                p.source_platform,
                p.data_origin,
                "Yes" if p.is_sample_data else "No",
                p.posting_date or "",
                p.retrieval_date,
                p.completeness_status,
                f"{p.confidence_score:.2f}",
                f"{p.relevance_score:.2f}",
                p.application_url,
            ]
        )

    return buf.getvalue().encode("utf-8-sig")


def _safe_para(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text or "").replace("\n", "<br/>"), style)


def generate_report_pdf(
    report: MarketIntelligenceReport,
    stats: Optional[MarketStatistics] = None,
) -> bytes:
    """Render the complete 12-section Market Intelligence Report as an enterprise PDF."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=report.title,
        author="Talent Market Scout Agent",
    )

    navy = colors.HexColor("#0A1628")
    accent = colors.HexColor("#1D4ED8")
    slate_bg = colors.HexColor("#F8FAFC")
    border_col = colors.HexColor("#CBD5E1")
    muted = colors.HexColor("#475569")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ScoutTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=navy,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "ScoutMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=muted,
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "ScoutH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=accent,
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "ScoutBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=14,
        textColor=navy,
        spaceAfter=5,
    )
    bullet_style = ParagraphStyle(
        "ScoutBullet",
        parent=body_style,
        leftIndent=10,
        firstLineIndent=-6,
        spaceAfter=3,
    )
    table_cell_style = ParagraphStyle(
        "ScoutCell",
        parent=body_style,
        fontSize=8.5,
        leading=11.5,
        spaceAfter=0,
    )

    story = [
        _safe_para(report.title, title_style),
        _safe_para(
            f"Research ID: {report.research_id}  |  Generated: {report.generated_at[:19].replace('T', ' ')} UTC  |  "
            f"Validation: {report.limitations_and_data_quality.validation_status}",
            meta_style,
        ),
    ]

    if report.limitations_and_data_quality.sample_data_disclosure:
        warn_table = Table(
            [[_safe_para(report.limitations_and_data_quality.sample_data_disclosure, table_cell_style)]],
            colWidths=[174 * mm],
        )
        warn_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                    ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#D97706")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.extend([warn_table, Spacer(1, 8)])

    def add_narrative_section(num: int, heading: str, sec: ReportSection) -> None:
        story.append(_safe_para(f"{num}. {heading}", h2_style))
        story.append(_safe_para(sec.narrative, body_style))
        if sec.observed_facts:
            story.append(_safe_para("<b>Observed Facts (Data-Backed):</b>", body_style))
            for fact in sec.observed_facts:
                story.append(_safe_para(f"• {fact}", bullet_style))
        if sec.interpretations:
            story.append(_safe_para("<b>AI Interpretations:</b>", body_style))
            for interp in sec.interpretations:
                story.append(_safe_para(f"• {interp}", bullet_style))

    # 1. Executive Summary
    add_narrative_section(1, "Executive Summary", report.executive_summary)

    # 2. Search Criteria
    story.append(_safe_para("2. Search Criteria", h2_style))
    sc = report.search_criteria
    criteria_rows = [
        [_safe_para("<b>Parameter</b>", table_cell_style), _safe_para("<b>Value</b>", table_cell_style)],
        [_safe_para("Target Role", table_cell_style), _safe_para(sc.target_role, table_cell_style)],
        [_safe_para("Related Titles", table_cell_style), _safe_para(", ".join(sc.related_titles) or "None", table_cell_style)],
        [_safe_para("Location / Remote", table_cell_style), _safe_para(f"{sc.location} (Remote included: {'Yes' if sc.include_remote else 'No'})", table_cell_style)],
        [_safe_para("Experience Level", table_cell_style), _safe_para(f"{sc.experience_level} (Flexible: {'Yes' if sc.experience_flexible else 'No'})", table_cell_style)],
        [_safe_para("Employment Type", table_cell_style), _safe_para(sc.employment_type, table_cell_style)],
        [_safe_para("Priority Skills", table_cell_style), _safe_para(", ".join(sc.priority_skills) or "Open", table_cell_style)],
        [_safe_para("Target Sample Size", table_cell_style), _safe_para(str(sc.requested_postings), table_cell_style)],
    ]
    t_crit = Table(criteria_rows, colWidths=[45 * mm, 129 * mm])
    t_crit.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), slate_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t_crit)

    # 3. Data Collection Summary
    story.append(_safe_para("3. Data Collection Summary", h2_style))
    dc = report.data_collection_summary
    story.append(
        _safe_para(
            f"Total Collected: {dc.total_collected} | Duplicates Removed: {dc.duplicates_removed} | "
            f"Unique Analysed: {dc.unique_postings_analysed} (Live API: {dc.live_postings_count}, "
            f"Sample Dataset: {dc.sample_postings_count}).",
            body_style,
        )
    )
    story.append(_safe_para(f"Data Origin Summary: {dc.data_origin_summary}", body_style))

    # 4 - 8
    add_narrative_section(4, "Job Demand Analysis", report.job_demand_analysis)
    add_narrative_section(5, "Most In-Demand Skills", report.most_in_demand_skills)

    if stats and stats.top_skills:
        skill_rows = [[
            _safe_para("<b>Skill</b>", table_cell_style),
            _safe_para("<b>Category</b>", table_cell_style),
            _safe_para("<b>Mentions</b>", table_cell_style),
            _safe_para("<b>Share</b>", table_cell_style),
        ]]
        for sk in stats.top_skills[:12]:
            skill_rows.append([
                _safe_para(sk.skill, table_cell_style),
                _safe_para(sk.category.replace("_", " "), table_cell_style),
                _safe_para(str(sk.count), table_cell_style),
                _safe_para(f"{sk.percentage}%", table_cell_style),
            ])
        t_sk = Table(skill_rows, colWidths=[58 * mm, 52 * mm, 32 * mm, 32 * mm])
        t_sk.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), slate_bg),
                    ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.extend([Spacer(1, 4), t_sk])

    add_narrative_section(6, "Experience Distribution", report.experience_distribution)
    add_narrative_section(7, "Salary Insights", report.salary_insights)
    add_narrative_section(8, "Emerging Technologies", report.emerging_technologies)

    # 9. Key Market Observations
    story.append(_safe_para("9. Key Market Observations", h2_style))
    for obs in report.key_market_observations:
        tag = "[Observed Fact]" if obs.kind == "observed_fact" else "[AI Interpretation]"
        story.append(_safe_para(f"• <b>{tag}</b> {obs.statement} <i>(Evidence: {obs.evidence_citation})</i>", bullet_style))

    # 10. Recommendations
    story.append(_safe_para("10. Recommendations and Actionable Insights", h2_style))
    for rec in report.recommendations_and_actions:
        story.append(
            _safe_para(
                f"• <b>{rec.focus_area}:</b> {rec.action} — {rec.rationale} <i>(Basis: {rec.supporting_evidence})</i>",
                bullet_style,
            )
        )

    # 11. Sources and References
    story.append(_safe_para("11. Sources and References", h2_style))
    src_rows = [[
        _safe_para("<b>Source</b>", table_cell_style),
        _safe_para("<b>Origin</b>", table_cell_style),
        _safe_para("<b>Count</b>", table_cell_style),
        _safe_para("<b>Status</b>", table_cell_style),
    ]]
    for ref in report.sources_and_references:
        src_rows.append([
            _safe_para(ref.source_platform, table_cell_style),
            _safe_para("Sample Dataset" if ref.is_sample_data else "Live API", table_cell_style),
            _safe_para(str(ref.posting_count), table_cell_style),
            _safe_para(ref.collection_status, table_cell_style),
        ])
    t_src = Table(src_rows, colWidths=[50 * mm, 32 * mm, 20 * mm, 72 * mm])
    t_src.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), slate_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t_src)

    # 12. Limitations and Data Quality
    story.append(_safe_para("12. Limitations and Data Quality", h2_style))
    lim = report.limitations_and_data_quality
    story.append(_safe_para(f"LLM Processing Mode: {lim.llm_processing_mode}", body_style))
    for item in lim.missing_data_disclosures + lim.limitations:
        story.append(_safe_para(f"• {item}", bullet_style))

    def _add_footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(muted)
        canvas.drawString(18 * mm, 10 * mm, "Talent Market Scout Agent — Evidence-Based Intelligence Brief")
        canvas.drawRightString(192 * mm, 10 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_add_footer, onLaterPages=_add_footer)
    return buffer.getvalue()
