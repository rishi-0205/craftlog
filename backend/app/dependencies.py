"""Shared exceptions and LLM/Embedding client dependencies."""

import json
import logging
import re
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI, LengthFinishReasonError

from app.config import Settings, get_settings

logger = logging.getLogger("craftlog.llm")


class CraftlogError(Exception):
    """Base application exception for Craftlog backend."""


class TranscriptionError(CraftlogError):
    """Raised when the STT provider fails to transcribe audio."""


class ExtractionError(CraftlogError):
    """Raised when the LLM returns invalid JSON after retry."""


class RetrievalError(CraftlogError):
    """Raised when semantic vector search against Supabase fails."""


class SaveError(CraftlogError):
    """Raised when saving or reading a job record in Supabase fails."""


def _normalize_openai_base_url(url: str) -> str:
    """Ensure OpenAI-compatible base_url ends with /v1."""
    cleaned = url.strip().rstrip("/")
    if cleaned and not cleaned.endswith("/v1"):
        return f"{cleaned}/v1"
    return cleaned


def strip_json_fences(raw: str) -> str:
    """Remove optional <think> blocks (closed or truncated) and markdown code fences."""
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
    text = re.sub(r"<think>.*$", "", text, flags=re.DOTALL).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def get_chat_model(
    temperature: float = 0.0,
    settings: Settings | None = None,
    max_tokens: int = 2048,
    json_mode: bool = False,
    response_format: dict[str, Any] | None = None,
) -> BaseChatModel:
    """Build the configured LangChain chat model (Modal OpenAI-compatible or Groq)."""
    cfg = settings or get_settings()
    resolved_format: dict[str, Any] | None = (
        response_format
        if response_format is not None
        else ({"type": "json_object"} if json_mode else None)
    )
    if cfg.llm_provider == "groq":
        from langchain_groq import ChatGroq

        if not cfg.groq_api_key:
            raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")
        groq_kwargs = (
            {"response_format": {"type": "json_object"}}
            if resolved_format is not None
            else {}
        )
        return ChatGroq(
            api_key=cfg.groq_api_key,
            model=cfg.groq_llm_model,
            temperature=temperature,
            max_tokens=max_tokens,
            model_kwargs=groq_kwargs,
        )

    if not cfg.modal_llm_endpoint:
        raise ValueError("MODAL_LLM_ENDPOINT is required when LLM_PROVIDER=modal")

    model_kwargs = {"response_format": resolved_format} if resolved_format is not None else {}

    return ChatOpenAI(
        base_url=_normalize_openai_base_url(cfg.modal_llm_endpoint),
        api_key=cfg.modal_api_key or "modal-placeholder",
        model=cfg.llm_model,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=180.0,
        max_retries=1,
        model_kwargs=model_kwargs,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )


async def invoke_json_with_retry(
    *,
    system_prompt: str,
    user_prompt: str,
    retry_schema_hint: str,
    temperature: float = 0.1,
    llm: BaseChatModel | None = None,
    response_format: dict[str, Any] | None = None,
    require_json: bool = True,
    log: logging.Logger | None = None,
    label: str = "llm.json",
) -> tuple[dict[str, Any] | None, str]:
    """Invoke LLM expecting JSON, recovering from LengthFinishReasonError and invalid JSON."""
    active_logger = log or logger
    failure_reason = ""

    for attempt in range(2):
        chat_model = llm or get_chat_model(
            temperature=temperature,
            json_mode=(attempt == 0),
            response_format=(response_format if attempt == 0 else None),
        )
        human_text = (
            user_prompt
            if attempt == 0
            else (
                f"{user_prompt}\n\n"
                f"Previous attempt failed ({failure_reason[:200]}). "
                "Return ONLY compact valid JSON on one line without extra whitespace: "
                f"{retry_schema_hint}"
            )
        )
        raw_output = ""
        try:
            response = await chat_model.ainvoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=human_text)]
            )
        except LengthFinishReasonError as exc:
            active_logger.warning("%s length limit hit attempt=%d err=%s", label, attempt, exc)
            failure_reason = "Output exceeded token limit due to repetition or whitespace."
            continue

        raw_output = str(response.content)
        if not require_json:
            try:
                candidate = json.loads(strip_json_fences(raw_output))
                return (candidate if isinstance(candidate, dict) else None), raw_output
            except Exception:
                return None, raw_output

        try:
            parsed = json.loads(strip_json_fences(raw_output))
            if isinstance(parsed, dict):
                return parsed, raw_output
        except Exception:
            pass
        active_logger.warning("%s invalid JSON attempt=%d snippet=%r", label, attempt, raw_output[:300])
        failure_reason = raw_output

    raise ExtractionError(f"{label} failed to return valid JSON after retry")


def get_embedding_client(settings: Settings | None = None) -> AsyncOpenAI:
    """Build an AsyncOpenAI client targeting the Modal OpenAI-compatible embedding server."""
    cfg = settings or get_settings()
    endpoint = cfg.modal_embedding_endpoint or cfg.modal_llm_endpoint
    if not endpoint:
        raise ValueError("MODAL_EMBEDDING_ENDPOINT is required for embeddings")

    return AsyncOpenAI(
        base_url=_normalize_openai_base_url(endpoint),
        api_key=cfg.modal_api_key or "modal-placeholder",
        timeout=180.0,
        max_retries=1,
    )
