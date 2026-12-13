"""Deterministic parser for experience, salary ranges, skills, completeness, and relevance."""

import re
from typing import Literal, Optional

from app.processing.cleaner import clean_html_description, validate_and_normalize_url
from app.processing.skills_taxonomy import extract_skills_from_text, normalize_skill_name
from app.schemas.posting import CompletenessStatus, ExperienceBand, RawJobPosting, StructuredJobPosting
from app.schemas.research import NormalizedRequirements

_EXP_RANGE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)",
    re.IGNORECASE,
)
_EXP_MIN_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+experience|experience)?",
    re.IGNORECASE,
)
_FRESHER_RE = re.compile(
    r"\b(fresher|entry[- ]level|new\s+grad|graduate|junior|intern(?:ship)?|0[- ]1\s*yrs?|0[- ]2\s*yrs?)\b",
    re.IGNORECASE,
)

# Salary patterns: LPA (India), USD/EUR/GBP annual or hourly, INR monthly
_INR_LPA_RANGE_RE = re.compile(
    r"(?:₹|INR|Rs\.?)?\s*(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*(?:LPA|Lakhs?\s*(?:per\s*annum|p\.?a\.?)?)",
    re.IGNORECASE,
)
_INR_LPA_SINGLE_RE = re.compile(
    r"(?:₹|INR|Rs\.?)?\s*(\d+(?:\.\d+)?)\s*(?:LPA|Lakhs?\s*(?:per\s*annum|p\.?a\.?)?)",
    re.IGNORECASE,
)
_CURRENCY_RANGE_RE = re.compile(
    r"(?P<cur>\$|USD|€|EUR|£|GBP|₹|INR)\s*"
    r"(?P<min>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?P<min_k>[kKmM])?\s*"
    r"(?:-|–|to)\s*"
    r"(?:(?:\$|USD|€|EUR|£|GBP|₹|INR)\s*)?"
    r"(?P<max>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?P<max_k>[kKmM])?"
    r"(?:\s*(?:/|per\s+)?(?P<period>year|yr|annum|month|mo|hour|hr))?",
    re.IGNORECASE,
)


def parse_experience(text: str, title: str = "", raw_exp: Optional[str] = None) -> tuple[str, Optional[float], Optional[float], ExperienceBand]:
    """Extract normalized experience requirements and band deterministically."""
    probe = " | ".join(part for part in [raw_exp or "", text or "", title or ""] if part)
    match = _EXP_RANGE_RE.search(probe)
    if match:
        low = float(match.group(1))
        high = float(match.group(2))
        if low <= high <= 40:
            label = f"{int(low) if low.is_integer() else low}-{int(high) if high.is_integer() else high} years"
            return label, low, high, _classify_experience_band(low, high, title)

    min_match = _EXP_MIN_RE.search(probe)
    if min_match:
        low = float(min_match.group(1))
        if low <= 40:
            label = f"{int(low) if low.is_integer() else low}+ years"
            return label, low, None, _classify_experience_band(low, None, title)

    if _FRESHER_RE.search(probe):
        is_intern = "intern" in probe.lower()
        label = "Internship / Entry-level" if is_intern else "Fresher / 0-2 years"
        return label, 0.0, 2.0, "Fresher / Entry (0-2 yrs)"

    title_lower = title.lower()
    if any(tok in title_lower for tok in ("principal", "staff", "lead", "architect", "head of")):
        return "Senior / Lead (inferred from title)", 6.0, None, "Lead / Principal (8+ yrs)" if "principal" in title_lower or "staff" in title_lower else "Senior (5-8 yrs)"
    if "senior" in title_lower or "sr." in title_lower or "sr " in title_lower:
        return "Senior (inferred from title)", 5.0, None, "Senior (5-8 yrs)"

    return "Not specified", None, None, "Not specified"


def _classify_experience_band(low: float, high: Optional[float], title: str) -> ExperienceBand:
    mid = (low + high) / 2.0 if high is not None else low
    if mid <= 2.0:
        return "Fresher / Entry (0-2 yrs)"
    if mid < 5.0:
        return "Mid-level (2-5 yrs)"
    if mid < 8.0:
        return "Senior (5-8 yrs)"
    return "Lead / Principal (8+ yrs)"


def _normalize_currency_symbol(token: str) -> str:
    t = token.strip().upper()
    if t in ("$", "USD"):
        return "USD"
    if t in ("€", "EUR"):
        return "EUR"
    if t in ("£", "GBP"):
        return "GBP"
    if t in ("₹", "INR", "RS", "RS."):
        return "INR"
    return t


def _scale_number(raw_num: str, suffix: Optional[str]) -> float:
    val = float(raw_num.replace(",", ""))
    if suffix:
        s = suffix.lower()
        if s == "k":
            val *= 1_000
        elif s == "m":
            val *= 1_000_000
    return val


