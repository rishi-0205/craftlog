"""Shared exceptions and LLM/Embedding client dependencies."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI

from app.config import Settings, get_settings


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


def get_chat_model(
    temperature: float = 0.0,
    settings: Settings | None = None,
    max_tokens: int = 2048,
    json_mode: bool = False,
) -> BaseChatModel:
    """Build the configured LangChain chat model (Modal OpenAI-compatible or Groq)."""
    cfg = settings or get_settings()
    model_kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}

    if cfg.llm_provider == "groq":
        from langchain_groq import ChatGroq

        if not cfg.groq_api_key:
            raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")
        return ChatGroq(
            api_key=cfg.groq_api_key,
            model=cfg.groq_llm_model,
            temperature=temperature,
            max_tokens=max_tokens,
            model_kwargs=model_kwargs,
        )

    if not cfg.modal_llm_endpoint:
        raise ValueError("MODAL_LLM_ENDPOINT is required when LLM_PROVIDER=modal")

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
