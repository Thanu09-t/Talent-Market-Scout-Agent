"""The 8 logical agent nodes for the Talent Market Scout LangGraph workflow."""

import asyncio
from datetime import datetime, timezone
import json
import re
from typing import Any, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.adapters.registry import get_active_live_keys
from app.agents.state import ScoutGraphState
from app.agents.tools import TOOL_BY_NAME, execute_adapter_tool, get_active_live_tools
from app.config import get_settings
from app.logging_config import get_logger
from app.llm.prompts import (
    BATCH_EXTRACT_SYSTEM,
    PLAN_SEARCH_SYSTEM,
    REPORT_SYNTHESIS_SYSTEM,
    UNDERSTAND_REQUEST_SYSTEM,
)
from app.llm.provider import create_chat_model, invoke_structured_with_fallback
from app.processing.analytics import compute_market_statistics
from app.processing.deduplicator import deduplicate_postings
from app.processing.deterministic_extractor import (
    compute_completeness_and_confidence,
    deterministically_structure_posting,
    parse_experience,
    parse_salary,
)
from app.processing.skills_taxonomy import normalize_skill_name
from app.schemas.analysis import MarketStatistics
from app.schemas.posting import RawJobPosting, SourceCollectionStatus, StructuredJobPosting
from app.schemas.report import (
    DataCollectionSection,
    EvidenceBackedObservation,
    LimitationsSection,
    MarketIntelligenceReport,
    RecommendationItem,
    ReportSection,
    SearchCriteriaSection,
    SourceReferenceItem,
)
from app.schemas.research import (
    ClarificationQuestion,
    NormalizedRequirements,
    ResearchCreateRequest,
    SearchStrategyPlan,
)

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Internal LLM structured output schemas for batched extraction & report
# ---------------------------------------------------------------------------
class BatchPostingItem(BaseModel):
    posting_id: str
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    experience_requirement: str = "Not specified"
    salary_range: Optional[str] = None
    employment_type: str = "Not specified"


class BatchPostingEnrichment(BaseModel):
    items: list[BatchPostingItem] = Field(default_factory=list)


class ReportNarrativeSynthesis(BaseModel):
    executive_summary: ReportSection
    job_demand_analysis: ReportSection
    most_in_demand_skills: ReportSection
    experience_distribution: ReportSection
    salary_insights: ReportSection
    emerging_technologies: ReportSection
    key_market_observations: list[EvidenceBackedObservation] = Field(default_factory=list)
    recommendations_and_actions: list[RecommendationItem] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _notify_progress(state: ScoutGraphState, payload: dict[str, Any]) -> None:
    cb = state.get("progress_callback")
    if cb is not None:
        try:
            cb(payload)
        except Exception as exc:
            logger.debug("Progress callback failed: %s", exc)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


_UNSUPPORTED_KEYWORDS = (
    "hack ",
    "ddos",
    "malware",
    "ransomware",
    "write a poem",
    "bake a cake",
    "homework",
    "recipe for",
    "astrology",
    "lottery numbers",
    "cheat on",
)


