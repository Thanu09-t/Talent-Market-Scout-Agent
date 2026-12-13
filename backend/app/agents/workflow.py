"""LangGraph StateGraph compilation, conditional routing, and runner."""

from typing import Any, Optional

from langgraph.graph import END, START, StateGraph

from app.agents.nodes import (
    analyze_market_node,
    clarify_request_node,
    discover_postings_node,
    extract_information_node,
    finalize_unsupported_node,
    generate_report_node,
    handle_empty_results_node,
    plan_search_node,
    understand_request_node,
    validate_results_node,
)
from app.agents.state import ScoutGraphState
from app.schemas.research import ResearchCreateRequest


def _route_entry(state: ScoutGraphState) -> str:
    """Route straight to plan_search when resuming after clarification."""
    if state.get("clarification_completed") and state.get("normalized_requirements"):
        return "plan_search"
    return "understand_request"


def _route_after_understand(state: ScoutGraphState) -> str:
    norm = state.get("normalized_requirements") or {}
    if not norm.get("is_supported_category", True):
        return "finalize_unsupported"
    return "clarify_request"


def _route_after_clarify(state: ScoutGraphState) -> str:
    if state.get("clarification_required"):
        return "await_user_clarification"
    return "plan_search"


def _route_after_discover(state: ScoutGraphState) -> str:
    postings = state.get("retrieved_postings") or []
    if len(postings) == 0:
        return "handle_empty_results"
    return "extract_information"


def _route_after_validate(state: ScoutGraphState) -> str:
    if not state.get("validation_passed", True) and int(state.get("repair_attempts") or 0) <= 1:
        return "generate_report"
    return "done"


def build_scout_graph():
    """Construct and compile the 8-agent LangGraph StateGraph."""
    builder = StateGraph(ScoutGraphState)

    builder.add_node("understand_request", understand_request_node)
    builder.add_node("clarify_request", clarify_request_node)
    builder.add_node("plan_search", plan_search_node)
    builder.add_node("discover_postings", discover_postings_node)
    builder.add_node("extract_information", extract_information_node)
    builder.add_node("analyze_market", analyze_market_node)
    builder.add_node("generate_report", generate_report_node)
    builder.add_node("validate_results", validate_results_node)
    builder.add_node("finalize_unsupported", finalize_unsupported_node)
    builder.add_node("handle_empty_results", handle_empty_results_node)

    builder.add_conditional_edges(
        START,
        _route_entry,
        {
            "understand_request": "understand_request",
            "plan_search": "plan_search",
        },
    )
    builder.add_conditional_edges(
        "understand_request",
        _route_after_understand,
        {
            "clarify_request": "clarify_request",
            "finalize_unsupported": "finalize_unsupported",
        },
    )
    builder.add_conditional_edges(
        "clarify_request",
        _route_after_clarify,
        {
            "await_user_clarification": END,
            "plan_search": "plan_search",
        },
    )
    builder.add_edge("plan_search", "discover_postings")
    builder.add_conditional_edges(
        "discover_postings",
        _route_after_discover,
        {
            "extract_information": "extract_information",
            "handle_empty_results": "handle_empty_results",
        },
    )
    builder.add_edge("extract_information", "analyze_market")
    builder.add_edge("analyze_market", "generate_report")
    builder.add_edge("generate_report", "validate_results")
    builder.add_conditional_edges(
        "validate_results",
        _route_after_validate,
        {
            "generate_report": "generate_report",
            "done": END,
        },
    )
    builder.add_edge("finalize_unsupported", END)
    builder.add_edge("handle_empty_results", END)

    return builder.compile()


_COMPILED_GRAPH = build_scout_graph()


async def run_research_workflow(
    *,
    research_id: str,
    request_criteria: ResearchCreateRequest | dict[str, Any],
    initial_state: Optional[ScoutGraphState] = None,
    progress_callback=None,
) -> ScoutGraphState:
    """Execute or resume the compiled LangGraph workflow for a research session."""
    if initial_state is not None:
        state: ScoutGraphState = dict(initial_state)  # type: ignore[assignment]
        state["progress_callback"] = progress_callback
    else:
        req_dict = (
            request_criteria.model_dump()
            if isinstance(request_criteria, ResearchCreateRequest)
            else dict(request_criteria)
        )
        state = {
            "research_id": research_id,
            "request_criteria": req_dict,
            "clarification_required": False,
            "clarification_completed": False,
            "clarification_questions": [],
            "clarification_answers": {},
            "warnings": [],
            "errors": [],
            "repair_attempts": 0,
            "progress_callback": progress_callback,
        }

    result: ScoutGraphState = await _COMPILED_GRAPH.ainvoke(state)
    # Strip non-serializable callback before persistence
    result.pop("progress_callback", None)
    return result
