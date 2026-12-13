"""Deterministic market analysis engine powered by Pandas and NumPy."""

from collections import Counter
from itertools import combinations

import numpy as np
import pandas as pd

from app.processing.skills_taxonomy import categorize_skill, is_emerging_technology, normalize_skill_name
from app.schemas.analysis import (
    CurrencySalaryStats,
    DistributionItem,
    MarketStatistics,
    SalaryGroupStats,
    SalaryInsightsData,
    SkillCountItem,
    SkillPairItem,
    SourceDistributionItem,
)
from app.schemas.posting import SourceCollectionStatus, StructuredJobPosting


def _compute_distribution(series: pd.Series, total: int, top_n: int = 15) -> list[DistributionItem]:
    if total == 0 or series.empty:
        return []
    counts = series.fillna("Not specified").value_counts().head(top_n)
    return [
        DistributionItem(
            label=str(label),
            count=int(count),
            percentage=round((int(count) / total) * 100.0, 1),
        )
        for label, count in counts.items()
    ]


def _normalize_title_cluster(title: str) -> str:
    """Group minor title variations cleanly while keeping distinct roles visible."""
    cleaned = " ".join((title or "").strip().split())
    # Strip trailing parenthetical location/team qualifiers e.g. "AI Engineer (Remote)"
    if "(" in cleaned and cleaned.endswith(")"):
        base = cleaned[: cleaned.rfind("(")].strip()
        if len(base) >= 4:
            cleaned = base
    return cleaned or "Unknown Role"


def compute_market_statistics(
    postings: list[StructuredJobPosting],
    *,
    total_collected: int,
    duplicates_removed: int,
    source_statuses: list[SourceCollectionStatus] | None = None,
) -> MarketStatistics:
    """Compute all demand, skill, experience, and salary analytics deterministically."""
    unique_count = len(postings)
    if unique_count == 0:
        return MarketStatistics(
            total_collected=total_collected,
            duplicates_removed=duplicates_removed,
            unique_postings=0,
            salary_summary=SalaryInsightsData(
                disclosed_count=0,
                missing_count=0,
                disclosed_percentage=0.0,
                insufficient_data_note="No postings were available to compute salary statistics.",
            ),
        )

    df = pd.DataFrame([p.model_dump() for p in postings])
    df["title_cluster"] = df["job_title"].apply(_normalize_title_cluster)

    live_count = int((df["data_origin"] == "live_api").sum())
    sample_count = int((df["data_origin"] == "sample_dataset").sum())

    # Source distribution
    status_lookup = {s.source_name: s.status for s in (source_statuses or [])}
    source_dist: list[SourceDistributionItem] = []
    for (src_name, origin, is_sample), grp in df.groupby(["source_platform", "data_origin", "is_sample_data"]):
        cnt = int(len(grp))
        source_dist.append(
            SourceDistributionItem(
                source_platform=str(src_name),
                data_origin=str(origin),
                is_sample_data=bool(is_sample),
                count=cnt,
                percentage=round((cnt / unique_count) * 100.0, 1),
                status=status_lookup.get(str(src_name), "success"),
            )
        )
    source_dist.sort(key=lambda s: s.count, reverse=True)

    # Experience & Entry-level
    exp_dist = _compute_distribution(df["experience_band"], unique_count, top_n=10)
    entry_count = int((df["experience_band"] == "Fresher / Entry (0-2 yrs)").sum())
    entry_pct = round((entry_count / unique_count) * 100.0, 1)

    # Remote breakdown
    remote_true = int(df["is_remote"].sum())
    remote_false = unique_count - remote_true
    remote_breakdown = {
        "remote": remote_true,
        "onsite_or_hybrid": remote_false,
    }

    # Skills analysis (required vs preferred, category, emerging, co-occurrence)
    req_counter: Counter[str] = Counter()
    pref_counter: Counter[str] = Counter()
    total_skill_counter: Counter[str] = Counter()
    pair_counter: Counter[tuple[str, str]] = Counter()

    for p in postings:
        req_set = {normalize_skill_name(s) for s in p.required_skills if s.strip()}
        pref_set = {normalize_skill_name(s) for s in p.preferred_skills if s.strip()} - req_set
        combined_set = sorted(req_set | pref_set)

        for s in req_set:
            req_counter[s] += 1
            total_skill_counter[s] += 1
        for s in pref_set:
            pref_counter[s] += 1
            total_skill_counter[s] += 1

        for a, b in combinations(combined_set, 2):
            pair_counter[(a, b)] += 1

    skill_items: list[SkillCountItem] = []
    skills_by_cat: dict[str, list[SkillCountItem]] = {
        "languages": [],
        "ai_ml_frameworks": [],
        "cloud_devops": [],
        "data_databases": [],
        "tools_other": [],
    }
    emerging_items: list[SkillCountItem] = []

    for skill, cnt in total_skill_counter.most_common():
        cat = categorize_skill(skill)
        item = SkillCountItem(
            skill=skill,
            category=cat,
            count=cnt,
            percentage=round((cnt / unique_count) * 100.0, 1),
            required_count=req_counter[skill],
            preferred_count=pref_counter[skill],
        )
        skill_items.append(item)
        skills_by_cat.setdefault(cat, []).append(item)
        if is_emerging_technology(skill):
            emerging_items.append(item)

    skill_pairs = [
        SkillPairItem(
            skill_a=a,
            skill_b=b,
            count=cnt,
            percentage=round((cnt / unique_count) * 100.0, 1),
        )
        for (a, b), cnt in pair_counter.most_common(12)
        if cnt >= 2
    ]

    # Salary statistics (grouped strictly by original currency; never mix USD and INR)
    salary_summary = _compute_salary_summary(df, unique_count)

    return MarketStatistics(
        total_collected=total_collected,
        duplicates_removed=duplicates_removed,
        unique_postings=unique_count,
        live_postings_count=live_count,
        sample_postings_count=sample_count,
        job_title_distribution=_compute_distribution(df["title_cluster"], unique_count, top_n=12),
        source_distribution=source_dist,
        location_distribution=_compute_distribution(df["location"], unique_count, top_n=12),
        employment_type_distribution=_compute_distribution(df["employment_type"], unique_count, top_n=8),
        remote_breakdown=remote_breakdown,
        experience_distribution=exp_dist,
        entry_level_count=entry_count,
        entry_level_percentage=entry_pct,
        top_skills=skill_items[:25],
        skills_by_category={k: v[:12] for k, v in skills_by_cat.items()},
        skill_combinations=skill_pairs,
        emerging_technologies=emerging_items[:15],
        salary_summary=salary_summary,
        completeness_distribution=_compute_distribution(df["completeness_status"], unique_count, top_n=5),
        average_confidence_score=round(float(np.mean(df["confidence_score"].to_numpy())), 2),
        average_relevance_score=round(float(np.mean(df["relevance_score"].to_numpy())), 2),
    )