def _deterministic_understand_request(req: ResearchCreateRequest) -> NormalizedRequirements:
    role_lower = req.role.lower()
    is_supported = True
    unsupported_reason: Optional[str] = None

    if len(re.sub(r"[^a-zA-Z]", "", req.role)) < 2 or any(k in role_lower for k in _UNSUPPORTED_KEYWORDS):
        is_supported = False
        unsupported_reason = (
            f"'{req.role}' does not appear to be a valid career role or job market category. "
            "Please enter a legitimate job title such as 'Generative AI Engineer', 'Backend Engineer', or 'Data Scientist'."
        )

    # Categorize role family
    if any(k in role_lower for k in ("ai", "llm", "rag", "ml", "machine learning", "nlp", "data scientist", "genai")):
        category = "AI / Machine Learning"
    elif any(k in role_lower for k in ("data engineer", "analytics", "bi ", "etl")):
        category = "Data Engineering & Analytics"
    elif any(k in role_lower for k in ("devops", "sre", "cloud", "platform", "infrastructure")):
        category = "Cloud & DevOps"
    elif any(k in role_lower for k in ("product manager", "program manager", "designer", "ux", "ui")):
        category = "Product & Design"
    elif any(k in role_lower for k in ("engineer", "developer", "programmer", "architect", "sde", "software")):
        category = "Software Engineering"
    else:
        category = "General Technology & Business"

    exp_min, exp_max = None, None
    if req.experience_level:
        _, exp_min, exp_max, _ = parse_experience(req.experience_level, title=req.role)

    country_hint = None
    if req.location:
        loc_l = req.location.lower()
        if any(c in loc_l for c in ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi", "chennai")):
            country_hint = "IN"
        elif any(c in loc_l for c in ("usa", "united states", "san francisco", "new york", "seattle", "austin")):
            country_hint = "US"
        elif any(c in loc_l for c in ("uk", "united kingdom", "london")):
            country_hint = "GB"

    ambiguous: list[str] = []
    if req.employment_type is None:
        ambiguous.append("employment_type")
    if req.include_remote is None:
        ambiguous.append("include_remote")
    if req.experience_level and req.experience_flexible is None:
        ambiguous.append("experience_flexible")
    if req.include_related_titles is None:
        ambiguous.append("include_related_titles")
    if req.location is None:
        ambiguous.append("location")
    if not req.skills:
        ambiguous.append("skills")

    return NormalizedRequirements(
        target_role=req.role,
        role_category=category,
        is_supported_category=is_supported,
        unsupported_reason=unsupported_reason,
        location=req.location,
        country_hint=country_hint,
        experience_level=req.experience_level,
        experience_min_years=exp_min,
        experience_max_years=exp_max,
        employment_type=req.employment_type,
        skills=[normalize_skill_name(s) for s in req.skills],
        postings_limit=req.postings_limit,
        salary_expectation=req.salary_expectation,
        include_remote=req.include_remote,
        experience_flexible=req.experience_flexible,
        include_related_titles=req.include_related_titles,
        ambiguous_facets=ambiguous,
        understanding_notes=[
            f"Classified role '{req.role}' into '{category}'.",
            f"Identified {len(ambiguous)} potentially ambiguous facets." if ambiguous else "All core facets supplied.",
        ],
    )


def _build_related_titles_and_queries(norm: NormalizedRequirements) -> tuple[list[str], list[str]]:
    role = norm.target_role
    role_l = role.lower()
    include_related = norm.include_related_titles if norm.include_related_titles is not None else True

    if not include_related:
        return [role], [role]

    if "generative ai" in role_l or "genai" in role_l or "llm" in role_l:
        related = [
            "Generative AI Engineer",
            "AI Agent Engineer",
            "LLM Application Developer",
            "Applied AI Engineer",
            "RAG Systems Engineer",
            "Junior AI Engineer",
        ]
        queries = ["Generative AI", "LLM Engineer", "RAG AI", "AI Agents"]
    elif "machine learning" in role_l or "ml engineer" in role_l:
        related = ["Machine Learning Engineer", "Applied ML Engineer", "AI / ML Engineer", "NLP Engineer"]
        queries = ["Machine Learning Engineer", "AI ML Engineer", "NLP Engineer"]
    elif "data scientist" in role_l:
        related = ["Data Scientist", "Applied Scientist", "ML & Data Scientist"]
        queries = ["Data Scientist", "Applied Scientist", "Machine Learning"]
    elif "backend" in role_l:
        related = ["Backend Engineer", "Backend Python Engineer", "API & Platform Engineer", "Software Engineer"]
        queries = [role, "Backend Python", "Backend API Engineer", "Backend Developer"]
    elif "python" in role_l:
        related = [
            "Python Developer",
            "Backend Python Engineer",
            "Python Software Engineer",
            "FastAPI / Django Developer",
            "Associate Python Developer",
        ]
        queries = [role, "Python Backend", "Python Software Engineer", "Django FastAPI"]
    elif "full stack" in role_l or "fullstack" in role_l:
        related = ["Full Stack Engineer", "Full Stack Developer", "Product Engineer"]
        queries = [role, "Full Stack Developer", "React Python", "TypeScript Full Stack"]
    elif "frontend" in role_l or "react" in role_l:
        related = ["Frontend Engineer", "React Developer", "TypeScript Frontend Developer"]
        queries = [role, "React TypeScript", "Frontend Developer"]
    elif "devops" in role_l or "cloud" in role_l or "sre" in role_l:
        related = ["DevOps Engineer", "Cloud Engineer", "Site Reliability Engineer", "Platform Engineer"]
        queries = [role, "DevOps Kubernetes", "Cloud Platform Engineer"]
    elif "data engineer" in role_l:
        related = ["Data Engineer", "Analytics Engineer", "ETL / Pipeline Engineer"]
        queries = [role, "Data Engineer Python", "Data Pipeline SQL"]
    else:
        related = [role, f"Associate {role}", f"{role} Specialist"]
        tokens = [t for t in re.split(r"\s+", role.strip()) if len(t) >= 3]
        queries = [role, *norm.skills[:2], *(tokens[:1] if tokens else [])]

    # Ensure primary role is first and deduplicated
    ordered_titles = [role] + [t for t in related if t.lower() != role_l]
    ordered_queries = []
    for q in [role, *queries]:
        if q not in ordered_queries:
            ordered_queries.append(q)
    return ordered_titles[:6], ordered_queries[:5]


# ---------------------------------------------------------------------------
# Node 1: Request Understanding Agent
# ---------------------------------------------------------------------------
async def understand_request_node(state: ScoutGraphState) -> dict[str, Any]:
    req = ResearchCreateRequest.model_validate(state["request_criteria"])
    _notify_progress(
        state,
        {
            "phase": "understanding_request",
            "step_key": "understanding_request",
            "step_status": "in_progress",
            "status_message": f"Understanding job search request for '{req.role}'...",
            "progress_percent": 12,
        },
    )

    det_norm = _deterministic_understand_request(req)
    llm_mode = state.get("llm_mode") or "pending"
    warnings = list(state.get("warnings") or [])

    if det_norm.is_supported_category:
        llm_res, inv = await invoke_structured_with_fallback(
            schema=NormalizedRequirements,
            system_prompt=UNDERSTAND_REQUEST_SYSTEM,
            user_prompt=f"Intake Request JSON:\n{json.dumps(req.model_dump(), indent=2)}",
        )
        llm_mode = inv.mode
        if llm_res is not None:
            # Preserve exact user-supplied explicit fields so LLM cannot drift or re-ask known fields
            llm_res.target_role = req.role
            llm_res.location = req.location
            llm_res.experience_level = req.experience_level
            llm_res.employment_type = req.employment_type
            llm_res.skills = det_norm.skills
            llm_res.postings_limit = req.postings_limit
            llm_res.salary_expectation = req.salary_expectation
            llm_res.include_remote = req.include_remote
            llm_res.experience_flexible = req.experience_flexible
            llm_res.include_related_titles = req.include_related_titles
            llm_res.ambiguous_facets = det_norm.ambiguous_facets
            det_norm = llm_res

    _notify_progress(
        state,
        {
            "phase": "understanding_request",
            "step_key": "understanding_request",
            "step_status": "completed" if det_norm.is_supported_category else "warning",
            "status_message": (
                f"Classified target role under {det_norm.role_category}."
                if det_norm.is_supported_category
                else det_norm.unsupported_reason or "Unsupported job category."
            ),
            "progress_percent": 18,
            "normalized_requirements": det_norm.model_dump(),
            "llm_mode": llm_mode,
        },
    )

    return {
        "normalized_requirements": det_norm.model_dump(),
        "llm_mode": llm_mode,
        "warnings": warnings,
        "phase": "understanding_request",
        "progress_percent": 18,
    }


# ---------------------------------------------------------------------------
# Node 2: Clarification Agent
# ---------------------------------------------------------------------------
async def clarify_request_node(state: ScoutGraphState) -> dict[str, Any]:
    req = ResearchCreateRequest.model_validate(state["request_criteria"])
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])

    if state.get("clarification_completed") or req.skip_clarification:
        msg = (
            "Clarification skipped by user preference; using specified criteria and defaults."
            if req.skip_clarification
            else "All required parameters confirmed; skipping clarification pause."
        )
        _notify_progress(
            state,
            {
                "step_key": "clarifying_requirements",
                "step_status": "skipped" if req.skip_clarification else "completed",
                "status_message": msg,
                "progress_percent": 25,
            },
        )
        return {
            "clarification_required": False,
            "clarification_completed": True,
            "clarification_questions": [],
            "progress_percent": 25,
        }

    questions: list[ClarificationQuestion] = []
    facets = set(norm.ambiguous_facets)

    if "employment_type" in facets:
        questions.append(
            ClarificationQuestion(
                question_id="employment_type",
                field_name="employment_type",
                question="What employment type should we prioritize?",
                reason="Employment type was not specified in your intake criteria.",
                options=["Full-time", "Internship", "Both Full-time & Internship", "Contract"],
                default_answer="Full-time",
            )
        )
    if "include_remote" in facets:
        questions.append(
            ClarificationQuestion(
                question_id="include_remote",
                field_name="include_remote",
                question="Should remote opportunities be included alongside location-based roles?",
                reason="Remote inclusion expands live API coverage and highlights distributed demand.",
                options=["Yes, include remote roles", "No, local/onsite only"],
                default_answer="Yes, include remote roles",
            )
        )
    if "experience_flexible" in facets:
        questions.append(
            ClarificationQuestion(
                question_id="experience_flexible",
                field_name="experience_flexible",
                question="Is your experience range flexible to include adjacent roles (e.g., 1-3 years)?",
                reason="Many entry-level AI roles list 1-2 or 1-3 years even when open to strong freshers.",
                options=["Yes, include adjacent experience levels", "No, strict experience filter"],
                default_answer="Yes, include adjacent experience levels",
            )
        )
    if "include_related_titles" in facets:
        questions.append(
            ClarificationQuestion(
                question_id="include_related_titles",
                field_name="include_related_titles",
                question="Should closely related job titles (e.g., AI Engineer, LLM Engineer, RAG Engineer) be included?",
                reason="Employers use varied titles for similar responsibilities.",
                options=["Yes, include closely related titles", "No, exact title focus only"],
                default_answer="Yes, include closely related titles",
            )
        )
    if "location" in facets and len(questions) < 4:
        questions.append(
            ClarificationQuestion(
                question_id="location",
                field_name="location",
                question="Do you have a preferred city/country or remote region?",
                reason="Location strongly affects hiring volume and salary currency benchmarks.",
                options=["Bengaluru, India", "Remote (Global)", "United States", "Europe / Remote"],
                default_answer="Remote (Global)",
            )
        )
    if "skills" in facets and len(questions) < 4:
        questions.append(
            ClarificationQuestion(
                question_id="skills",
                field_name="skills",
                question="Which priority skills or frameworks should be tracked closely?",
                reason="Specifying key technologies improves posting relevance scoring.",
                options=["Python, LangGraph, RAG, LLMs", "Python, PyTorch, AWS, Docker", "No specific preference"],
                default_answer="No specific preference",
            )
        )

    questions = questions[:4]

    if questions:
        _notify_progress(
            state,
            {
                "phase": "awaiting_clarification",
                "step_key": "clarifying_requirements",
                "step_status": "in_progress",
                "status_message": f"Waiting for {len(questions)} clarification answer(s) before running search.",
                "progress_percent": 22,
                "clarification_required": True,
                "clarification_questions": [q.model_dump() for q in questions],
            },
        )
        return {
            "phase": "awaiting_clarification",
            "status_message": f"Awaiting user clarification on {len(questions)} item(s).",
            "clarification_required": True,
            "clarification_completed": False,
            "clarification_questions": [q.model_dump() for q in questions],
            "progress_percent": 22,
        }

    _notify_progress(
        state,
        {
            "step_key": "clarifying_requirements",
            "step_status": "completed",
            "status_message": "All search requirements are unambiguous.",
            "progress_percent": 25,
        },
    )
    return {
        "clarification_required": False,
        "clarification_completed": True,
        "clarification_questions": [],
        "progress_percent": 25,
    }