def parse_salary(
    salary_raw: Optional[str],
    description: str = "",
) -> tuple[Optional[str], Optional[float], Optional[float], Optional[str], Optional[Literal["year", "month", "hour"]], Optional[float]]:
    """Parse disclosed salary range cleanly without fabricating missing numbers."""
    probe = " | ".join(p for p in [salary_raw or "", description[:2500]] if p)
    if not probe.strip():
        return None, None, None, None, None, None

    lpa_match = _INR_LPA_RANGE_RE.search(probe)
    if lpa_match:
        low = float(lpa_match.group(1)) * 100_000
        high = float(lpa_match.group(2)) * 100_000
        if 100_000 <= low <= high <= 50_000_000:
            fmt = f"INR {lpa_match.group(1)}-{lpa_match.group(2)} LPA"
            return fmt, low, high, "INR", "year", (low + high) / 2.0

    lpa_single = _INR_LPA_SINGLE_RE.search(probe)
    if lpa_single:
        val = float(lpa_single.group(1)) * 100_000
        if 100_000 <= val <= 50_000_000:
            fmt = f"INR {lpa_single.group(1)} LPA"
            return fmt, val, val, "INR", "year", val

    cur_match = _CURRENCY_RANGE_RE.search(probe)
    if cur_match:
        currency = _normalize_currency_symbol(cur_match.group("cur"))
        low = _scale_number(cur_match.group("min"), cur_match.group("min_k") or cur_match.group("max_k"))
        high = _scale_number(cur_match.group("max"), cur_match.group("max_k"))
        if low > high:
            low, high = high, low

        raw_period = (cur_match.group("period") or "").lower()
        if raw_period in ("hour", "hr"):
            period: Literal["year", "month", "hour"] = "hour"
            annual_mult = 2080.0
        elif raw_period in ("month", "mo"):
            period = "month"
            annual_mult = 12.0
        else:
            # Guard against small numbers matched without k/period (e.g. "$10-20")
            if low < 500 and currency in ("USD", "EUR", "GBP"):
                if low <= 250:
                    period = "hour"
                    annual_mult = 2080.0
                else:
                    period = "year"
                    annual_mult = 1.0
            else:
                period = "year"
                annual_mult = 1.0

        annual_avg = ((low + high) / 2.0) * annual_mult
        # Sanity bounds to prevent matching non-salary numbers
        if 5_000 <= annual_avg <= 100_000_000:
            display = salary_raw.strip() if salary_raw and len(salary_raw.strip()) <= 80 else cur_match.group(0).strip()
            return display, low, high, currency, period, annual_avg

    return None, None, None, None, None, None


def split_required_preferred_skills(
    description: str,
    extracted_skills: list[str],
) -> tuple[list[str], list[str]]:
    """Split extracted skills into required vs preferred based on section headings."""
    if not extracted_skills:
        return [], []
    lower = description.lower()
    pref_idx = -1
    for marker in ("nice to have", "preferred qualifications", "preferred skills", "bonus points", "good to have"):
        idx = lower.find(marker)
        if idx != -1 and (pref_idx == -1 or idx < pref_idx):
            pref_idx = idx

    if pref_idx == -1:
        return extracted_skills, []

    req_part = description[:pref_idx]
    pref_part = description[pref_idx:]
    req_in_top = set(s.lower() for s in extract_skills_from_text(req_part))
    pref_in_bottom = set(s.lower() for s in extract_skills_from_text(pref_part))

    required: list[str] = []
    preferred: list[str] = []
    for skill in extracted_skills:
        sl = skill.lower()
        if sl in pref_in_bottom and sl not in req_in_top:
            preferred.append(skill)
        else:
            required.append(skill)
    return required, preferred


def compute_completeness_and_confidence(
    *,
    job_title: str,
    company_name: str,
    location: str,
    employment_type: str,
    experience_requirement: str,
    required_skills: list[str],
    salary_range: Optional[str],
    description: str,
    url_valid: bool,
) -> tuple[CompletenessStatus, float]:
    """Compute posting completeness tier and deterministic confidence score."""
    score = 0.0
    if job_title and job_title != "Unknown":
        score += 0.15
    if company_name and company_name != "Unknown":
        score += 0.15
    if location and location != "Not specified":
        score += 0.10
    if employment_type and employment_type != "Not specified":
        score += 0.10
    if experience_requirement and experience_requirement != "Not specified":
        score += 0.12
    if required_skills:
        score += 0.15
    if len(description) >= 200:
        score += 0.13
    elif len(description) >= 50:
        score += 0.06
    if url_valid:
        score += 0.05
    if salary_range:
        score += 0.05

    score = round(min(1.0, score), 2)
    if score >= 0.78:
        status: CompletenessStatus = "complete"
    elif score >= 0.48:
        status = "partial"
    else:
        status = "minimal"
    return status, score