def _compute_salary_summary(df: pd.DataFrame, total_postings: int) -> SalaryInsightsData:
    salary_df = df[df["salary_normalized_annual"].notna() & df["salary_currency"].notna()].copy()
    disclosed = int(len(salary_df))
    missing = total_postings - disclosed
    disclosed_pct = round((disclosed / total_postings) * 100.0, 1) if total_postings else 0.0

    if disclosed == 0:
        return SalaryInsightsData(
            disclosed_count=0,
            missing_count=missing,
            disclosed_percentage=0.0,
            by_currency=[],
            insufficient_data_note=(
                f"0 of {total_postings} postings disclosed numeric compensation ranges. "
                "Salary statistics are omitted rather than estimated."
            ),
        )

    by_currency: list[CurrencySalaryStats] = []
    for currency, grp in salary_df.groupby("salary_currency"):
        vals = grp["salary_normalized_annual"].astype(float).to_numpy()
        if len(vals) == 0:
            continue

        exp_groups: list[SalaryGroupStats] = []
        for exp_band, egrp in grp.groupby("experience_band"):
            evals = egrp["salary_normalized_annual"].astype(float).to_numpy()
            exp_groups.append(
                SalaryGroupStats(
                    group_label=str(exp_band),
                    sample_size=int(len(evals)),
                    min_salary=round(float(np.min(evals)), 0),
                    max_salary=round(float(np.max(evals)), 0),
                    mean_salary=round(float(np.mean(evals)), 0),
                    median_salary=round(float(np.median(evals)), 0),
                )
            )

        role_groups: list[SalaryGroupStats] = []
        for role_name, rgrp in grp.groupby("title_cluster"):
            rvals = rgrp["salary_normalized_annual"].astype(float).to_numpy()
            role_groups.append(
                SalaryGroupStats(
                    group_label=str(role_name),
                    sample_size=int(len(rvals)),
                    min_salary=round(float(np.min(rvals)), 0),
                    max_salary=round(float(np.max(rvals)), 0),
                    mean_salary=round(float(np.mean(rvals)), 0),
                    median_salary=round(float(np.median(rvals)), 0),
                )
            )
        role_groups.sort(key=lambda r: r.sample_size, reverse=True)

        p25 = round(float(np.percentile(vals, 25)), 0) if len(vals) >= 3 else None
        p75 = round(float(np.percentile(vals, 75)), 0) if len(vals) >= 3 else None

        by_currency.append(
            CurrencySalaryStats(
                currency=str(currency),
                sample_size=int(len(vals)),
                min_salary=round(float(np.min(vals)), 0),
                max_salary=round(float(np.max(vals)), 0),
                mean_salary=round(float(np.mean(vals)), 0),
                median_salary=round(float(np.median(vals)), 0),
                p25_salary=p25,
                p75_salary=p75,
                by_experience_band=exp_groups,
                by_role=role_groups[:8],
            )
        )

    by_currency.sort(key=lambda c: c.sample_size, reverse=True)
    note = None
    if disclosed < 5:
        note = (
            f"Only {disclosed} of {total_postings} postings ({disclosed_pct}%) disclosed compensation. "
            "Interpret salary averages and medians cautiously due to small sample size."
        )

    return SalaryInsightsData(
        disclosed_count=disclosed,
        missing_count=missing,
        disclosed_percentage=disclosed_pct,
        by_currency=by_currency,
        insufficient_data_note=note,
    )