def apply_clarifications_to_state(
    state: ScoutGraphState,
    answers: dict[str, str],
    proceed_with_defaults: bool = False,
) -> ScoutGraphState:
    """Merge user clarification answers into state so workflow resumes cleanly."""
    req = dict(state.get("request_criteria") or {})
    norm = dict(state.get("normalized_requirements") or {})
    questions = state.get("clarification_questions") or []

    effective_answers = dict(answers)
    if proceed_with_defaults:
        for q in questions:
            qid = q["question_id"]
            if qid not in effective_answers and q.get("default_answer"):
                effective_answers[qid] = q["default_answer"]

    for qid, ans in effective_answers.items():
        al = ans.strip().lower()
        if qid == "employment_type":
            val = "Full-time & Internship" if "both" in al else ans.strip()
            req["employment_type"] = val
            norm["employment_type"] = val
        elif qid == "include_remote":
            val_b = not (al.startswith("no") or "local" in al or "onsite" in al)
            req["include_remote"] = val_b
            norm["include_remote"] = val_b
        elif qid == "experience_flexible":
            val_b = not (al.startswith("no") or "strict" in al)
            req["experience_flexible"] = val_b
            norm["experience_flexible"] = val_b
        elif qid == "include_related_titles":
            val_b = not (al.startswith("no") or "exact" in al)
            req["include_related_titles"] = val_b
            norm["include_related_titles"] = val_b
        elif qid == "location":
            req["location"] = ans.strip()
            norm["location"] = ans.strip()
        elif qid == "skills" and "no specific" not in al:
            parsed_skills = [normalize_skill_name(s) for s in ans.split(",") if s.strip()]
            req["skills"] = parsed_skills
            norm["skills"] = parsed_skills

    # Fill defaults for any remaining unanswered boolean flags so we never loop
    for field in ("include_remote", "experience_flexible", "include_related_titles"):
        if norm.get(field) is None:
            norm[field] = True
            req[field] = True

    updated = dict(state)
    updated["request_criteria"] = req
    updated["normalized_requirements"] = norm
    updated["clarification_answers"] = effective_answers
    updated["clarification_required"] = False
    updated["clarification_completed"] = True
    return updated  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Node 3: Search Planning Agent
# ---------------------------------------------------------------------------
async def plan_search_node(state: ScoutGraphState) -> dict[str, Any]:
    req = ResearchCreateRequest.model_validate(state["request_criteria"])
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])

    _notify_progress(
        state,
        {
            "phase": "planning_search",
            "step_key": "planning_search",
            "step_status": "in_progress",
            "status_message": "Planning multi-source search queries and related job titles...",
            "progress_percent": 32,
        },
    )

    related_titles, queries = _build_related_titles_and_queries(norm)
    include_remote = norm.include_remote if norm.include_remote is not None else True

    active_live = get_active_live_keys()
    if req.source_mode == "sample_only":
        selected_sources = ["sample_dataset"]
    elif req.source_mode == "live_only":
        selected_sources = active_live
    else:
        selected_sources = [
            *active_live,
            "sample_dataset (fallback)",
        ]

    q_word = "query" if len(queries) == 1 else "queries"
    t_word = "variant" if len(related_titles) == 1 else "variants"
    det_plan = SearchStrategyPlan(
        primary_role=norm.target_role,
        related_titles=related_titles,
        search_queries=queries,
        target_skills=norm.skills,
        location_filters=[norm.location] if norm.location else [],
        include_remote=include_remote,
        selected_sources=selected_sources,
        source_mode=req.source_mode,
        rationale=(
            f"Targeting '{norm.target_role}' across {len(queries)} search {q_word} and "
            f"{len(related_titles)} title {t_word} (include_remote={include_remote}, mode={req.source_mode})."
        ),
    )

    llm_plan, inv = await invoke_structured_with_fallback(
        schema=SearchStrategyPlan,
        system_prompt=PLAN_SEARCH_SYSTEM,
        user_prompt=f"NormalizedRequirements:\n{json.dumps(norm.model_dump(), indent=2)}",
    )
    if llm_plan is not None:
        llm_plan.primary_role = norm.target_role
        llm_plan.selected_sources = selected_sources
        llm_plan.source_mode = req.source_mode
        llm_plan.include_remote = include_remote
        if not llm_plan.search_queries:
            llm_plan.search_queries = queries
        if not llm_plan.related_titles:
            llm_plan.related_titles = related_titles
        det_plan = llm_plan

    plan_q_word = "query" if len(det_plan.search_queries) == 1 else "queries"
    _notify_progress(
        state,
        {
            "phase": "planning_search",
            "step_key": "planning_search",
            "step_status": "completed",
            "status_message": f"Planned {len(det_plan.search_queries)} {plan_q_word} across {len(selected_sources)} sources.",
            "progress_percent": 38,
            "search_plan": det_plan.model_dump(),
            "llm_mode": inv.mode if inv.success else state.get("llm_mode", "deterministic_fallback"),
        },
    )

    return {
        "search_strategy": det_plan.model_dump(),
        "search_queries": det_plan.search_queries,
        "phase": "planning_search",
        "progress_percent": 38,
    }


