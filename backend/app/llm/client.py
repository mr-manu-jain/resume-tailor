"""Generic, model-agnostic JSON LLM client.

Public entry point::

    await call_json_model(
        modelTier="cheap" | "rewrite" | "premium",
        systemPrompt=...,
        userPrompt=...,
        schema=PydanticModelClass,
        temperature=0.2,
    )

Provider routing rules:
  * If a model string contains a forward slash (``provider/model``), route to
    Groq (this is how Groq references its models, e.g. ``openai/gpt-oss-120b``,
    ``meta-llama/llama-3.3-70b-versatile``).
  * If the string starts with ``gpt-``, ``o1``, ``o3``, ``o4``, ``chatgpt-``,
    or ``text-`` → route to OpenAI.
  * If neither provider has its API key configured → fall back to the
    deterministic ``MockModelClient`` so the full pipeline can still run.

JSON safety:
  * When ``schema`` is supplied we delegate parsing to
    ``with_structured_output`` which validates against the Pydantic model.
  * On JSON / schema failure we retry once with a "fix the JSON" instruction,
    then surface a controlled :class:`LlmJsonParsingError`.
"""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

from pydantic import BaseModel

from ..config import get_settings
from ..core.exceptions import LlmJsonParsingError
from .mock import MockModelClient

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

ModelTier = str  # "cheap" | "rewrite" | "premium"


def _resolve_model_for_tier(tier: ModelTier) -> str:
    s = get_settings()
    if tier == "cheap":
        return s.primary_cheap_model
    if tier == "rewrite":
        return s.primary_rewrite_model
    if tier == "premium":
        return s.premium_model
    raise ValueError(f"Unknown model tier: {tier!r}")


def _provider_for_model(model: str) -> str:
    if "/" in model:
        return "groq"
    lowered = model.lower()
    if lowered.startswith(("gpt-", "o1", "o3", "o4", "chatgpt-", "text-")):
        return "openai"
    return "openai"


def _can_use_provider(provider: str) -> bool:
    s = get_settings()
    if provider == "openai":
        return bool(s.openai_api_key)
    if provider == "groq":
        return bool(s.groq_api_key)
    return False


async def call_json_model(
    *,
    modelTier: ModelTier,
    systemPrompt: str,
    userPrompt: str,
    schema: type[T] | None = None,
    temperature: float = 0.2,
) -> Any:
    """Make a structured-JSON LLM call.

    Returns either a Pydantic instance of ``schema`` (when given) or a parsed
    JSON dict / list when ``schema`` is None.
    """
    settings = get_settings()
    model = _resolve_model_for_tier(modelTier)
    provider = _provider_for_model(model)

    if not settings.has_any_llm_key or not _can_use_provider(provider):
        if not _can_use_provider(provider):
            logger.info(
                "LLM provider '%s' not configured for tier=%s; falling back to mock.",
                provider,
                modelTier,
            )
        return await _call_mock(
            modelTier=modelTier,
            system_prompt=systemPrompt,
            user_prompt=userPrompt,
            schema=schema,
        )

    try:
        return await _call_real(
            provider=provider,
            model=model,
            system_prompt=systemPrompt,
            user_prompt=userPrompt,
            schema=schema,
            temperature=temperature,
        )
    except LlmJsonParsingError:
        raise
    except Exception as e:  # pragma: no cover - real-call fallback path
        logger.warning(
            "LLM call failed (provider=%s model=%s tier=%s): %s. Falling back to mock.",
            provider,
            model,
            modelTier,
            e,
        )
        return await _call_mock(
            modelTier=modelTier,
            system_prompt=systemPrompt,
            user_prompt=userPrompt,
            schema=schema,
        )


# ---------------------------------------------------------------------------
# Real provider call (LangChain)
# ---------------------------------------------------------------------------


async def _call_real(
    *,
    provider: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    schema: type[T] | None,
    temperature: float,
) -> Any:
    settings = get_settings()
    chat = _build_chat(provider, model, temperature)

    messages = [
        ("system", system_prompt),
        ("human", user_prompt),
    ]

    if schema is not None:
        try:
            structured = chat.with_structured_output(schema)
            result = await structured.ainvoke(messages)
            return result
        except Exception as first_err:
            logger.info("Structured-output retry for %s: %s", schema.__name__, first_err)
            repair_prompt = (
                user_prompt
                + "\n\n---\nReturn STRICT JSON only that matches the requested schema. "
                + "No markdown. No commentary."
            )
            try:
                structured = chat.with_structured_output(schema)
                return await structured.ainvoke(
                    [("system", system_prompt), ("human", repair_prompt)]
                )
            except Exception as second_err:
                raise LlmJsonParsingError(
                    "LLM did not return valid JSON for the requested schema.",
                    details={"schema": schema.__name__, "error": str(second_err)},
                ) from second_err
    else:
        # Free-form JSON: ask the model to return JSON, parse here.
        result = await chat.ainvoke(messages)
        text = getattr(result, "content", str(result)).strip()
        return _safe_json_parse(text)


def _build_chat(provider: str, model: str, temperature: float):
    settings = get_settings()
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model,
            api_key=settings.openai_api_key,
            temperature=temperature,
            timeout=60,
        )
    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=model,
            api_key=settings.groq_api_key,
            temperature=temperature,
            timeout=60,
        )
    raise ValueError(f"Unsupported provider: {provider}")


def _safe_json_parse(text: str) -> Any:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        # Try to extract the largest JSON object/array.
        for start, end in (("{", "}"), ("[", "]")):
            if start in cleaned and end in cleaned:
                fragment = cleaned[cleaned.index(start) : cleaned.rindex(end) + 1]
                try:
                    return json.loads(fragment)
                except json.JSONDecodeError:
                    continue
        raise LlmJsonParsingError(
            "Free-form JSON response could not be parsed.",
            details={"error": str(e), "preview": cleaned[:200]},
        ) from e


# ---------------------------------------------------------------------------
# Mock fallback
# ---------------------------------------------------------------------------


async def _call_mock(
    *,
    modelTier: ModelTier,
    system_prompt: str,
    user_prompt: str,
    schema: type[T] | None,
) -> Any:
    mock = MockModelClient()
    return await mock.call(
        tier=modelTier,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=schema,
    )
