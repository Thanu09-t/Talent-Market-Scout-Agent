"""Arbeitnow public job board REST API adapter."""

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


class ArbeitnowAdapter(BaseSourceAdapter):
    name = "Arbeitnow"
    data_origin = "live_api"
    is_sample_data = False
    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"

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
        collected: list[RawJobPosting] = []
        total_fetched = 0
        last_status = "empty"
        last_err: Optional[str] = None

        loc_tokens = [t.strip().lower() for t in (location or "").split(",") if t.strip()]
        now_iso = utc_now_iso()

        for page in (1, 2):
            data, req_status, err = await self._fetch_json_with_retry(self.BASE_URL, params={"page": page})
            if req_status != "success" or not isinstance(data, dict):
                last_status = req_status
                last_err = err
                break

            items = data.get("data") or []
            total_fetched += len(items)
            for item in items:
                title = str(item.get("title") or "").strip()
                company = str(item.get("company_name") or "Unknown").strip()
                url = str(item.get("url") or "").strip()
                raw_desc = str(item.get("description") or "")
                cleaned_desc = clean_html_description(raw_desc)
                tags = [str(t) for t in (item.get("tags") or []) if t]
                is_remote = bool(item.get("remote"))
                loc = str(item.get("location") or ("Remote" if is_remote else "Not specified")).strip()
                if is_remote and "remote" not in loc.lower():
                    loc = f"{loc} (Remote)"

                if not title:
                    continue
                if loc_tokens:
                    loc_match = any(tok in loc.lower() for tok in loc_tokens)
                    if not loc_match and not (include_remote and is_remote):
                        continue

                if compute_query_overlap(title, cleaned_desc, tags, queries, skills) < 1:
                    continue

                job_types = item.get("job_types") or []
                emp_type = str(job_types[0]).strip() if job_types else "Full-time"
                pid = stable_posting_id(self.name, str(item.get("slug") or url or f"{company}:{title}"))

                collected.append(
                    RawJobPosting(
                        raw_id=pid,
                        job_title=title,
                        company_name=company,
                        location=loc,
                        employment_type=emp_type,
                        raw_description=raw_desc,
                        cleaned_description=cleaned_desc,
                        tags=tags,
                        application_url=url,
                        source_platform=self.name,
                        data_origin="live_api",
                        is_sample_data=False,
                        posting_date=None,
                        retrieval_date=now_iso,
                        collection_status="collected",
                    )
                )
                if len(collected) >= limit:
                    break
            if len(collected) >= limit:
                break

        final_status = "success" if collected else (last_status if last_err else "empty")
        return SourceAdapterOutput(
            postings=collected[:limit],
            status=SourceCollectionStatus(
                source_name=self.name,
                data_origin="live_api",
                is_sample_data=False,
                status=final_status,  # type: ignore[arg-type]
                fetched_count=total_fetched,
                matched_count=len(collected),
                duration_ms=self._elapsed_ms(start),
                error_message=last_err if not collected else None,
                queries_used=queries[:3],
            ),
        )
