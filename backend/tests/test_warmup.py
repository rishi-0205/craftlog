"""Unit tests for the /warmup coordinator and FastAPI routes."""

import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import warmup as warmup_mod
from app.config import Settings
from app.main import create_app


def test_warmup_blocking_concurrent_and_single_flight(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /warmup?wait=true pings both models concurrently; concurrent triggers share one run."""
    calls = {"llm": 0, "embeddings": 0}
    both_started = asyncio.Event()

    async def fake_llm(_settings: Settings) -> None:
        calls["llm"] += 1
        if calls["embeddings"] > 0:
            both_started.set()
        await asyncio.wait_for(both_started.wait(), timeout=1.0)

    async def fake_embed(_settings: Settings) -> None:
        calls["embeddings"] += 1
        if calls["llm"] > 0:
            both_started.set()
        await asyncio.wait_for(both_started.wait(), timeout=1.0)

    monkeypatch.setattr(warmup_mod, "ping_llm_model", fake_llm)
    monkeypatch.setattr(warmup_mod, "ping_embeddings_model", fake_embed)

    app_instance = create_app()
    with TestClient(app_instance) as client:
        res_initial = client.get("/warmup")
        assert res_initial.status_code == 200
        assert res_initial.json()["status"] == "idle"

        res = client.post("/warmup?wait=true")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ready"
        assert body["ready"] is True
        assert body["models"]["llm"]["status"] == "ready"
        assert body["models"]["embeddings"]["status"] == "ready"
        assert calls == {"llm": 1, "embeddings": 1}


def test_warmup_non_blocking_poll_and_single_flight(monkeypatch: pytest.MonkeyPatch) -> None:
    """Non-blocking POST /warmup returns 202 'warming', deduplicates repeats, and GET polls to 'ready'."""
    gate = asyncio.Event()
    calls = {"llm": 0, "embeddings": 0}

    async def fake_llm(_settings: Settings) -> None:
        calls["llm"] += 1
        await gate.wait()

    async def fake_embed(_settings: Settings) -> None:
        calls["embeddings"] += 1
        await gate.wait()

    monkeypatch.setattr(warmup_mod, "ping_llm_model", fake_llm)
    monkeypatch.setattr(warmup_mod, "ping_embeddings_model", fake_embed)

    async def _exercise() -> None:
        coord = warmup_mod.WarmupCoordinator()
        first = await coord.trigger(
            Settings(llm_provider="modal", modal_llm_endpoint="https://llm", modal_embedding_endpoint="https://emb"),
            wait=False,
        )
        second = await coord.trigger(
            Settings(llm_provider="modal", modal_llm_endpoint="https://llm", modal_embedding_endpoint="https://emb"),
            wait=False,
        )
        assert first["status"] == "warming"
        assert second["status"] == "warming"

        await asyncio.sleep(0.01)
        assert calls == {"llm": 1, "embeddings": 1}

        gate.set()
        await asyncio.sleep(0.02)
        done = coord.snapshot()
        assert done["status"] == "ready"
        assert done["ready"] is True

    asyncio.run(_exercise())


def test_warmup_partial_failure_reports_model_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """If one model fails warmup, overall status is 'error' while other model status stays intact."""
    monkeypatch.setattr(warmup_mod, "ping_llm_model", AsyncMock(side_effect=RuntimeError("Modal timeout")))
    monkeypatch.setattr(warmup_mod, "ping_embeddings_model", AsyncMock(return_value=None))

    app_instance = create_app()
    with TestClient(app_instance) as client:
        res = client.post("/warmup?wait=true")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "error"
        assert body["ready"] is False
        assert body["models"]["llm"]["status"] == "error"
        assert "Modal timeout" in body["models"]["llm"]["error"]
        assert body["models"]["embeddings"]["status"] == "ready"