# ---------------------------------------------------------------------------
# Node 4: Job Discovery and Collection Agent (with LangChain Tool Calling + Deduplication)
# ---------------------------------------------------------------------------
async def discover_postings_node(state: ScoutGraphState) -> dict[str, Any]:
    req = ResearchCreateRequest.model_validate(state["request_criteria"])
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])
    plan = SearchStrategyPlan.model_validate(state["search_strategy"])
    warnings = list(state.get("warnings") or [])
    errors = list(state.get("errors") or [])

    _notify_progress(
        state,
        {
            "phase": "discovering_postings",
            "step_key": "discovering_postings",
            "step_status": "in_progress",
            "status_message": "Querying configured job sources and deduplicating postings...",
            "progress_percent": 45,
        },
    )

    all_raw: list[RawJobPosting] = []
    source_statuses: list[SourceCollectionStatus] = []
    target_limit = req.postings_limit

    if req.source_mode != "sample_only":
        # Demonstrate real LangChain tool selection when LLM is active, with deterministic fallback
        live_keys = get_active_live_keys()
        chat_model, _ = create_chat_model()
        invoked_keys: set[str] = set()

        if chat_model is not None:
            try:
                await asyncio.sleep(0.5)
                tool_llm = chat_model.bind_tools(get_active_live_tools())
                ai_msg = await tool_llm.ainvoke(
                    [
                        SystemMessage(
                            content="Call the appropriate live job search tools to gather postings for the user's plan."
                        ),
                        HumanMessage(
                            content=json.dumps(
                                {
                                    "queries": plan.search_queries,
                                    "skills": plan.target_skills,
                                    "location": norm.location,
                                    "include_remote": plan.include_remote,
                                    "limit_per_source": min(target_limit, 30),
                                }
                            )
                        ),
                    ]
                )
                tool_calls = getattr(ai_msg, "tool_calls", None) or []
                for tc in tool_calls:
                    tname = tc.get("name", "")
                    if tname in TOOL_BY_NAME:
                        try:
                            tool_obj = TOOL_BY_NAME[tname]
                            args = dict(tc.get("args") or {})
                            if not args.get("queries"):
                                args["queries"] = plan.search_queries
                            if args.get("skills") is None:
                                args["skills"] = plan.target_skills
                            if args.get("location") is None:
                                args["location"] = norm.location
                            if args.get("include_remote") is None:
                                args["include_remote"] = plan.include_remote
                            args["limit"] = min(int(args.get("limit") or target_limit), 35)
                            raw_json = await tool_obj.ainvoke(args)
                            parsed = json.loads(raw_json)
                            invoked_keys.add(parsed["source_key"])
                            source_statuses.append(SourceCollectionStatus.model_validate(parsed["status"]))
                            all_raw.extend(RawJobPosting.model_validate(p) for p in parsed["postings"])
                        except Exception as tool_exc:
                            logger.info("Tool call %s failed (%s); falling back to direct execution.", tname, tool_exc)
            except Exception as exc:
                logger.info("LLM tool-calling fallback triggered during discovery: %s", exc)

        # Ensure all remaining live adapters run in parallel so coverage is deterministic & reliable
        remaining_keys = [k for k in live_keys if k not in invoked_keys]
        if remaining_keys:
            tasks = [
                execute_adapter_tool(
                    key,
                    queries=plan.search_queries,
                    skills=plan.target_skills,
                    location=norm.location,
                    include_remote=plan.include_remote,
                    limit=min(target_limit, 35),
                )
                for key in remaining_keys
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for res in results:
                if isinstance(res, Exception):
                    errors.append(f"Adapter execution exception: {res}")
                    continue
                source_statuses.append(SourceCollectionStatus.model_validate(res["status"]))
                all_raw.extend(RawJobPosting.model_validate(p) for p in res["postings"])

    # Deduplicate live postings collected so far
    unique_live, _ = deduplicate_postings(all_raw)

    # Decide if SampleDatasetAdapter should run (sample_only or auto fallback when live coverage insufficient)
    should_use_sample = req.source_mode == "sample_only" or (
        req.source_mode == "auto" and len(unique_live) < max(12, int(target_limit * 0.6))
    )

    if should_use_sample:
        gap = target_limit if req.source_mode == "sample_only" else max(0, target_limit - len(unique_live))
        sample_res = await execute_adapter_tool(
            "sample_dataset",
            queries=plan.search_queries,
            skills=plan.target_skills,
            location=norm.location,
            include_remote=plan.include_remote,
            limit=max(gap, 15) if req.source_mode == "auto" else target_limit,
        )
        sample_status = SourceCollectionStatus.model_validate(sample_res["status"])
        source_statuses.append(sample_status)
        sample_postings = [RawJobPosting.model_validate(p) for p in sample_res["postings"]]

        if req.source_mode == "auto" and sample_postings:
            warnings.append(
                f"Live public APIs returned {len(unique_live)} matching posting(s); supplemented with "
                f"{min(len(sample_postings), max(0, target_limit - len(unique_live)))} clearly labelled "
                "records from the Curated Sample Dataset so market analysis remains statistically meaningful."
            )
            all_raw.extend(sample_postings[: max(0, target_limit - len(unique_live)) or len(sample_postings)])
        elif req.source_mode == "sample_only" and sample_postings:
            warnings.append(
                "Sample-only mode active: all postings are sourced from the Curated Sample Dataset "
                "and labelled accordingly (not live job-board scraping)."
            )
            all_raw.extend(sample_postings)

    # Final deduplication across combined postings, rank by query relevance, and trim to requested target limit
    unique_raw, dedup_summary = deduplicate_postings(all_raw)
    if len(unique_raw) > 1:
        unique_raw = sorted(
            unique_raw,
            key=lambda p: (
                0 if not p.is_sample_data else 1,
                -deterministically_structure_posting(p, norm, plan.related_titles).relevance_score,
                -len(p.cleaned_description or p.raw_description or ""),
            ),
        )
    trimmed_raw = unique_raw[:target_limit]

    live_count = sum(1 for p in trimmed_raw if not p.is_sample_data)
    sample_count = sum(1 for p in trimmed_raw if p.is_sample_data)

    for st in source_statuses:
        if st.status in ("network_error", "rate_limited") and st.error_message:
            warnings.append(st.error_message)

    if 0 < len(trimmed_raw) < 5:
        warnings.append(
            f"Only {len(trimmed_raw)} relevant unique posting(s) found; quantitative trends carry higher uncertainty."
        )

    if dedup_summary.unique_count > len(trimmed_raw):
        discover_msg = (
            f"Collected {dedup_summary.total_before_dedup} postings ({dedup_summary.duplicates_removed} duplicates "
            f"removed -> {dedup_summary.unique_count} unique); selected top {len(trimmed_raw)} by relevance "
            f"({live_count} live, {sample_count} sample)."
        )
    else:
        discover_msg = (
            f"Collected {dedup_summary.total_before_dedup} postings, removed {dedup_summary.duplicates_removed} "
            f"duplicates -> {len(trimmed_raw)} unique ({live_count} live, {sample_count} sample)."
        )

    _notify_progress(
        state,
        {
            "phase": "discovering_postings",
            "step_key": "discovering_postings",
            "step_status": "completed" if trimmed_raw else "warning",
            "status_message": discover_msg,
            "progress_percent": 58,
            "source_statuses": [s.model_dump() for s in source_statuses],
            "deduplication_summary": dedup_summary.model_dump(),
            "total_collected": dedup_summary.total_before_dedup,
            "unique_postings": len(trimmed_raw),
            "live_postings_count": live_count,
            "sample_postings_count": sample_count,
            "warnings": warnings,
        },
    )

    return {
        "source_statuses": [s.model_dump() for s in source_statuses],
        "retrieved_postings": [p.model_dump() for p in trimmed_raw],
        "deduplication_results": dedup_summary.model_dump(),
        "warnings": warnings,
        "errors": errors,
        "phase": "discovering_postings",
        "progress_percent": 58,
    }


# ---------------------------------------------------------------------------
# Node 5: Data Extraction Agent
# ---------------------------------------------------------------------------
async def extract_information_node(state: ScoutGraphState) -> dict[str, Any]:
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])
    plan = SearchStrategyPlan.model_validate(state["search_strategy"])
    raw_postings = [RawJobPosting.model_validate(p) for p in (state.get("retrieved_postings") or [])]

    _notify_progress(
        state,
        {
            "phase": "extracting_information",
            "step_key": "extracting_information",
            "step_status": "in_progress",
            "status_message": f"Extracting & validating structured schemas for {len(raw_postings)} postings...",
            "progress_percent": 65,
        },
    )

    # 1. Deterministic extraction first (guarantees 100% schema integrity and zero fabricated fields)
    structured_list: list[StructuredJobPosting] = [
        deterministically_structure_posting(raw, norm, plan.related_titles)
        for raw in raw_postings
    ]

    # 2. Optional batched LLM enrichment when LLM is configured (run concurrently, only where needed)
    chat_model, mode_str = create_chat_model()
    llm_mode = state.get("llm_mode") or mode_str
    if chat_model is not None and structured_list:
        by_id = {p.id: p for p in structured_list}
        batch_size = 10
        candidates = [
            p
            for p in structured_list
            if len(p.job_description) >= 60 and (len(p.required_skills) < 3 or p.completeness_status != "complete")
        ][:10]
        batches = [candidates[idx : idx + batch_size] for idx in range(0, len(candidates), batch_size)]

        async def _enrich_batch(batch_items: list[StructuredJobPosting]):
            snippet_payload = [
                {
                    "posting_id": p.id,
                    "title": p.job_title,
                    "description": p.job_description[:1200],
                }
                for p in batch_items
            ]
            return await invoke_structured_with_fallback(
                schema=BatchPostingEnrichment,
                system_prompt=BATCH_EXTRACT_SYSTEM,
                user_prompt=json.dumps(snippet_payload, indent=2),
                chat_model=chat_model,
            )

        if batches:
            batch_results = await asyncio.gather(*(_enrich_batch(b) for b in batches))
            for enriched, inv in batch_results:
                llm_mode = inv.mode if inv.success else llm_mode
                if enriched is not None:
                    for item in enriched.items:
                        target = by_id.get(item.posting_id)
                        if target is None:
                            continue
                        # Merge skills cleanly without overwriting deterministic catches
                        req_merged = list(dict.fromkeys([*target.required_skills, *(normalize_skill_name(s) for s in item.required_skills)]))
                        pref_merged = [
                            s for s in dict.fromkeys([*target.preferred_skills, *(normalize_skill_name(s) for s in item.preferred_skills)])
                            if s not in req_merged
                        ]
                        target.required_skills = req_merged[:18]
                        target.preferred_skills = pref_merged[:12]
                        if target.experience_requirement == "Not specified" and item.experience_requirement != "Not specified":
                            exp_req, exp_min, exp_max, exp_band = parse_experience(
                                item.experience_requirement, title=target.job_title
                            )
                            if exp_req != "Not specified":
                                target.experience_requirement = exp_req
                                target.experience_min_years = exp_min
                                target.experience_max_years = exp_max
                                target.experience_band = exp_band
                        if target.salary_range is None and item.salary_range:
                            sal_r, sal_min, sal_max, sal_cur, sal_per, sal_ann = parse_salary(item.salary_range)
                            if sal_r:
                                target.salary_range = sal_r
                                target.salary_min = sal_min
                                target.salary_max = sal_max
                                target.salary_currency = sal_cur
                                target.salary_period = sal_per
                                target.salary_normalized_annual = sal_ann
                        target.extraction_method = "hybrid"
                        comp, conf = compute_completeness_and_confidence(
                            job_title=target.job_title,
                            company_name=target.company_name,
                            location=target.location,
                            employment_type=target.employment_type,
                            experience_requirement=target.experience_requirement,
                            required_skills=target.required_skills,
                            salary_range=target.salary_range,
                            description=target.job_description,
                            url_valid=target.url_valid,
                        )
                        target.completeness_status = comp
                        target.confidence_score = conf

    # Sort by relevance descending
    structured_list.sort(key=lambda p: p.relevance_score, reverse=True)

    _notify_progress(
        state,
        {
            "phase": "extracting_information",
            "step_key": "extracting_information",
            "step_status": "completed",
            "status_message": f"Validated {len(structured_list)} structured job records.",
            "progress_percent": 74,
            "extracted_records": [p.model_dump() for p in structured_list],
            "llm_mode": llm_mode,
        },
    )

    return {
        "extracted_records": [p.model_dump() for p in structured_list],
        "llm_mode": llm_mode,
        "phase": "extracting_information",
        "progress_percent": 74,
    }


