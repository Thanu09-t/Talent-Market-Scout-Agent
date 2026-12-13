"""Remotive public remote jobs REST API adapter."""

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


class RemotiveAdapter(BaseSourceAdapter):
    name = "Remotive"
    data_origin = "live_api"
    is_sample_data = False
    BASE_URL = "https://remotive.com/api/remote-jobs"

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
                    error_message="Skipped Remotive (remote-only source) because user excluded remote roles.",
                    queries_used=queries[:2],
                ),
            )

        collected: dict[str, RawJobPosting] = {}
        last_status = "empty"
        last_err: Optional[str] = None
        total_fetched = 0
        used_queries = queries[:3] or ["software"]

        for q in used_queries:
            data, req_status, err = await self._fetch_json_with_retry(
                self.BASE_URL,
                params={"search": q, "limit": min(limit, 50)},
            )
            if req_status != "success" or not isinstance(data, dict):
                last_status = req_status
                last_err = err
                continue

            jobs = data.get("jobs") or []
            total_fetched += len(jobs)
            now_iso = utc_now_iso()
            for item in jobs:
                title = str(item.get("title") or "").strip()
                company = str(item.get("company_name") or "Unknown").strip()
                url = str(item.get("url") or "").strip()
                raw_desc = str(item.get("description") or "")
                cleaned_desc = clean_html_description(raw_desc)
                tags = [str(t) for t in (item.get("tags") or []) if t]
                loc = str(item.get("candidate_required_location") or "Remote").strip()

                if not title or len(collected) >= limit:
                    continue
                if compute_query_overlap(title, cleaned_desc, tags, queries, skills) < 1:
                    continue

                pid = stable_posting_id(self.name, str(item.get("id") or url or f"{company}:{title}"))
                if pid not in collected:
                    collected[pid] = RawJobPosting(
                        raw_id=pid,
                        job_title=title,
                        company_name=company,
                        location=loc,
                        employment_type=str(item.get("job_type") or "Full-time").replace("_", "-").title(),
                        salary_raw=str(item.get("salary") or "").strip() or None,
                        raw_description=raw_desc,
                        cleaned_description=cleaned_desc,
                        tags=tags,
                        application_url=url,
                        source_platform=self.name,
                        data_origin="live_api",
                        is_sample_data=False,
                        posting_date=str(item.get("publication_date") or "")[:10] or None,
                        retrieval_date=now_iso,
                        collection_status="collected",
                    )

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
