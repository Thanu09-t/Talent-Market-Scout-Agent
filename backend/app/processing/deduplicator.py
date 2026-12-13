"""Duplicate detection across collected job postings."""

from difflib import SequenceMatcher
import re

from app.processing.cleaner import canonicalize_url_for_dedup
from app.schemas.posting import DeduplicationSummary, RawJobPosting


def _normalize_text_token(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (value or "").lower())
    return " ".join(cleaned.split())


def _is_fuzzy_duplicate(a: RawJobPosting, b: RawJobPosting) -> bool:
    """Check if two postings represent the same role at the same company & location."""
    comp_a = _normalize_text_token(a.company_name)
    comp_b = _normalize_text_token(b.company_name)
    if not comp_a or not comp_b:
        return False

    company_sim = SequenceMatcher(None, comp_a, comp_b).ratio()
    if company_sim < 0.86:
        return False

    title_a = _normalize_text_token(a.job_title)
    title_b = _normalize_text_token(b.job_title)
    title_sim = SequenceMatcher(None, title_a, title_b).ratio()
    if title_sim < 0.85:
        return False

    loc_a = _normalize_text_token(a.location)
    loc_b = _normalize_text_token(b.location)
    if loc_a and loc_b and loc_a != "not specified" and loc_b != "not specified":
        loc_sim = SequenceMatcher(None, loc_a, loc_b).ratio()
        if loc_sim < 0.65 and "remote" not in loc_a and "remote" not in loc_b:
            return False

    return True


def deduplicate_postings(
    raw_postings: list[RawJobPosting],
) -> tuple[list[RawJobPosting], DeduplicationSummary]:
    """Remove exact-URL and fuzzy company+title+location duplicates while preserving richest entries."""
    # Prefer live postings over sample postings, and longer descriptions when duplicate
    sorted_input = sorted(
        raw_postings,
        key=lambda p: (
            0 if not p.is_sample_data else 1,
            -len(p.cleaned_description or p.raw_description or ""),
        ),
    )

    unique: list[RawJobPosting] = []
    seen_urls: set[str] = set()
    url_dups = 0
    fuzzy_dups = 0
    examples: list[str] = []

    for posting in sorted_input:
        canon_url = canonicalize_url_for_dedup(posting.application_url)
        if canon_url and canon_url in seen_urls:
            url_dups += 1
            if len(examples) < 5:
                examples.append(f"URL match: {posting.job_title} @ {posting.company_name} ({posting.source_platform})")
            continue

        matched_fuzzy = any(_is_fuzzy_duplicate(posting, existing) for existing in unique)
        if matched_fuzzy:
            fuzzy_dups += 1
            if len(examples) < 5:
                examples.append(
                    f"Title/Company match: {posting.job_title} @ {posting.company_name} ({posting.source_platform})"
                )
            continue

        if canon_url:
            seen_urls.add(canon_url)
        unique.append(posting)

    summary = DeduplicationSummary(
        total_before_dedup=len(raw_postings),
        duplicates_removed=url_dups + fuzzy_dups,
        unique_count=len(unique),
        url_duplicates=url_dups,
        fuzzy_duplicates=fuzzy_dups,
        duplicate_examples=examples,
    )
    return unique, summary
