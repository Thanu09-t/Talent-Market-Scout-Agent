"""Configurable Adzuna Jobs API adapter (active when ADZUNA_APP_ID and ADZUNA_APP_KEY are configured)."""

import time
from typing import Optional

from app.adapters.base import BaseSourceAdapter, SourceAdapterOutput, stable_posting_id, utc_now_iso
from app.config import get_settings
from app.processing.cleaner import clean_html_description
from app.schemas.posting import RawJobPosting, SourceCollectionStatus


class AdzunaAdapter(BaseSourceAdapter):
    name = "Adzuna"
    data_origin = "live_api"
    is_sample_data = False

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.adzuna_app_id and settings.adzuna_app_key)

    def _infer_country(self, location: Optional[str], default_country: str) -> str:
        loc_l = (location or "").lower()
        if any(k in loc_l for k in ("india", "bengaluru", "bangalore", "hyderabad", "mumbai", "pune", "delhi")):
            return "in"
        if any(k in loc_l for k in ("united states", "usa", "san francisco", "new york", "seattle")):
            return "us"
        if any(k in loc_l for k in ("united kingdom", "uk", "london", "manchester")):
            return "gb"
        return default_country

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
        settings = get_settings()
        if not settings.adzuna_app_id or not settings.adzuna_app_key:
            return SourceAdapterOutput(
                postings=[],
                status=SourceCollectionStatus(
                    source_name=self.name,
                    data_origin="live_api",
                    is_sample_data=False,
                    status="disabled",
                    duration_ms=self._elapsed_ms(start),
                    error_message="Adzuna API credentials (ADZUNA_APP_ID / ADZUNA_APP_KEY) are not configured.",
                ),
            )

        country = self._infer_country(location, settings.adzuna_default_country)
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        collected: list[RawJobPosting] = []
        total_fetched = 0
        last_status = "empty"
        last_err: Optional[str] = None
        now_iso = utc_now_iso()

        for q in (queries[:2] or ["AI Engineer"]):
            params: dict[str, str | int] = {
                "app_id": settings.adzuna_app_id,
                "app_key": settings.adzuna_app_key,
                "what": q,
                "results_per_page": min(limit, 50),
                "content-type": "application/json",
            }
            if location:
                params["where"] = location.split(",")[0].strip()

            data, req_status, err = await self._fetch_json_with_retry(url, params=params)
            if req_status != "success" or not isinstance(data, dict):
                last_status = req_status
                last_err = err
                continue

            results = data.get("results") or []
            total_fetched += len(results)
            for item in results:
                title = str(item.get("title") or "").strip()
                company = str((item.get("company") or {}).get("display_name") or "Unknown").strip()
                loc_str = str((item.get("location") or {}).get("display_name") or location or "Not specified")
                raw_desc = str(item.get("description") or "")
                cleaned_desc = clean_html_description(raw_desc)
                redirect_url = str(item.get("redirect_url") or "").strip()

                sal_min = item.get("salary_min")
                sal_max = item.get("salary_max")
                salary_raw = None
                if sal_min or sal_max:
                    cur = "INR" if country == "in" else ("GBP" if country == "gb" else "USD")
                    salary_raw = f"{cur} {int(sal_min or sal_max):,} - {int(sal_max or sal_min):,}/year"

                pid = stable_posting_id(self.name, str(item.get("id") or redirect_url or f"{company}:{title}"))
                collected.append(
                    RawJobPosting(
                        raw_id=pid,
                        job_title=title,
                        company_name=company,
                        location=loc_str,
                        employment_type=str(item.get("contract_time") or "Full-time").replace("_", "-").title(),
                        salary_raw=salary_raw,
                        raw_description=raw_desc,
                        cleaned_description=cleaned_desc,
                        tags=[],
                        application_url=redirect_url,
                        source_platform=self.name,
                        data_origin="live_api",
                        is_sample_data=False,
                        posting_date=str(item.get("created") or "")[:10] or None,
                        retrieval_date=now_iso,
                        collection_status="collected",
                    )
                )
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
                queries_used=queries[:2],
            ),
        )