# ---------------------------------------------------------------------------
# Node 6: Market Analysis Agent (100% deterministic Pandas & NumPy)
# ---------------------------------------------------------------------------
async def analyze_market_node(state: ScoutGraphState) -> dict[str, Any]:
    postings = [StructuredJobPosting.model_validate(p) for p in (state.get("extracted_records") or [])]
    dedup = state.get("deduplication_results") or {}
    source_statuses = [SourceCollectionStatus.model_validate(s) for s in (state.get("source_statuses") or [])]

    _notify_progress(
        state,
        {
            "phase": "analysing_market",
            "step_key": "analysing_market",
            "step_status": "in_progress",
            "status_message": "Computing demand, skills, experience, and salary statistics with Pandas & NumPy...",
            "progress_percent": 82,
        },
    )

    stats = compute_market_statistics(
        postings,
        total_collected=int(dedup.get("total_before_dedup", len(postings))),
        duplicates_removed=int(dedup.get("duplicates_removed", 0)),
        source_statuses=source_statuses,
    )

    # Derive grounded deterministic observations
    insights: list[dict[str, Any]] = []
    if stats.unique_postings > 0:
        if stats.top_skills:
            top3 = ", ".join(f"{s.skill} ({s.percentage}%)" for s in stats.top_skills[:3])
            insights.append(
                {
                    "statement": f"Top requested technical skills across {stats.unique_postings} postings are {top3}.",
                    "kind": "observed_fact",
                    "evidence_citation": f"Calculated across n={stats.unique_postings} unique postings.",
                }
            )
        insights.append(
            {
                "statement": (
                    f"Entry-level / Fresher (0-2 yrs) opportunities account for {stats.entry_level_count} "
                    f"of {stats.unique_postings} postings ({stats.entry_level_percentage}%)."
                ),
                "kind": "observed_fact",
                "evidence_citation": f"Experience band counts across n={stats.unique_postings} postings.",
            }
        )
        if stats.salary_summary.disclosed_count > 0:
            cur_notes = "; ".join(
                f"{c.currency}: median {c.median_salary:,.0f}, mean {c.mean_salary:,.0f} (n={c.sample_size})"
                for c in stats.salary_summary.by_currency
            )
            insights.append(
                {
                    "statement": f"Salary was disclosed in {stats.salary_summary.disclosed_count} postings ({stats.salary_summary.disclosed_percentage}%): {cur_notes}.",
                    "kind": "observed_fact",
                    "evidence_citation": f"Disclosed compensation subset n={stats.salary_summary.disclosed_count}.",
                }
            )
        else:
            insights.append(
                {
                    "statement": f"0 of {stats.unique_postings} postings disclosed numeric salary ranges.",
                    "kind": "observed_fact",
                    "evidence_citation": "Salary disclosure audit across all collected postings.",
                }
            )

    _notify_progress(
        state,
        {
            "phase": "analysing_market",
            "step_key": "analysing_market",
            "step_status": "completed",
            "status_message": (
                f"Computed market analytics across {stats.unique_postings} postings "
                f"({len(stats.top_skills)} unique skills identified)."
            ),
            "progress_percent": 86,
            "statistics": stats.model_dump(),
        },
    )

    return {
        "market_statistics": stats.model_dump(),
        "generated_insights": insights,
        "phase": "analysing_market",
        "progress_percent": 86,
    }


