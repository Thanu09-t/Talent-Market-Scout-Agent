"""Hacker News Algolia Jobs API adapter."""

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


class HackerNewsJobsAdapter(BaseSourceAdapter):
    name = "Hacker News Jobs"
    data_origin = "live_api"
    is_sample_data = False
    BASE_URL = "https://hn.algolia.com/api/v1/search_by_date"

    @staticmethod
    def _parse_company_and_title(raw_title: str) -> tuple[str, str]:
        # Typical HN job title: "Acme (YC S23) is hiring a Generative AI Engineer" or "Acme (YC W15) – Hiring ..."
        match = re.match(
            r"^(?P<company>.+?)\s+(?:\([^)]*\)\s+)?(?:is\s+hiring|is\s+looking\s+for|[-–:]\s*hiring)\s+(?P<role>.+)$",
            raw_title,
            re.I,
        )
        if match:
            return match.group("company").strip(), match.group("role").strip(" .")
        yc_match = re.match(r"^(?P<company>.+?)\s+\(YC\s+[A-Z0-9]+\)\s*[-–:]?\s*(?P<role>.+)$", raw_title, re.I)
        if yc_match:
            return yc_match.group("company").strip(), yc_match.group("role").strip(" .")
        return "YC / HN Startup", raw_title.strip()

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
        collected: dict[str, RawJobPosting] = {}
        total_fetched = 0
        last_status = "empty"
        last_err: Optional[str] = None
        used_queries = queries[:2] or ["AI Engineer"]
        now_iso = utc_now_iso()
        # Filter to recent postings (last 365 days) to avoid 2013-2016 archive results
        cutoff_epoch = int(time.time()) - 365 * 86400

        for q in used_queries:
            data, req_status, err = await self._fetch_json_with_retry(
                self.BASE_URL,
                params={
                    "tags": "job",
                    "query": q,
                    "numericFilters": f"created_at_i>{cutoff_epoch}",
                    "hitsPerPage": min(limit, 30),
                },
            )
            if req_status != "success" or not isinstance(data, dict):
                last_status = req_status
                last_err = err
                continue

            hits = data.get("hits") or []
            total_fetched += len(hits)
            for hit in hits:
                raw_title = str(hit.get("title") or "").strip()
                if not raw_title:
                    continue
                company, role_title = self._parse_company_and_title(raw_title)
                raw_text = str(hit.get("story_text") or raw_title)
                cleaned_desc = clean_html_description(raw_text)
                if len(cleaned_desc) < 20:
                    cleaned_desc = raw_title

                if compute_query_overlap(role_title, cleaned_desc, [], queries, skills) < 1:
                    continue

                object_id = str(hit.get("objectID") or "")
                url = str(hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}").strip()
                loc = "Remote / Hybrid (HN Startup)" if "remote" in cleaned_desc.lower() else "San Francisco / Global"
                pid = stable_posting_id(self.name, object_id or url)

                if pid not in collected:
                    collected[pid] = RawJobPosting(
                        raw_id=pid,
                        job_title=role_title[:140],
                        company_name=company[:120],
                        location=loc,
                        employment_type="Full-time",
                        raw_description=raw_text,
                        cleaned_description=cleaned_desc,
                        tags=[],
                        application_url=url,
                        source_platform=self.name,
                        data_origin="live_api",
                        is_sample_data=False,
                        posting_date=str(hit.get("created_at") or "")[:10] or None,
                        retrieval_date=now_iso,
                        collection_status="collected",
                    )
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
