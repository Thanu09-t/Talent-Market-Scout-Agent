"""Abstract base class and resilient HTTP helpers for job source adapters."""

from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import re
import time
from typing import Any, Optional

import httpx

from app.config import get_settings
from app.logging_config import get_logger
from app.schemas.posting import RawJobPosting, SourceCollectionStatus

logger = get_logger(__name__)


@dataclass
class SourceAdapterOutput:
    postings: list[RawJobPosting] = field(default_factory=list)
    status: SourceCollectionStatus = field(
        default_factory=lambda: SourceCollectionStatus(
            source_name="unknown",
            data_origin="live_api",
            status="empty",
        )
    )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def stable_posting_id(source: str, unique_key: str) -> str:
    digest = hashlib.sha1(f"{source}:{unique_key}".encode("utf-8")).hexdigest()[:16]
    return f"{source.lower().replace(' ', '-')}-{digest}"


def compute_query_overlap(
    title: str,
    description: str,
    tags: list[str],
    queries: list[str],
    skills: list[str],
) -> int:
    """Return relevance overlap score, filtering out non-technical roles with boilerplate AI mentions."""
    haystack = f"{title} {' '.join(tags)} {description[:2000]}".lower()
    title_l = title.lower()
    title_tags = f"{title} {' '.join(tags)}".lower()
    role_nouns = {"engineer", "developer", "scientist", "architect", "programmer", "analyst", "intern"}
    non_tech_title_markers = (
        "account executive",
        "account manager",
        "sales representative",
        "business development",
        "content reviewer",
        "tutorial writer",
        "technical writer",
        "course instructor",
        "video instructor",
        "recruiter",
        "talent acquisition",
        "customer support",
        "customer service",
        "customer success",
        "qa engineer",
        "quality assurance",
        "test engineer",
        "sdet",
        "scrum master",
        "product manager",
        "project manager",
        "data entry",
    )
    query_blob = " ".join(queries).lower()
    if any(m in title_l for m in non_tech_title_markers) and not any(m in query_blob for m in non_tech_title_markers):
        return 0

    stop = role_nouns | {"specialist", "remote", "jobs", "and", "the", "for", "with", "senior", "junior"}

    role_tokens: set[str] = set()
    for q in queries:
        for tok in re.split(r"[\s,/]+", q.lower()):
            if len(tok) >= 2 and tok not in stop:
                role_tokens.add(tok)

    skill_tokens: set[str] = set()
    for sk in skills:
        if len(sk.strip()) >= 2:
            skill_tokens.add(sk.strip().lower())

    if not role_tokens and not skill_tokens:
        return 1

    search_role_tokens = role_tokens or skill_tokens
    title_hits = sum(
        1 for tok in search_role_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", title_tags)
    )
    if title_hits >= 1:
        desc_hits = sum(
            1 for tok in search_role_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", haystack)
        )
        skill_hits = sum(
            1 for tok in skill_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", haystack)
        )
        return title_hits + desc_hits + skill_hits

    # If the title does NOT match any query specialty token, only allow it if the title is a genuine
    # technical/engineering role AND the content matches at least 2 distinct query specialty tokens
    # (preventing generic skills like Python or SQL from dragging unrelated roles into specialized searches).
    has_tech_title = any(
        re.search(rf"(?<![a-z0-9]){noun}s?(?![a-z0-9])", title_l) for noun in role_nouns
    )
    if not has_tech_title:
        return 0

    desc_hits = sum(
        1 for tok in search_role_tokens if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", haystack)
    )
    return desc_hits if desc_hits >= 2 else 0


class BaseSourceAdapter(ABC):
    """Base interface that all job platform adapters implement."""

    name: str = "Base"
    data_origin: str = "live_api"
    is_sample_data: bool = False

    def is_configured(self) -> bool:
        """Return True when required API credentials (if any) are configured."""
        return True

    @abstractmethod
    async def search(
        self,
        *,
        queries: list[str],
        skills: list[str],
        location: Optional[str],
        include_remote: bool,
        limit: int,
    ) -> SourceAdapterOutput:
        """Query the source and return RawJobPosting objects with status telemetry."""

    async def _fetch_json_with_retry(
        self,
        url: str,
        *,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> tuple[Optional[Any], str, Optional[str]]:
        """Perform GET JSON request with exponential backoff for 429 and transient errors."""
        settings = get_settings()
        timeout = settings.http_timeout_seconds
        max_retries = settings.http_max_retries
        merged_headers = {
            "User-Agent": "TalentMarketScoutAgent/1.0 (Research & Assessment Client)",
            "Accept": "application/json",
            **(headers or {}),
        }

        last_err: Optional[str] = None
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            for attempt in range(max_retries + 1):
                try:
                    resp = await client.get(url, params=params, headers=merged_headers)
                    if resp.status_code == 429:
                        retry_after = float(resp.headers.get("Retry-After", "1.5") or 1.5)
                        last_err = f"Rate limited (HTTP 429) by {self.name}"
                        if attempt < max_retries:
                            await asyncio.sleep(min(retry_after, 4.0) * (attempt + 1))
                            continue
                        return None, "rate_limited", last_err

                    if resp.status_code >= 400:
                        last_err = f"HTTP {resp.status_code} from {self.name}"
                        if resp.status_code >= 500 and attempt < max_retries:
                            await asyncio.sleep(0.8 * (attempt + 1))
                            continue
                        return None, "network_error", last_err

                    try:
                        return resp.json(), "success", None
                    except ValueError as exc:
                        return None, "network_error", f"Invalid JSON response from {self.name}: {exc}"

                except (httpx.TimeoutException, httpx.RequestError) as exc:
                    last_err = f"Network error contacting {self.name}: {type(exc).__name__}: {exc}"
                    if attempt < max_retries:
                        await asyncio.sleep(0.7 * (attempt + 1))
                        continue
                    return None, "network_error", last_err

        return None, "network_error", last_err or f"Unknown error contacting {self.name}"

    @staticmethod
    def _elapsed_ms(start_ts: float) -> int:
        return int((time.perf_counter() - start_ts) * 1000)
