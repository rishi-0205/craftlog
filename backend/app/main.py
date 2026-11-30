"""FastAPI application entrypoint, startup dependency checks, CORS, and routes."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings

logger = logging.getLogger("craftlog")


def _configure_logging() -> None:
    """Attach an INFO stream handler to the craftlog logger if none exists."""
    craftlog_logger = logging.getLogger("craftlog")
    craftlog_logger.setLevel(logging.INFO)
    if not craftlog_logger.handlers:
        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        craftlog_logger.addHandler(handler)
    craftlog_logger.propagate = False


def _sync_langsmith_env(settings: Settings) -> None:
    """Enable LangSmith tracing only when an API key is configured."""
    if settings.langsmith_api_key and settings.langchain_tracing_v2:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
        os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ.setdefault("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
    else:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        os.environ["LANGSMITH_TRACING"] = "false"


_configure_logging()
_sync_langsmith_env(get_settings())

from app.agents.mentor.graph import handle_mentor_turn  # noqa: E402
from app.agents.scribe.graph import handle_scribe_turn  # noqa: E402
from app.db.client import get_supabase_client, reset_supabase_client  # noqa: E402
from app.voice.router import register_agent_handler, router as voice_router  # noqa: E402
from app.voice.session import destroy_session, sessions  # noqa: E402
from app.warmup import WarmupCoordinator  # noqa: E402


async def verify_startup_dependencies(settings: Settings) -> dict[str, str]:
    """Check configured external dependencies on startup without failing offline boots."""
    report: dict[str, str] = {}

    if settings.stt_provider == "sarvam":
        report["stt"] = "configured" if settings.sarvam_api_key else "missing SARVAM_API_KEY"
    else:
        report["stt"] = "configured" if settings.groq_api_key else "missing GROQ_API_KEY"

    if settings.llm_provider == "groq":
        report["llm"] = "configured" if settings.groq_api_key else "missing GROQ_API_KEY"
    else:
        report["llm"] = (
            "configured"
            if settings.modal_llm_endpoint
            else "missing MODAL_LLM_ENDPOINT"
        )

    report["embeddings"] = (
        "configured"
        if (settings.modal_embedding_endpoint or settings.modal_llm_endpoint)
        else "missing MODAL_EMBEDDING_ENDPOINT"
    )

    if settings.supabase_url and settings.supabase_key:
        try:
            client = await get_supabase_client(settings)
            await client.table("jobs").select("id").limit(1).execute()
            report["supabase"] = "connected"
        except Exception as exc:
            report["supabase"] = f"error: {exc}"
    else:
        report["supabase"] = "missing SUPABASE_URL or SUPABASE_KEY"

    logger.info("Startup dependency check: %s", report)
    return report


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Verify dependencies at startup and clean up session timers on shutdown."""
    settings = get_settings()
    _sync_langsmith_env(settings)
    application.state.startup_report = await verify_startup_dependencies(settings)
    try:
        yield
    finally:
        for sid in list(sessions.keys()):
            destroy_session(sid)
        warmup = getattr(application.state, "warmup", None)
        if warmup is not None:
            warmup.cancel()
        reset_supabase_client()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()
    coordinator = WarmupCoordinator()
    application = FastAPI(
        title="Craftlog Backend",
        description="Voice-first job logging and diagnostic AI engine for two-wheeler workshops.",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.warmup = coordinator

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_agent_handler("scribe", handle_scribe_turn)
    register_agent_handler("mentor", handle_mentor_turn)
    application.include_router(voice_router)

    @application.get("/health")
    async def health() -> dict[str, str]:
        """Liveness health check endpoint."""
        return {"status": "ok"}

    @application.post("/warmup")
    async def start_warmup(wait: bool = Query(default=False)) -> JSONResponse:
        """Start concurrent Modal model warmup and return current or final status."""
        snapshot = await coordinator.trigger(wait=wait)
        status_code = 202 if snapshot["status"] == "warming" else 200
        return JSONResponse(content=snapshot, status_code=status_code)

    @application.get("/warmup")
    async def get_warmup() -> dict[str, Any]:
        """Return live warmup status snapshot for polling clients."""
        return coordinator.snapshot()

    return application


app = create_app()
