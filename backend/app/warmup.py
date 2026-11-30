"""On-demand concurrent warmup coordinator for Modal LLM and Embedding servers."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from openai import AsyncOpenAI

from app.config import Settings, get_settings
from app.dependencies import _normalize_openai_base_url, get_embedding_client

logger = logging.getLogger("craftlog.warmup")

WarmupOverallStatus = Literal["idle", "warming", "ready", "error"]
ModelWarmupStatus = Literal["idle", "warming", "ready", "error"]


@dataclass
class ModelWarmupState:
    """Warmup status for a single backend model service."""

    status: ModelWarmupStatus = "idle"
    elapsed_ms: float | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize model warmup state to JSON-friendly dict."""
        return {
            "status": self.status,
            "elapsed_ms": self.elapsed_ms,
            "error": self.error,
        }


async def ping_embeddings_model(settings: Settings) -> None:
    """Send a minimal 1-token embedding request to wake the Modal embedding server."""
    endpoint = settings.modal_embedding_endpoint or settings.modal_llm_endpoint
    if not endpoint:
        raise ValueError("MODAL_EMBEDDING_ENDPOINT is not configured")

    client = get_embedding_client(settings)
    try:
        await client.embeddings.create(model=settings.embedding_model, input="ok")
    finally:
        await client.close()


async def ping_llm_model(settings: Settings) -> None:
    """Send a 1-token chat completion to wake the Modal LLM server (no-op for Groq)."""
    if settings.llm_provider == "groq":
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY is not configured")
        return

    if not settings.modal_llm_endpoint:
        raise ValueError("MODAL_LLM_ENDPOINT is not configured")

    client = AsyncOpenAI(
        base_url=_normalize_openai_base_url(settings.modal_llm_endpoint),
        api_key=settings.modal_api_key or "modal-placeholder",
        timeout=180.0,
        max_retries=1,
    )
    try:
        await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": "hi"}],
            max_tokens=1,
            temperature=0.0,
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )
    finally:
        await client.close()


@dataclass
class WarmupCoordinator:
    """Single-flight async coordinator tracking /warmup state across concurrent requests."""

    status: WarmupOverallStatus = "idle"
    elapsed_ms: float | None = None
    last_warmed_at: str | None = None
    models: dict[str, ModelWarmupState] = field(
        default_factory=lambda: {
            "llm": ModelWarmupState(),
            "embeddings": ModelWarmupState(),
        }
    )
    _task: asyncio.Task[None] | None = field(default=None, init=False, repr=False)

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of the current warmup status."""
        return {
            "status": self.status,
            "ready": self.status == "ready",
            "elapsed_ms": self.elapsed_ms,
            "last_warmed_at": self.last_warmed_at,
            "models": {name: state.to_dict() for name, state in self.models.items()},
        }

    def cancel(self) -> None:
        """Cancel any in-flight background warmup task on shutdown."""
        if self._task and not self._task.done():
            self._task.cancel()
        self._task = None

    async def _warm_one(
        self,
        name: str,
        fn: Any,
        settings: Settings,
    ) -> None:
        start = time.perf_counter()
        try:
            await fn(settings)
            elapsed = round((time.perf_counter() - start) * 1000, 1)
            self.models[name] = ModelWarmupState(status="ready", elapsed_ms=elapsed, error=None)
            logger.info("warmup.model ready model=%s elapsed_ms=%.1f", name, elapsed)
        except Exception as exc:
            elapsed = round((time.perf_counter() - start) * 1000, 1)
            self.models[name] = ModelWarmupState(
                status="error", elapsed_ms=elapsed, error=str(exc)
            )
            logger.warning("warmup.model failed model=%s elapsed_ms=%.1f err=%s", name, elapsed, exc)

    async def _run(self, settings: Settings) -> None:
        started = time.perf_counter()
        logger.info("warmup.start llm_provider=%s", settings.llm_provider)
        await asyncio.gather(
            self._warm_one("llm", ping_llm_model, settings),
            self._warm_one("embeddings", ping_embeddings_model, settings),
        )
        self.elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        has_error = any(m.status == "error" for m in self.models.values())
        self.status = "error" if has_error else "ready"
        if not has_error:
            self.last_warmed_at = datetime.now(timezone.utc).isoformat()
        logger.info("warmup.done status=%s elapsed_ms=%.1f", self.status, self.elapsed_ms)

    async def trigger(self, settings: Settings | None = None, wait: bool = False) -> dict[str, Any]:
        """Start a shared warmup task if not already running; optionally await completion."""
        cfg = settings or get_settings()
        if self._task is None or self._task.done():
            self.status = "warming"
            self.elapsed_ms = None
            self.models = {
                "llm": ModelWarmupState(status="warming"),
                "embeddings": ModelWarmupState(status="warming"),
            }
            self._task = asyncio.create_task(self._run(cfg))

        if wait:
            await self._task
        return self.snapshot()