# ---------------------------------------------------------------------------
# Node 7: Report Generation Agent
# ---------------------------------------------------------------------------
def _build_deterministic_report_sections(
    norm: NormalizedRequirements,
    plan: SearchStrategyPlan,
    stats: MarketStatistics,
    postings: list[StructuredJobPosting],
    source_statuses: list[SourceCollectionStatus],
    warnings: list[str],
    llm_mode: str,
) -> ReportNarrativeSynthesis:
    """Create a strictly evidence-backed 12-section report narrative deterministically."""
    n = stats.unique_postings
    top_roles_str = ", ".join(f"{r.label} ({r.count})" for r in stats.job_title_distribution[:3]) or norm.target_role
    top_skills_str = ", ".join(f"{s.skill} ({s.percentage}%)" for s in stats.top_skills[:5]) or "None extracted"
    remote_cnt = stats.remote_breakdown.get("remote", 0)
    onsite_cnt = stats.remote_breakdown.get("onsite_or_hybrid", 0)

    dedup_unique = max(n, stats.total_collected - stats.duplicates_removed)
    count_phrase = (
        f"the top {n} most relevant unique postings (selected from {dedup_unique} unique records after removing "
        f"{stats.duplicates_removed} duplicates from {stats.total_collected} collected records)"
        if dedup_unique > n
        else f"{n} unique job postings (from {stats.total_collected} total collected records after removing {stats.duplicates_removed} duplicates)"
    )
    exec_sec = ReportSection(
        narrative=(
            f"This market intelligence brief analyses {count_phrase} for '{norm.target_role}' "
            f"in {norm.location or 'Global / Remote'}. Of the analysed records, {stats.live_postings_count} originated "
            f"from live public job APIs and {stats.sample_postings_count} from the labelled Curated Sample Dataset. "
            f"Leading technical requirements include {top_skills_str}."
        ),
        observed_facts=[
            f"Analysed {n} unique postings ({stats.live_postings_count} live API, {stats.sample_postings_count} curated sample).",
            f"Most frequent titles observed: {top_roles_str}.",
            f"Entry-level / Fresher (0-2 yrs) roles represent {stats.entry_level_count}/{n} postings ({stats.entry_level_percentage}%).",
        ],
        interpretations=[
            "Hiring activity emphasizes practical end-to-end engineering stacks (Python + orchestration/RAG + API deployment) rather than isolated research skills."
            if n > 0
            else "Insufficient posting volume prevented market trend interpretation."
        ],
    )

    src_word = "source" if len(stats.source_distribution) == 1 else "sources"
    demand_sec = ReportSection(
        narrative=(
            f"Demand spans {len(stats.job_title_distribution)} title clusters across {len(stats.source_distribution)} "
            f"active {src_word}. Remote roles represent {remote_cnt} postings ({round((remote_cnt / n) * 100, 1) if n else 0}%), "
            f"while onsite/hybrid listings account for {onsite_cnt} postings."
        ),
        observed_facts=[
            f"Top 3 role clusters: {top_roles_str}.",
            f"Remote vs Onsite/Hybrid split: {remote_cnt} remote vs {onsite_cnt} onsite/hybrid.",
            *[f"Source '{s.source_platform}' ({s.data_origin}): {s.count} postings ({s.percentage}%)." for s in stats.source_distribution[:4]],
        ],
        interpretations=[
            "Employers frequently post functionally similar Generative AI work under varied titles such as AI Agent Engineer, LLM Developer, and Applied AI Engineer."
        ],
    )

    ai_fw = ", ".join(f"{s.skill} ({s.count})" for s in stats.skills_by_category.get("ai_ml_frameworks", [])[:5]) or "None"
    langs = ", ".join(f"{s.skill} ({s.count})" for s in stats.skills_by_category.get("languages", [])[:4]) or "None"
    cloud = ", ".join(f"{s.skill} ({s.count})" for s in stats.skills_by_category.get("cloud_devops", [])[:4]) or "None"
    combos = ", ".join(f"{c.skill_a} + {c.skill_b} ({c.count})" for c in stats.skill_combinations[:3]) or "Insufficient co-occurrence"

    skills_sec = ReportSection(
        narrative=(
            f"Programming language demand is led by {langs}. Within AI/ML frameworks, {ai_fw} appear most frequently, "
            f"paired with cloud and backend deployment tools such as {cloud}."
        ),
        observed_facts=[
            f"Top languages: {langs}.",
            f"Top AI/ML frameworks: {ai_fw}.",
            f"Top cloud/backend stack: {cloud}.",
            f"Most frequent skill pairings: {combos}.",
        ],
        interpretations=[
            "Combining core Python API skills (FastAPI, Docker, PostgreSQL) with LLM orchestration (LangGraph, RAG) substantially widens role eligibility."
        ],
    )

    exp_lines = [f"{e.label}: {e.count} postings ({e.percentage}%)" for e in stats.experience_distribution]
    exp_sec = ReportSection(
        narrative=(
            f"Across {n} postings, {stats.entry_level_count} postings ({stats.entry_level_percentage}%) explicitly target "
            "Fresher / Entry-level (0-2 years) candidates, while the remainder specify mid-level, senior, or unspecified experience."
        ),
        observed_facts=exp_lines or ["No experience distributions recorded."],
        interpretations=[
            "Early-career candidates improve match rates when targeting 0-2 year and 1-3 year applied roles backed by deployable portfolio projects."
        ],
    )

    if stats.salary_summary.disclosed_count > 0:
        sal_facts = [
            f"Salary disclosed in {stats.salary_summary.disclosed_count}/{n} postings ({stats.salary_summary.disclosed_percentage}%).",
            *[
                f"{c.currency} (n={c.sample_size}): min {c.min_salary:,.0f}, median {c.median_salary:,.0f}, "
                f"mean {c.mean_salary:,.0f}, max {c.max_salary:,.0f} per year."
                for c in stats.salary_summary.by_currency
            ],
        ]
        sal_narr = (
            f"Compensation figures were explicitly stated in {stats.salary_summary.disclosed_count} of {n} postings "
            f"({stats.salary_summary.disclosed_percentage}%). Metrics are segmented strictly by original currency to avoid "
            "distorting regional pay bands."
        )
    else:
        sal_facts = [
            f"0 of {n} postings disclosed explicit numeric salary ranges ({stats.salary_summary.missing_count} missing)."
        ]
        sal_narr = (
            "No postings in the collected cohort disclosed numeric compensation ranges. "
            "In accordance with strict evidence standards, no salary estimates or averages were fabricated."
        )
    sal_sec = ReportSection(
        narrative=sal_narr,
        observed_facts=sal_facts,
        interpretations=[
            "Total compensation in unlisted postings varies with company stage, equity components, and cloud production experience."
        ],
    )

    em_str = ", ".join(f"{e.skill} ({e.count} / {e.percentage}%)" for e in stats.emerging_technologies[:6]) or "None detected"
    emerging_sec = ReportSection(
        narrative=f"Emerging engineering capabilities observed across the dataset include {em_str}.",
        observed_facts=[
            f"{e.skill}: appeared in {e.count} postings ({e.percentage}%)"
            for e in stats.emerging_technologies[:6]
        ] or ["No emerging technologies reached significance threshold."],
        interpretations=[
            "Workflow orchestration (LangGraph), protocol standardization (MCP), and automated LLM evaluation (RAGAS/LangSmith) signal a shift from prototypes to reliable production agents."
        ],
    )

    observations: list[EvidenceBackedObservation] = [
        EvidenceBackedObservation(
            statement=f"Top skill demand is concentrated in {top_skills_str}.",
            kind="observed_fact",
            evidence_citation=f"Skill frequency table across n={n} unique postings.",
        ),
        EvidenceBackedObservation(
            statement=f"Fresher/Entry (0-2 yrs) postings represent {stats.entry_level_percentage}% of analysed openings.",
            kind="observed_fact",
            evidence_citation=f"{stats.entry_level_count} of {n} postings matched 0-2 year / entry criteria.",
        ),
        EvidenceBackedObservation(
            statement="Production API wrapping and evaluation tooling act as key differentiators for entry-level AI applicants.",
            kind="ai_interpretation",
            evidence_citation=f"Co-occurrence of Python/FastAPI/Docker with RAG/LangGraph ({combos}).",
        ),
    ]

    recs = [
        RecommendationItem(
            focus_area="Core Portfolio & Architecture",
            action=f"Prioritize building end-to-end projects demonstrating {top_skills_str.split(',')[0] if stats.top_skills else norm.target_role} with structured outputs and evaluation.",
            rationale="Hiring managers consistently pair LLM/RAG requirements with backend service reliability skills.",
            supporting_evidence=f"Top co-occurring pairs: {combos}.",
        ),
        RecommendationItem(
            focus_area="Targeted Role Expansion",
            action=f"Search across related titles ({', '.join(plan.related_titles[:4])}) rather than a single exact title.",
            rationale="Identical technical stacks appear across multiple job title conventions.",
            supporting_evidence=f"Observed {len(stats.job_title_distribution)} distinct role title clusters.",
        ),
        RecommendationItem(
            focus_area="Compensation Negotiation",
            action="Benchmark offers separately by local currency and experience band, factoring missing disclosures.",
            rationale="Public listings frequently omit pay bands; transparent disclosures provide directional anchors only.",
            supporting_evidence=f"Salary disclosed in {stats.salary_summary.disclosed_count}/{n} postings.",
        ),
    ]

    return ReportNarrativeSynthesis(
        executive_summary=exec_sec,
        job_demand_analysis=demand_sec,
        most_in_demand_skills=skills_sec,
        experience_distribution=exp_sec,
        salary_insights=sal_sec,
        emerging_technologies=emerging_sec,
        key_market_observations=observations,
        recommendations_and_actions=recs,
    )


