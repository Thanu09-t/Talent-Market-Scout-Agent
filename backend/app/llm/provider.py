"""Configurable LLM provider factory with retries, structured output repair, and safe fallback."""

import asyncio
import json
import re
from typing import Any, Optional, Type, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.logging_config import get_logger

logger = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMInvocationResult(BaseModel):
    """Result wrapper capturing structured output, mode used, and any fallback warnings."""

    success: bool
    mode: str
    error: Optional[str] = None
    repaired: bool = False


def create_chat_model() -> tuple[Optional[BaseChatModel], str]:
    """Instantiate the configured LangChain chat model, or (None, 'deterministic_fallback') if unconfigured."""
    settings = get_settings()
    provider = settings.llm_provider

    if provider == "deterministic":
        return None, "deterministic_configured"

    if provider == "gemini":
        api_key = settings.effective_gemini_key
        if not api_key:
            return None, "deterministic_fallback (no GEMINI_API_KEY configured)"
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            kwargs: dict[str, Any] = {
                "model": settings.llm_model,
                "google_api_key": api_key,
                "timeout": settings.llm_timeout_seconds,
                "max_retries": 1,
            }
            if not settings.llm_model.startswith("gemini-3"):
                kwargs["temperature"] = settings.llm_temperature
            if "flash" in settings.llm_model and "lite" not in settings.llm_model:
                kwargs["thinking_budget"] = 0
            model = ChatGoogleGenerativeAI(**kwargs)
            return model, f"gemini:{settings.llm_model}"
        except Exception as exc:
            logger.warning("Failed to initialize ChatGoogleGenerativeAI: %s", exc)
            return None, f"deterministic_fallback (gemini init error: {type(exc).__name__})"

    if provider == "openai":
        if not settings.openai_api_key:
            return None, "deterministic_fallback (no OPENAI_API_KEY configured)"
        try:
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                temperature=settings.llm_temperature,
                timeout=settings.llm_timeout_seconds,
                max_retries=1,
            )
            return model, f"openai:{settings.openai_model}"
        except Exception as exc:
            logger.warning("Failed to initialize ChatOpenAI: %s", exc)
            return None, f"deterministic_fallback (openai init error: {type(exc).__name__})"

    if provider == "ollama":
        try:
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(
                model=settings.ollama_model,
                base_url=f"{settings.ollama_base_url.rstrip('/')}/v1",
                api_key="ollama",
                temperature=settings.llm_temperature,
                timeout=settings.llm_timeout_seconds,
            )
            return model, f"ollama:{settings.ollama_model}"
        except Exception as exc:
            logger.warning("Failed to initialize Ollama model: %s", exc)
            return None, f"deterministic_fallback (ollama init error: {type(exc).__name__})"

    return None, "deterministic_fallback"


def _extract_json_block(raw_text: str) -> Optional[dict[str, Any]]:
    """Attempt to recover JSON object from markdown-fenced or noisy LLM output."""
    if not raw_text:
        return None
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    candidate = fenced.group(1) if fenced else raw_text
    brace_match = re.search(r"\{.*\}", candidate, re.DOTALL)
    if not brace_match:
        return None
    try:
        parsed = json.loads(brace_match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except ValueError:
        return None


async def invoke_structured_with_fallback(
    *,
    schema: Type[T],
    system_prompt: str,
    user_prompt: str,
    chat_model: Optional[BaseChatModel] = None,
) -> tuple[Optional[T], LLMInvocationResult]:
    """Invoke LLM structured output with retry + JSON repair, returning None safely on failure."""
    if chat_model is None:
        chat_model, mode = create_chat_model()
    else:
        mode = getattr(chat_model, "model", None) or getattr(chat_model, "model_name", "llm")

    if chat_model is None:
        return None, LLMInvocationResult(success=False, mode=mode, error="No active LLM configured")

    settings = get_settings()
    last_error: Optional[str] = None
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]

    for attempt in range(settings.llm_max_retries + 1):
        try:
            structured_llm = chat_model.with_structured_output(schema)
            result = await structured_llm.ainvoke(messages)
            if isinstance(result, schema):
                return result, LLMInvocationResult(success=True, mode=str(mode))
            if isinstance(result, dict):
                validated = schema.model_validate(result)
                return validated, LLMInvocationResult(success=True, mode=str(mode))
            last_error = f"Unexpected structured output type: {type(result).__name__}"
        except (ValidationError, ValueError) as exc:
            last_error = f"Malformed structured output: {exc}"
            # Attempt plain-text JSON repair once
            try:
                raw_resp = await chat_model.ainvoke(
                    [
                        SystemMessage(
                            content=system_prompt
                            + "\nRespond strictly with valid JSON matching the requested schema."
                        ),
                        HumanMessage(content=user_prompt),
                    ]
                )
                content = str(getattr(raw_resp, "content", "") or "")
                recovered = _extract_json_block(content)
                if recovered is not None:
                    validated = schema.model_validate(recovered)
                    return validated, LLMInvocationResult(
                        success=True, mode=str(mode), repaired=True
                    )
            except Exception as repair_exc:
                last_error = f"Structured output repair failed: {repair_exc}"
        except Exception as exc:
            last_error = f"LLM invocation failed ({type(exc).__name__}): {exc}"

        if attempt < settings.llm_max_retries:
            await asyncio.sleep(0.8 * (attempt + 1))

    logger.warning("Structured LLM call failed after retries: %s", last_error)
    return None, LLMInvocationResult(
        success=False,
        mode=f"deterministic_fallback ({last_error})",
        error=last_error,
    )
