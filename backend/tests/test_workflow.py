"""Tests for LangGraph orchestration, clarification gating, LLM error recovery, and edge cases."""

import pytest

from app.agents.nodes import apply_clarifications_to_state
from app.agents.workflow import run_research_workflow
from app.llm.provider import invoke_structured_with_fallback
from app.schemas.research import NormalizedRequirements, ResearchCreateRequest


@pytest.mark.asyncio
async def test_workflow_pauses_for_clarification_then_completes_sample_mode():
    req = ResearchCreateRequest(
        role="Generative AI Engineer",
        location="Bengaluru, India",
        experience_level="Fresher / 0-2 years",
        skills=["Python", "LangGraph", "RAG", "LLMs"],
        postings_limit=15,
        source_mode="sample_only",
        skip_clarification=False,
    )
    paused_state = await run_research_workflow(research_id="res-test-clarify", request_criteria=req)

    assert paused_state["phase"] == "awaiting_clarification"
    assert paused_state["clarification_required"] is True
    assert len(paused_state["clarification_questions"]) >= 1
    q_ids = {q["question_id"] for q in paused_state["clarification_questions"]}
    assert "employment_type" in q_ids
    # Already supplied fields should NOT be asked again
    assert "location" not in q_ids
    assert "skills" not in q_ids

    resumed_input = apply_clarifications_to_state(
        paused_state,
        answers={
            "employment_type": "Full-time",
            "include_remote": "Yes, include remote roles",
            "experience_flexible": "Yes, include adjacent experience levels",
            "include_related_titles": "Yes, include closely related titles",
        },
    )
    final_state = await run_research_workflow(
        research_id="res-test-clarify",
        request_criteria=resumed_input["request_criteria"],
        initial_state=resumed_input,
    )

    assert final_state["phase"] in ("completed", "completed_with_warnings")
    assert final_state["validation_passed"] is True
    assert len(final_state["extracted_records"]) > 0
    assert all(r["is_sample_data"] is True for r in final_state["extracted_records"])
    report = final_state["final_report"]
    assert report["limitations_and_data_quality"]["sample_data_disclosure"] is not None
    assert report["data_collection_summary"]["unique_postings_analysed"] == len(final_state["extracted_records"])


@pytest.mark.asyncio
async def test_workflow_handles_unsupported_job_category_gracefully():
    req = ResearchCreateRequest(
        role="write a poem about dragons",
        postings_limit=10,
        source_mode="sample_only",
        skip_clarification=True,
    )
    final_state = await run_research_workflow(research_id="res-test-unsupported", request_criteria=req)
    assert final_state["phase"] == "completed_with_warnings"
    assert final_state["normalized_requirements"]["is_supported_category"] is False
    assert len(final_state["warnings"]) >= 1


@pytest.mark.asyncio
async def test_workflow_handles_zero_search_results_gracefully():
    req = ResearchCreateRequest(
        role="Quantum Astrobiology Sculptor XYZ999",
        location="Antarctica",
        postings_limit=10,
        source_mode="sample_only",
        skip_clarification=True,
    )
    final_state = await run_research_workflow(research_id="res-test-empty", request_criteria=req)
    assert final_state["phase"] == "completed_with_warnings"
    assert final_state["market_statistics"]["unique_postings"] == 0
    assert final_state["final_report"]["data_collection_summary"]["unique_postings_analysed"] == 0
    assert final_state["final_report"]["limitations_and_data_quality"]["validation_status"] == "passed_with_warnings"


@pytest.mark.asyncio
async def test_llm_structured_fallback_recovers_from_malformed_output():
    class FakeBrokenStructuredModel:
        def with_structured_output(self, _schema):
            class _Runner:
                async def ainvoke(self, _messages):
                    raise ValueError("Malformed JSON output from model")
            return _Runner()

        async def ainvoke(self, _messages):
            class _Msg:
                content = '```json\n{"target_role": "AI Engineer", "role_category": "AI / Machine Learning", "is_supported_category": true}\n```'
            return _Msg()

    result, info = await invoke_structured_with_fallback(
        schema=NormalizedRequirements,
        system_prompt="test",
        user_prompt="test",
        chat_model=FakeBrokenStructuredModel(),  # type: ignore[arg-type]
    )
    assert result is not None
    assert info.success is True
    assert info.repaired is True
    assert result.target_role == "AI Engineer"