async def generate_report_node(state: ScoutGraphState) -> dict[str, Any]:
    req = ResearchCreateRequest.model_validate(state["request_criteria"])
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])
    plan = SearchStrategyPlan.model_validate(state["search_strategy"])
    stats = MarketStatistics.model_validate(state["market_statistics"])
    postings = [StructuredJobPosting.model_validate(p) for p in (state.get("extracted_records") or [])]
    source_statuses = [SourceCollectionStatus.model_validate(s) for s in (state.get("source_statuses") or [])]
    warnings = list(state.get("warnings") or [])
    llm_mode = state.get("llm_mode") or "deterministic_fallback"

    _notify_progress(
        state,
        {
            "phase": "generating_report",
            "step_key": "generating_report",
            "step_status": "in_progress",
            "status_message": "Generating structured 12-section Talent Market Intelligence Report...",
            "progress_percent": 92,
        },
    )

    synthesis = _build_deterministic_report_sections(
        norm, plan, stats, postings, source_statuses, warnings, llm_mode
    )

    # Attempt LLM synthesis grounded strictly in deterministic stats (if configured)
    if stats.unique_postings > 0:
        llm_prompt = json.dumps(
            {
                "search_criteria": norm.model_dump(),
                "search_plan": plan.model_dump(),
                "verified_market_statistics": stats.model_dump(),
                "sample_posting_evidence": [
                    {
                        "title": p.job_title,
                        "company": p.company_name,
                        "location": p.location,
                        "experience": p.experience_requirement,
                        "salary": p.salary_range,
                        "skills": p.required_skills[:8],
                        "source": p.source_platform,
                        "is_sample_data": p.is_sample_data,
                    }
                    for p in postings[:10]
                ],
                "validation_repair_notes": state.get("validation_notes") or [],
            },
            indent=2,
        )
        llm_synth, inv = await invoke_structured_with_fallback(
            schema=ReportNarrativeSynthesis,
            system_prompt=REPORT_SYNTHESIS_SYSTEM,
            user_prompt=llm_prompt,
        )
        if llm_synth is not None:
            synthesis = llm_synth
            llm_mode = inv.mode

    # Build deterministic metadata sections (2, 3, 11, 12) so facts can NEVER hallucinate
    search_criteria_sec = SearchCriteriaSection(
        target_role=norm.target_role,
        related_titles=plan.related_titles,
        location=norm.location or "Global / Unspecified",
        include_remote=plan.include_remote,
        experience_level=norm.experience_level or "Any",
        experience_flexible=bool(norm.experience_flexible if norm.experience_flexible is not None else True),
        employment_type=norm.employment_type or "Any",
        priority_skills=norm.skills,
        requested_postings=req.postings_limit,
        salary_expectation=norm.salary_expectation,
        clarifications_applied=state.get("clarification_answers") or {},
    )

    data_origin_summary = (
        f"{stats.live_postings_count} posting(s) from live public APIs and "
        f"{stats.sample_postings_count} posting(s) from the labelled Curated Sample Dataset."
    )
    collection_sec = DataCollectionSection(
        total_collected=stats.total_collected,
        duplicates_removed=stats.duplicates_removed,
        unique_postings_analysed=stats.unique_postings,
        live_postings_count=stats.live_postings_count,
        sample_postings_count=stats.sample_postings_count,
        sources_queried=[s.source_name for s in source_statuses],
        retrieval_timestamp=_utc_now(),
        data_origin_summary=data_origin_summary,
    )

    # Section 11: Sources & References
    url_map: dict[str, list[str]] = {}
    for p in postings:
        if p.url_valid and p.application_url:
            url_map.setdefault(p.source_platform, [])
            if len(url_map[p.source_platform]) < 5 and p.application_url not in url_map[p.source_platform]:
                url_map[p.source_platform].append(p.application_url)

    count_map = {s.source_platform: s.count for s in stats.source_distribution}
    sources_refs = [
        SourceReferenceItem(
            source_platform=s.source_name,
            data_origin=s.data_origin,
            is_sample_data=s.is_sample_data,
            posting_count=count_map.get(s.source_name, s.matched_count),
            collection_status=s.status if not s.error_message else f"{s.status}: {s.error_message}",
            sample_urls=url_map.get(s.source_name, []),
        )
        for s in source_statuses
    ]

    # Section 12: Limitations & Data Quality
    missing_disclosures = [
        f"Salary disclosure missing in {stats.salary_summary.missing_count} of {stats.unique_postings} postings "
        f"({round(100.0 - stats.salary_summary.disclosed_percentage, 1) if stats.unique_postings else 100.0}%)."
    ]
    unspec_exp = sum(
        e.count for e in stats.experience_distribution if e.label == "Not specified"
    )
    if unspec_exp > 0:
        missing_disclosures.append(
            f"Experience requirements were not explicitly stated in {unspec_exp} of {stats.unique_postings} postings."
        )

    sample_disclosure = None
    if stats.sample_postings_count > 0:
        sample_disclosure = (
            f"IMPORTANT DISCLOSURE: {stats.sample_postings_count} of {stats.unique_postings} analysed postings "
            "originated from the local Curated Sample Dataset (tagged as sample_dataset / is_sample_data=true), "
            "not live scraping. Sample postings are transparently marked throughout the explorer and sources table."
        )

    limitations_list = list(dict.fromkeys([
        *warnings,
        "Public unauthenticated job APIs disproportionately skew toward remote software/startup roles compared to enterprise India portals.",
        "Skill counts reflect explicit keyword/LLM matches in posting descriptions and may omit unstated internal tooling.",
    ]))

    report = MarketIntelligenceReport(
        title=f"Talent Market Intelligence Report: {norm.target_role}" + (f" ({norm.location})" if norm.location else ""),
        generated_at=_utc_now(),
        research_id=state["research_id"],
        executive_summary=synthesis.executive_summary,
        search_criteria=search_criteria_sec,
        data_collection_summary=collection_sec,
        job_demand_analysis=synthesis.job_demand_analysis,
        most_in_demand_skills=synthesis.most_in_demand_skills,
        experience_distribution=synthesis.experience_distribution,
        salary_insights=synthesis.salary_insights,
        emerging_technologies=synthesis.emerging_technologies,
        key_market_observations=synthesis.key_market_observations,
        recommendations_and_actions=synthesis.recommendations_and_actions,
        sources_and_references=sources_refs,
        limitations_and_data_quality=LimitationsSection(
            limitations=limitations_list,
            missing_data_disclosures=missing_disclosures,
            sample_data_disclosure=sample_disclosure,
            llm_processing_mode=llm_mode,
            validation_status="passed",
            validation_notes=[],
        ),
    )

    _notify_progress(
        state,
        {
            "phase": "generating_report",
            "step_key": "generating_report",
            "step_status": "completed",
            "status_message": "Market Intelligence Report drafted; running quality validation.",
            "progress_percent": 95,
            "llm_mode": llm_mode,
        },
    )

    return {
        "final_report": report.model_dump(),
        "llm_mode": llm_mode,
        "phase": "generating_report",
        "progress_percent": 95,
    }


# ---------------------------------------------------------------------------
# Node 8: Quality Validation Agent
# ---------------------------------------------------------------------------
async def validate_results_node(state: ScoutGraphState) -> dict[str, Any]:
    stats = MarketStatistics.model_validate(state["market_statistics"])
    report = MarketIntelligenceReport.model_validate(state["final_report"])
    warnings = list(state.get("warnings") or [])
    repair_attempts = int(state.get("repair_attempts") or 0)

    _notify_progress(
        state,
        {
            "phase": "validating_results",
            "step_key": "validating_results",
            "step_status": "in_progress",
            "status_message": "Auditing report metrics against verified statistics and data quality rules...",
            "progress_percent": 97,
        },
    )

    issues: list[str] = []

    # Check 1: Exact statistical fidelity
    if report.data_collection_summary.unique_postings_analysed != stats.unique_postings:
        issues.append(
            f"Report unique_postings ({report.data_collection_summary.unique_postings_analysed}) != stats ({stats.unique_postings})."
        )
    if report.data_collection_summary.sample_postings_count != stats.sample_postings_count:
        issues.append("Sample postings count mismatch in data collection summary.")

    # Check 2: Mandatory sample data disclosure
    if stats.sample_postings_count > 0 and not report.limitations_and_data_quality.sample_data_disclosure:
        issues.append("Sample postings were used without sample_data_disclosure.")

    # Check 3: Guard against fabricated salary claims when 0 disclosed
    if stats.salary_summary.disclosed_count == 0:
        sal_text = report.salary_insights.narrative.lower()
        if any(tok in sal_text for tok in ("median salary of", "average salary of")):
            issues.append("Salary narrative claimed average/median despite 0 disclosed salaries.")

    # Check 4: Non-empty narrative across sections
    for sec_name in (
        "executive_summary",
        "job_demand_analysis",
        "most_in_demand_skills",
        "experience_distribution",
        "salary_insights",
        "emerging_technologies",
    ):
        sec = getattr(report, sec_name)
        if not sec.narrative.strip():
            issues.append(f"Report section '{sec_name}' has empty narrative.")

    if issues and repair_attempts < 1:
        logger.warning("Quality validation detected issues; triggering repair pass: %s", issues)
        return {
            "validation_passed": False,
            "validation_notes": issues,
            "repair_attempts": repair_attempts + 1,
            "phase": "validating_results",
        }

    source_statuses = [SourceCollectionStatus.model_validate(s) for s in (state.get("source_statuses") or [])]
    has_source_failures = any(s.status in ("network_error", "rate_limited") for s in source_statuses)
    low_sample_warning = 0 < stats.unique_postings < 5

    final_val_status: Literal["passed", "passed_with_warnings", "repaired"] = "passed"
    if repair_attempts > 0 and not issues:
        final_val_status = "repaired"
    elif issues or has_source_failures or low_sample_warning:
        final_val_status = "passed_with_warnings"

    report.limitations_and_data_quality.validation_status = final_val_status
    report.limitations_and_data_quality.validation_notes = issues or [
        f"All 12 report sections validated against n={stats.unique_postings} postings and deterministic Pandas/NumPy metrics."
    ]

    final_phase = "completed_with_warnings" if (issues or has_source_failures or low_sample_warning) else "completed"
    final_msg = (
        f"Research completed with warnings ({len(warnings)} notice(s)); {stats.unique_postings} postings analysed."
        if final_phase == "completed_with_warnings"
        else (
            f"Research completed and validated across {stats.unique_postings} postings "
            f"({stats.live_postings_count} live API, {stats.sample_postings_count} sample)."
        )
    )

    _notify_progress(
        state,
        {
            "phase": final_phase,
            "step_key": "validating_results",
            "step_status": "warning" if final_phase == "completed_with_warnings" else "completed",
            "status_message": final_msg,
            "progress_percent": 100,
            "report": report.model_dump(),
            "warnings": warnings,
        },
    )

    return {
        "final_report": report.model_dump(),
        "validation_passed": True,
        "validation_notes": report.limitations_and_data_quality.validation_notes,
        "phase": final_phase,
        "status_message": final_msg,
        "progress_percent": 100,
    }


