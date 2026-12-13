"""Himalayas public remote jobs REST API adapter."""

from datetime import datetime, timezone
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


class HimalayasAdapter(BaseSourceAdapter):
    name = "Himalayas"
    data_origin = "live_api"
    is_sample_data = False
    BASE_URL = "https://himalayas.app/jobs/api/search"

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
                    error_message="Skipped Himalayas (remote-only source) because user excluded remote roles.",
                    queries_used=queries[:2],
                ),
            )

        collected: dict[str, RawJobPosting] = {}
        total_fetched = 0
        last_status = "empty"
        last_err: Optional[str] = None
        now_iso = utc_now_iso()
        used_queries = queries[:3] or ["software"]

        for q in used_queries:
            data, req_status, err = await self._fetch_json_with_retry(
                self.BASE_URL,
                params={"q": q, "page": 1},
            )
            if req_status != "success" or not isinstance(data, dict):
                last_status = req_status
                last_err = err
                continue

            jobs = data.get("jobs") or []
            total_fetched += len(jobs)
            for item in jobs:
                title = str(item.get("title") or "").strip()
                company = str(item.get("companyName") or "Unknown").strip()
                url = str(item.get("applicationLink") or item.get("guid") or "").strip()
                raw_desc = str(item.get("description") or item.get("excerpt") or "")
                cleaned_desc = clean_html_description(raw_desc)
                categories = [str(c).replace("-", " ") for c in (item.get("categories") or []) if c]

                if not title:
                    continue
                if compute_query_overlap(title, cleaned_desc, categories, queries, skills) < 1:
                    continue

                locs = [str(l) for l in (item.get("locationRestrictions") or []) if l]
                loc_str = f"{', '.join(locs)} (Remote)" if locs else "Remote (Worldwide)"
                seniority = [str(s) for s in (item.get("seniority") or []) if s]

                sal_min = item.get("minSalary")
                sal_max = item.get("maxSalary")
                sal_cur = str(item.get("currency") or "").strip()
                sal_per = str(item.get("salaryPeriod") or "year").strip().lower()
                salary_raw = None
                if (sal_min or sal_max) and sal_cur:
                    low_v = sal_min or sal_max
                    high_v = sal_max or sal_min
                    salary_raw = f"{sal_cur} {int(low_v):,} - {int(high_v):,}/{sal_per}"

                pub_ts = item.get("pubDate")
                posting_date = None
                if isinstance(pub_ts, (int, float)) and pub_ts > 0:
                    try:
                        posting_date = datetime.fromtimestamp(pub_ts, tz=timezone.utc).strftime("%Y-%m-%d")
                    except (OverflowError, OSError, ValueError):
                        posting_date = None

                pid = stable_posting_id(self.name, str(item.get("guid") or url or f"{company}:{title}"))
                if pid not in collected:
                    collected[pid] = RawJobPosting(
                        raw_id=pid,
                        job_title=title,
                        company_name=company,
                        location=loc_str,
                        employment_type=str(item.get("employmentType") or "Full-time").strip(),
                        experience_raw=", ".join(seniority) if seniority else None,
                        salary_raw=salary_raw,
                        raw_description=raw_desc,
                        cleaned_description=cleaned_desc,
                        tags=categories[:8],
                        application_url=url,
                        source_platform=self.name,
                        data_origin="live_api",
                        is_sample_data=False,
                        posting_date=posting_date,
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
                queries_used=used_queries,
            ),
        )
