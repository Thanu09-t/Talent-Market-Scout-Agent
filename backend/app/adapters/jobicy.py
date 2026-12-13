"""Jobicy public remote jobs REST API v2 adapter."""

import re
import time
from typing import Optional

from app.adapters.base import (
    BaseSourceAdapter,
    SourceAdapterOutput,
    compute_query_overlap,
    stable_posting_id,
    utc_now_iso,
)
from app.processing.cleaner import clean_html_description
from app.schemas.posting import RawJobPosting, SourceCollectionStatus


class JobicyAdapter(BaseSourceAdapter):
    name = "Jobicy"
    data_origin = "live_api"
    is_sample_data = False
    BASE_URL = "https://jobicy.com/api/v2/remote-jobs"

    @staticmethod
    def _derive_tags(queries: list[str], skills: list[str]) -> list[str]:
        candidates: list[str] = []
        stop = {"engineer", "developer", "scientist", "architect", "remote", "jobs", "and", "the", "for"}
        for sk in skills:
            tok = sk.strip().lower()
            if len(tok) >= 2 and tok not in candidates:
                candidates.append(tok)
        for q in queries:
            for tok in re.split(r"[\s,/]+", q.lower()):
                if len(tok) >= 2 and tok not in stop and tok not in candidates:
                    candidates.append(tok)
        return candidates[:2]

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
        if location and not include_remote and "remote" not in location.lower():
            return SourceAdapterOutput(
                postings=[],
                status=SourceCollectionStatus(
                    source_name=self.name,
                    data_origin="live_api",
                    is_sample_data=False,
                    status="skipped",
                    duration_ms=self._elapsed_ms(start),
                    error_message="Skipped Jobicy (remote-only source) because user excluded remote roles.",
                    queries_used=queries[:2],
                ),
            )

        param_batches: list[dict[str, str | int]] = [{"count": 50, "industry": "dev"}]
        for tag in self._derive_tags(queries, skills):
            param_batches.append({"count": 50, "tag": tag})

        collected: dict[str, RawJobPosting] = {}
        total_fetched = 0
        last_status = "empty"
        last_err: Optional[str] = None
        now_iso = utc_now_iso()

        for params in param_batches:
            data, req_status, err = await self._fetch_json_with_retry(self.BASE_URL, params=params)
            if req_status != "success" or not isinstance(data, dict):
                last_status = req_status
                last_err = err
                continue

            jobs = data.get("jobs") or []
            total_fetched += len(jobs)

            for item in jobs:
                title = str(item.get("jobTitle") or "").strip()
                company = str(item.get("companyName") or "Unknown").strip()
                url = str(item.get("url") or "").strip()
                raw_desc = str(item.get("jobDescription") or item.get("jobExcerpt") or "")
                cleaned_desc = clean_html_description(raw_desc)
                industries = [str(x) for x in (item.get("jobIndustry") or []) if x]

                if not title:
                    continue
                if compute_query_overlap(title, cleaned_desc, industries, queries, skills) < 1:
                    continue

                geo = str(item.get("jobGeo") or "Remote").strip()
                loc = f"{geo} (Remote)" if "remote" not in geo.lower() else geo
                j_types = item.get("jobType") or []
                emp_type = str(j_types[0]).strip() if isinstance(j_types, list) and j_types else "Full-time"
                j_level = str(item.get("jobLevel") or "").strip() or None

                sal_min = item.get("salaryMin")
                sal_max = item.get("salaryMax")
                sal_cur = str(item.get("salaryCurrency") or "").strip()
                sal_per = str(item.get("salaryPeriod") or "year").strip().lower()
                salary_raw = None
                if (sal_min or sal_max) and sal_cur:
                    low_v = sal_min or sal_max
                    high_v = sal_max or sal_min
                    salary_raw = f"{sal_cur} {int(low_v):,} - {int(high_v):,}/{sal_per}"

                pid = stable_posting_id(self.name, str(item.get("id") or url or f"{company}:{title}"))
                if pid not in collected:
                    collected[pid] = RawJobPosting(
                        raw_id=pid,
                        job_title=title,
                        company_name=company,
                        location=loc,
                        employment_type=emp_type,
                        experience_raw=j_level if j_level and j_level.lower() != "any" else None,
                        salary_raw=salary_raw,
                        raw_description=raw_desc,
                        cleaned_description=cleaned_desc,
                        tags=industries,
                        application_url=url,
                        source_platform=self.name,
                        data_origin="live_api",
                        is_sample_data=False,
                        posting_date=str(item.get("pubDate") or "")[:10] or None,
                        retrieval_date=now_iso,
                        collection_status="collected",
                    )
                if len(collected) >= limit:
                    break
            if len(collected) >= limit:
                break

        postings = list(collected.values())[:limit]
        final_status = "success" if postings else (last_status if last_err else "empty")
        return SourceAdapterOutput(
            postings=postings,
            status=SourceCollectionStatus(
                source_name=self.name,
                data_origin="live_api",
                is_sample_data=False,
                status=final_status,  # type: ignore[arg-type]
                fetched_count=total_fetched,
                matched_count=len(postings),
                duration_ms=self._elapsed_ms(start),
                error_message=last_err if not postings else None,
                queries_used=queries[:2],
            ),
        )