def compute_relevance_score(
    posting_title: str,
    posting_description: str,
    posting_location: str,
    is_remote: bool,
    posting_skills: list[str],
    requirements: NormalizedRequirements,
    related_titles: list[str],
) -> float:
    """Compute a transparent [0, 1] relevance score against the user's requirements."""
    score = 0.0
    title_l = posting_title.lower()
    desc_l = posting_description.lower()
    target_l = requirements.target_role.lower()

    # Role match (up to 0.45)
    target_tokens = [tok for tok in re.split(r"\W+", target_l) if len(tok) > 1]
    if target_l in title_l:
        score += 0.45
    elif any(rt.lower() in title_l for rt in related_titles):
        score += 0.35
    elif target_tokens:
        hits = sum(
            1 for t in target_tokens if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", title_l)
        )
        desc_hits = sum(
            1 for t in target_tokens if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", desc_l)
        )
        score += min(0.35, 0.28 * (hits / len(target_tokens)) + 0.12 * (desc_hits / len(target_tokens)))

    # Skills overlap (up to 0.35)
    if requirements.skills:
        posting_skill_set = {s.lower() for s in posting_skills}
        req_skills_l = [normalize_skill_name(s).lower() for s in requirements.skills]
        matched = sum(
            1
            for s in req_skills_l
            if s in posting_skill_set or re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])", desc_l)
        )
        score += 0.35 * (matched / len(req_skills_l))
    else:
        score += 0.20 if posting_skills else 0.10

    # Location / remote alignment (up to 0.20)
    if requirements.location:
        loc_tokens = [tok.strip().lower() for tok in requirements.location.split(",") if tok.strip()]
        loc_l = posting_location.lower()
        if any(tok in loc_l for tok in loc_tokens):
            score += 0.20
        elif is_remote and requirements.include_remote is not False:
            score += 0.14
        elif "worldwide" in loc_l or "anywhere" in loc_l:
            score += 0.12
    else:
        score += 0.15

    return round(min(1.0, score), 2)


def deterministically_structure_posting(
    raw: RawJobPosting,
    requirements: NormalizedRequirements,
    related_titles: list[str],
) -> StructuredJobPosting:
    """Convert a RawJobPosting into a validated StructuredJobPosting deterministically."""
    cleaned_desc = raw.cleaned_description or clean_html_description(raw.raw_description)
    url_str, url_valid = validate_and_normalize_url(raw.application_url)
    loc = (raw.location or "Not specified").strip()
    is_remote = (
        "remote" in loc.lower()
        or "anywhere" in loc.lower()
        or "worldwide" in loc.lower()
        or "remote" in raw.job_title.lower()
    )

    emp_type = raw.employment_type or _infer_employment_type(raw.job_title, cleaned_desc)
    exp_req, exp_min, exp_max, exp_band = parse_experience(
        cleaned_desc, title=raw.job_title, raw_exp=raw.experience_raw
    )
    all_skills = extract_skills_from_text(cleaned_desc + " " + raw.job_title, extra_tags=raw.tags)
    req_skills, pref_skills = split_required_preferred_skills(cleaned_desc, all_skills)
    sal_range, sal_min, sal_max, sal_cur, sal_period, sal_annual = parse_salary(
        raw.salary_raw, cleaned_desc
    )
    completeness, confidence = compute_completeness_and_confidence(
        job_title=raw.job_title,
        company_name=raw.company_name,
        location=loc,
        employment_type=emp_type,
        experience_requirement=exp_req,
        required_skills=req_skills,
        salary_range=sal_range,
        description=cleaned_desc,
        url_valid=url_valid,
    )
    relevance = compute_relevance_score(
        posting_title=raw.job_title,
        posting_description=cleaned_desc,
        posting_location=loc,
        is_remote=is_remote,
        posting_skills=all_skills,
        requirements=requirements,
        related_titles=related_titles,
    )

    return StructuredJobPosting(
        id=raw.raw_id,
        job_title=raw.job_title,
        company_name=raw.company_name,
        location=loc,
        is_remote=is_remote,
        employment_type=emp_type,
        experience_requirement=exp_req,
        experience_min_years=exp_min,
        experience_max_years=exp_max,
        experience_band=exp_band,
        required_skills=req_skills,
        preferred_skills=pref_skills,
        salary_range=sal_range,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=sal_cur,
        salary_period=sal_period,
        salary_normalized_annual=sal_annual,
        job_description=cleaned_desc,
        application_url=url_str,
        url_valid=url_valid,
        source_platform=raw.source_platform,
        data_origin=raw.data_origin,
        is_sample_data=raw.is_sample_data,
        posting_date=raw.posting_date,
        retrieval_date=raw.retrieval_date,
        collection_status=raw.collection_status,
        confidence_score=confidence,
        completeness_status=completeness,
        extraction_method="deterministic_parser",
        relevance_score=relevance,
    )


def _infer_employment_type(title: str, desc: str) -> str:
    combined = f"{title} {desc[:1200]}".lower()
    if "intern" in combined:
        return "Internship"
    if "contract" in combined or "freelance" in combined:
        return "Contract"
    if "part-time" in combined or "part time" in combined:
        return "Part-time"
    if "full-time" in combined or "full time" in combined or "permanent" in combined:
        return "Full-time"
    return "Not specified"
