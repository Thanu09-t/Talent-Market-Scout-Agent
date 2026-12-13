"""Clearly labelled Sample Dataset adapter for offline reproducibility and fallback."""

import json
from pathlib import Path
import re
import time
from typing import Optional

from app.adapters.base import BaseSourceAdapter, SourceAdapterOutput, utc_now_iso
from app.schemas.posting import RawJobPosting, SourceCollectionStatus

SAMPLE_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_job_postings.json"


class SampleDatasetAdapter(BaseSourceAdapter):
    name = "Sample Dataset (Curated Benchmark)"
    data_origin = "sample_dataset"
    is_sample_data = True

    def _load_records(self) -> list[dict]:
        if not SAMPLE_DATA_PATH.exists():
            return []
        with SAMPLE_DATA_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []

    @staticmethod
    def _score_sample_match(
        record: dict,
        queries: list[str],
        skills: list[str],
        location: Optional[str],
        include_remote: bool,
    ) -> float:
        title = str(record.get("job_title") or "").lower()
        desc = str(record.get("description") or "").lower()
        tags = " ".join(str(t).lower() for t in (record.get("tags") or []))
        loc = str(record.get("location") or "").lower()

        # Check primary role / query relevance first
        stop = {"engineer", "developer", "specialist", "senior", "junior", "associate", "intern", "and", "the"}
        query_tokens: set[str] = set()
        for q in queries:
            for tok in re.split(r"[\s,/]+", q.lower()):
                if len(tok) >= 2 and tok not in stop:
                    query_tokens.add(tok)

        role_score = 0.0
        for q in queries:
            ql = q.lower()
            if ql in title:
                role_score = max(role_score, 3.0)
        if query_tokens:
            title_hits = sum(
                1
                for tok in query_tokens
                if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", title)
                or re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", tags)
            )
            desc_hits = sum(
                1
                for tok in query_tokens
                if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", desc)
            )
            role_score += title_hits * 1.4 + desc_hits * 0.4

        if role_score < 1.2:
            # Also allow exact skill matches when role query is broader software/AI
            skill_hits = sum(
                1
                for sk in skills
                if re.search(rf"(?<![a-z0-9]){re.escape(sk.lower())}(?![a-z0-9])", f"{title} {tags} {desc}")
            )
            if skill_hits < 2:
                return 0.0
            role_score += skill_hits * 0.7

        # Location bonus/filter
        loc_score = 0.5
        if location:
            loc_parts = [p.strip().lower() for p in location.split(",") if p.strip()]
            if any(p in loc for p in loc_parts):
                loc_score = 2.0
            elif "remote" in loc and include_remote:
                loc_score = 1.2
            elif not include_remote and "remote" in loc:
                return 0.0
            else:
                # Allow broader national/global postings at lower priority only if city not strict
                loc_score = 0.25 if "india" in loc and "india" in location.lower() else 0.05

        return role_score + loc_score

    async def search(
        self,
        *,
        queries: list[str],
        skills: list[str],
        location: Optional[str],
        include_remote: bool,
        limit: int,
    ) -> SourceAdapterOutput:
        start = time.perf_counter()
        records = self._load_records()
        now_iso = utc_now_iso()

        scored: list[tuple[float, dict]] = []
        for rec in records:
            score = self._score_sample_match(rec, queries, skills, location, include_remote)
            if score > 0:
                scored.append((score, rec))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        postings: list[RawJobPosting] = []
        for _, rec in scored[:limit]:
            postings.append(
                RawJobPosting(
                    raw_id=str(rec["id"]),
                    job_title=str(rec["job_title"]),
                    company_name=str(rec["company_name"]),
                    location=str(rec.get("location") or "Not specified"),
                    employment_type=rec.get("employment_type"),
                    experience_raw=rec.get("experience_raw"),
                    salary_raw=rec.get("salary_raw"),
                    raw_description=str(rec.get("description") or ""),
                    cleaned_description=str(rec.get("description") or ""),
                    tags=[str(t) for t in (rec.get("tags") or [])],
                    application_url=str(rec.get("application_url") or ""),
                    source_platform=self.name,
                    data_origin="sample_dataset",
                    is_sample_data=True,
                    posting_date=rec.get("posting_date"),
                    retrieval_date=now_iso,
                    collection_status="sample_dataset_loaded",
                )
            )

        return SourceAdapterOutput(
            postings=postings,
            status=SourceCollectionStatus(
                source_name=self.name,
                data_origin="sample_dataset",
                is_sample_data=True,
                status="success" if postings else "empty",
                fetched_count=len(records),
                matched_count=len(postings),
                duration_ms=self._elapsed_ms(start),
                error_message=None if postings else "No matching postings found in curated sample dataset.",
                queries_used=queries[:3],
            ),
        )
