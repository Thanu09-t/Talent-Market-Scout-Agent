"""LangChain @tool wrappers around pluggable job source adapters."""

import json
from typing import Optional

from langchain_core.tools import tool

from app.adapters.registry import get_active_live_keys, get_adapter


async def execute_adapter_tool(
    adapter_key: str,
    *,
    queries: list[str],
    skills: list[str],
    location: Optional[str],
    include_remote: bool,
    limit: int,
) -> dict:
    """Execute a registered source adapter and return serialized postings + status."""
    adapter = get_adapter(adapter_key)
    output = await adapter.search(
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return {
        "source_key": adapter_key,
        "status": output.status.model_dump(),
        "postings": [p.model_dump() for p in output.postings],
    }


@tool
async def search_remotive_jobs(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 25,
) -> str:
    """Search the public Remotive remote jobs REST API for matching postings."""
    res = await execute_adapter_tool(
        "remotive",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


@tool
async def search_arbeitnow_jobs(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 25,
) -> str:
    """Search the public Arbeitnow job board REST API for matching postings."""
    res = await execute_adapter_tool(
        "arbeitnow",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


@tool
async def search_hackernews_jobs(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 20,
) -> str:
    """Search Hacker News Algolia Jobs API for startup engineering roles."""
    res = await execute_adapter_tool(
        "hackernews",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


@tool
async def search_jobicy_jobs(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 25,
) -> str:
    """Search Jobicy public remote jobs REST API for engineering and AI postings."""
    res = await execute_adapter_tool(
        "jobicy",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


@tool
async def search_himalayas_jobs(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 25,
) -> str:
    """Search Himalayas public remote jobs REST API for engineering and AI postings."""
    res = await execute_adapter_tool(
        "himalayas",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


@tool
async def search_adzuna_jobs(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 25,
) -> str:
    """Search the Adzuna Jobs API when ADZUNA_APP_ID and ADZUNA_APP_KEY are configured."""
    res = await execute_adapter_tool(
        "adzuna",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


@tool
async def search_sample_benchmark_dataset(
    queries: list[str],
    skills: list[str],
    location: Optional[str] = None,
    include_remote: bool = True,
    limit: int = 50,
) -> str:
    """Query the clearly labelled local curated benchmark sample job dataset."""
    res = await execute_adapter_tool(
        "sample_dataset",
        queries=queries,
        skills=skills,
        location=location,
        include_remote=include_remote,
        limit=limit,
    )
    return json.dumps(res)


LIVE_TOOL_BY_ADAPTER_KEY = {
    "remotive": search_remotive_jobs,
    "arbeitnow": search_arbeitnow_jobs,
    "hackernews": search_hackernews_jobs,
    "jobicy": search_jobicy_jobs,
    "himalayas": search_himalayas_jobs,
    "adzuna": search_adzuna_jobs,
}

LIVE_DISCOVERY_TOOLS = list(LIVE_TOOL_BY_ADAPTER_KEY.values())


def get_active_live_tools():
    active_keys = set(get_active_live_keys())
    return [t for key, t in LIVE_TOOL_BY_ADAPTER_KEY.items() if key in active_keys]


TOOL_BY_NAME = {
    t.name: t
    for t in [*LIVE_DISCOVERY_TOOLS, search_sample_benchmark_dataset]
}