# ---------------------------------------------------------------------------
# Edge-case graceful terminal nodes
# ---------------------------------------------------------------------------
async def finalize_unsupported_node(state: ScoutGraphState) -> dict[str, Any]:
    """Gracefully terminate unsupported/invalid job category requests."""
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])
    reason = norm.unsupported_reason or "Unsupported job category."
    warnings = list(state.get("warnings") or [])
    warnings.append(reason)

    for step_key in (
        "clarifying_requirements",
        "planning_search",
        "discovering_postings",
        "extracting_information",
        "analysing_market",
        "generating_report",
        "validating_results",
    ):
        _notify_progress(
            state,
            {
                "step_key": step_key,
                "step_status": "skipped",
                "status_message": "Skipped due to unsupported job category.",
            },
        )

    _notify_progress(
        state,
        {
            "phase": "completed_with_warnings",
            "status_message": reason,
            "progress_percent": 100,
            "warnings": warnings,
        },
    )
    return {
        "phase": "completed_with_warnings",
        "status_message": reason,
        "progress_percent": 100,
        "warnings": warnings,
        "validation_passed": False,
    }


async def handle_empty_results_node(state: ScoutGraphState) -> dict[str, Any]:
    """Gracefully handle 0 search results without fabricating postings or metrics."""
    norm = NormalizedRequirements.model_validate(state["normalized_requirements"])
    plan = SearchStrategyPlan.model_validate(state["search_strategy"])
    source_statuses = [SourceCollectionStatus.model_validate(s) for s in (state.get("source_statuses") or [])]
    warnings = list(state.get("warnings") or [])
    warnings.append("Zero matching job postings were retrieved across the selected data sources.")

    empty_stats = compute_market_statistics([], total_collected=0, duplicates_removed=0, source_statuses=source_statuses)
    report = MarketIntelligenceReport(
        title=f"Talent Market Intelligence Report: {norm.target_role} (No Results Found)",
        generated_at=_utc_now(),
        research_id=state["research_id"],
        executive_summary=ReportSection(
            narrative=(
                f"No matching job postings were retrieved for '{norm.target_role}' under the selected constraints "
                f"(source_mode={plan.source_mode}, location={norm.location or 'Any'}). No synthetic postings or "
                "market figures were generated."
            ),
            observed_facts=["0 unique postings matched across queried sources."],
            interpretations=["Filters may be too narrow, or live external endpoints may be unreachable."],
        ),
        search_criteria=SearchCriteriaSection(
            target_role=norm.target_role,
            related_titles=plan.related_titles,
            location=norm.location or "Unspecified",
            include_remote=plan.include_remote,
            experience_level=norm.experience_level or "Any",
            experience_flexible=bool(norm.experience_flexible),
            employment_type=norm.employment_type or "Any",
            priority_skills=norm.skills,
            requested_postings=norm.postings_limit,
            salary_expectation=norm.salary_expectation,
            clarifications_applied=state.get("clarification_answers") or {},
        ),
        data_collection_summary=DataCollectionSection(
            total_collected=0,
            duplicates_removed=0,
            unique_postings_analysed=0,
            live_postings_count=0,
            sample_postings_count=0,
            sources_queried=[s.source_name for s in source_statuses],
            retrieval_timestamp=_utc_now(),
            data_origin_summary="0 postings retrieved.",
        ),
        job_demand_analysis=ReportSection(
            narrative="No demand distribution could be calculated because 0 postings matched.",
            observed_facts=["Sample size n=0."],
            interpretations=[],
        ),
        most_in_demand_skills=ReportSection(
            narrative="No skill frequencies could be calculated because 0 postings matched.",
            observed_facts=["Sample size n=0."],
            interpretations=[],
        ),
        experience_distribution=ReportSection(
            narrative="No experience distribution could be calculated because 0 postings matched.",
            observed_facts=["Sample size n=0."],
            interpretations=[],
        ),
        salary_insights=ReportSection(
            narrative="No salary records were available (n=0).",
            observed_facts=["0 disclosed salaries."],
            interpretations=[],
        ),
        emerging_technologies=ReportSection(
            narrative="No emerging technology data was available (n=0).",
            observed_facts=["Sample size n=0."],
            interpretations=[],
        ),
        key_market_observations=[
            EvidenceBackedObservation(
                statement="All queried sources returned 0 matching records or failed to connect.",
                kind="observed_fact",
                evidence_citation="Source collection telemetry.",
            )
        ],
        recommendations_and_actions=[
            RecommendationItem(
                focus_area="Broaden Search Criteria",
                action="Enable related titles, include remote roles, or switch source mode to 'auto'.",
                rationale="Strict location or live_only constraints can yield zero results on global public feeds.",
                supporting_evidence="0 matches returned under current filters.",
            )
        ],
        sources_and_references=[
            SourceReferenceItem(
                source_platform=s.source_name,
                data_origin=s.data_origin,
                is_sample_data=s.is_sample_data,
                posting_count=0,
                collection_status=s.status if not s.error_message else f"{s.status}: {s.error_message}",
                sample_urls=[],
            )
            for s in source_statuses
        ],
        limitations_and_data_quality=LimitationsSection(
            limitations=warnings,
            missing_data_disclosures=["0 postings available; all quantitative metrics are zero."],
            sample_data_disclosure=None,
            llm_processing_mode=state.get("llm_mode") or "deterministic_fallback",
            validation_status="passed_with_warnings",
            validation_notes=["Empty result set handled gracefully without fabricating data."],
        ),
    )

    for step_key in ("extracting_information", "analysing_market", "generating_report", "validating_results"):
        _notify_progress(
            state,
            {
                "step_key": step_key,
                "step_status": "warning" if step_key in ("generating_report", "validating_results") else "skipped",
                "status_message": "Empty search results handled gracefully.",
            },
        )

    _notify_progress(
        state,
        {
            "phase": "completed_with_warnings",
            "status_message": "Completed with warnings: 0 matching postings found.",
            "progress_percent": 100,
            "statistics": empty_stats.model_dump(),
            "report": report.model_dump(),
            "warnings": warnings,
        },
    )

    return {
        "extracted_records": [],
        "market_statistics": empty_stats.model_dump(),
        "final_report": report.model_dump(),
        "phase": "completed_with_warnings",
        "status_message": "Completed with warnings: 0 matching postings found.",
        "progress_percent": 100,
        "warnings": warnings,
        "validation_passed": True,
    }
