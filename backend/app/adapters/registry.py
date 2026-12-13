"""Adapter registry for pluggable job data sources."""

from app.adapters.adzuna import AdzunaAdapter
from app.adapters.arbeitnow import ArbeitnowAdapter
from app.adapters.base import BaseSourceAdapter
from app.adapters.hackernews import HackerNewsJobsAdapter
from app.adapters.himalayas import HimalayasAdapter
from app.adapters.jobicy import JobicyAdapter
from app.adapters.remotive import RemotiveAdapter
from app.adapters.sample_dataset import SampleDatasetAdapter

_LIVE_ADAPTERS: dict[str, BaseSourceAdapter] = {
    "remotive": RemotiveAdapter(),
    "arbeitnow": ArbeitnowAdapter(),
    "hackernews": HackerNewsJobsAdapter(),
    "jobicy": JobicyAdapter(),
    "himalayas": HimalayasAdapter(),
    "adzuna": AdzunaAdapter(),
}

_SAMPLE_ADAPTER = SampleDatasetAdapter()


def get_adapter(name: str) -> BaseSourceAdapter:
    key = name.strip().lower()
    if key in _LIVE_ADAPTERS:
        return _LIVE_ADAPTERS[key]
    if key in ("sample", "sample_dataset"):
        return _SAMPLE_ADAPTER
    raise KeyError(f"Unknown source adapter: {name}")


def get_live_adapters() -> list[BaseSourceAdapter]:
    return [adapter for adapter in _LIVE_ADAPTERS.values() if adapter.is_configured()]


def get_active_live_keys() -> list[str]:
    return [key for key, adapter in _LIVE_ADAPTERS.items() if adapter.is_configured()]


def get_sample_adapter() -> SampleDatasetAdapter:
    return _SAMPLE_ADAPTER


def list_available_sources() -> list[dict[str, str | bool]]:
    sources: list[dict[str, str | bool]] = [
        {"key": k, "name": v.name, "data_origin": v.data_origin, "is_sample_data": v.is_sample_data}
        for k, v in _LIVE_ADAPTERS.items()
        if v.is_configured()
    ]
    sources.append(
        {
            "key": "sample_dataset",
            "name": _SAMPLE_ADAPTER.name,
            "data_origin": _SAMPLE_ADAPTER.data_origin,
            "is_sample_data": True,
        }
    )
    return sources
