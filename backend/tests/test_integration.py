"""End-to-end integration tests for FastAPI app, CORS, grace period, and Scribe->Mentor flow."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

from app.agents.mentor import nodes as mentor_nodes
from app.agents.mentor.graph import build_mentor_graph, handle_mentor_turn
from app.agents.scribe import nodes as scribe_nodes
from app.agents.scribe.graph import build_scribe_graph, handle_scribe_turn
from app.config import Settings, get_settings
from app.dependencies import TranscriptionError
from app.main import create_app
from app.voice import router as voice_router
from app.voice import session as voice_session
from tests.conftest import make_sequence_llm


def test_health_and_cors_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    """Health endpoint returns ok and CORS parses ALLOWED_ORIGINS properly."""
    dev_settings = Settings(environment="development", allowed_origins="https://craftlog.vercel.app")
    assert "http://localhost:3000" in dev_settings.cors_origins
    assert "https://craftlog.vercel.app" in dev_settings.cors_origins

    prod_settings = Settings(environment="production", allowed_origins="https://the-craftlog.vercel.app/")
    assert prod_settings.cors_origins == ["https://the-craftlog.vercel.app"]

    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://the-craftlog.vercel.app/")
    get_settings.cache_clear()
    try:
        app_instance = create_app()
        with TestClient(app_instance) as client:
            res = client.get("/health", headers={"Origin": "http://localhost:3000"})
            assert res.status_code == 200
            assert res.json() == {"status": "ok"}
            assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"

            vercel_res = client.get("/health", headers={"Origin": "https://the-craftlog.vercel.app"})
            assert vercel_res.status_code == 200
            assert vercel_res.headers.get("access-control-allow-origin") == "https://the-craftlog.vercel.app"

            preflight = client.options(
                "/warmup",
                headers={
                    "Origin": "https://the-craftlog.vercel.app",
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert preflight.status_code == 200
            assert preflight.headers.get("access-control-allow-origin") == "https://the-craftlog.vercel.app"
    finally:
        get_settings.cache_clear()


def test_websocket_errors_do_not_close_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    """STT or validation errors emit 'error' message while keeping WebSocket open."""
    voice_session.sessions.clear()
    app_instance = create_app()
    monkeypatch.setattr(
        voice_router,
        "transcribe",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(TranscriptionError("Groq failed")),
    )

    with TestClient(app_instance) as client:
        with client.websocket_connect("/ws/err-sess-1") as ws:
            ws.send_json({"type": "agent", "payload": {"session_id": "err-sess-1", "type": "mentor"}})
            greet = ws.receive_json()
            assert greet["type"] == "agent_text"

            ws.send_text("{bad-json")
            err1 = ws.receive_json()
            assert err1["type"] == "error"

            ws.send_json({"type": "audio_end", "payload": {"session_id": "err-sess-1"}})
            thinking = ws.receive_json()
            err2 = ws.receive_json()
            assert thinking["type"] == "thinking"
            assert err2["type"] == "error"
            assert "Groq failed" in err2["payload"]["message"]

            # Socket must remain usable after errors
            ws.send_json({"type": "agent", "payload": {"session_id": "err-sess-1", "type": "scribe"}})
            greet2 = ws.receive_json()
            assert greet2["type"] == "agent_text"


def test_session_grace_period_preserves_and_expires_state() -> None:
    """Session state survives disconnect within grace period and expires after timeout."""
    voice_session.sessions.clear()

    async def _exercise_grace() -> None:
        s1, reconnected1 = voice_session.get_or_create_session("grace-1", websocket=None)  # type: ignore[arg-type]
        assert reconnected1 is False
        s1.agent_type = "scribe"

        voice_session.schedule_session_cleanup("grace-1", grace_seconds=1)
        assert "grace-1" in voice_session.sessions

        # Reconnect immediately -> cancels cleanup and preserves agent_type
        s2, reconnected2 = voice_session.get_or_create_session("grace-1", websocket="ws-new")  # type: ignore[arg-type]
        assert reconnected2 is True
        assert s2.agent_type == "scribe"
        assert s2.grace_task is None

        # Disconnect and let short timer expire -> session is removed
        voice_session.schedule_session_cleanup("grace-1", grace_seconds=0)
        await asyncio.sleep(0.05)
        assert "grace-1" not in voice_session.sessions

    asyncio.run(_exercise_grace())


def test_end_to_end_scribe_saves_and_mentor_retrieves_over_websocket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scribe logs a job via WS, disconnects, and Mentor retrieves that job in a new WS session."""
    voice_session.sessions.clear()
    in_memory_kb: list[dict[str, Any]] = []

    async def fake_save_job(job_card: dict[str, Any], raw_transcript: str | None = None) -> str:
        job_id = f"kb-job-{len(in_memory_kb) + 1}"
        in_memory_kb.append(
            {
                "id": job_id,
                **job_card,
                "raw_transcript": raw_transcript,
                "similarity_score": 0.92,
            }
        )
        return job_id

    async def fake_search(query: str, top_k: int = 5) -> list[dict[str, Any]]:
        _ = (query, top_k)
        # Return two strong matches including the job Scribe just logged
        return [
            *in_memory_kb,
            {
                "id": "kb-seed-2",
                "vehicle_model": "Honda Activa 6G",
                "symptom": "Cold start problem",
                "diagnosis": "Dead spark plug",
                "actions": [{"type": "change", "description": "Replaced spark plug"}],
                "parts": [{"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 180.0}],
                "labour_charge": 150.0,
                "total_amount": 330.0,
                "similarity_score": 0.85,
            },
        ]

    monkeypatch.setattr(scribe_nodes, "save_job", fake_save_job)
    monkeypatch.setattr(mentor_nodes, "search", fake_search)

    scribe_llm = make_sequence_llm(
        [
            {
                "vehicle_number": "UP32AB9999",
                "vehicle_model": "Honda Activa 6G",
                "symptom": "Won't start in morning",
                "diagnosis": "Dead spark plug",
                "actions": [{"type": "change", "description": "Replaced spark plug"}],
                "parts": [{"name": "plug", "quantity": 1, "unit": "piece", "price": 180}],
                "parts_none": False,
                "labour_charge": 200,
                "total_amount": None,
            }
        ]
    )
    mentor_llm = make_sequence_llm(
        [
            {"symptoms": ["Activa not starting"], "ruled_out": [], "failed_previous_diagnosis": False},
            "क्या किक से स्टार्ट हो रही है?",
            {"symptoms": ["kick fails too"], "ruled_out": [], "failed_previous_diagnosis": False},
            "लगता है स्पार्क प्लग खराब है, 2 पिछले मामलों में यही मिला था।",
        ]
    )

    test_scribe_graph = build_scribe_graph(checkpointer=MemorySaver(), llm=scribe_llm)
    test_mentor_graph = build_mentor_graph(checkpointer=MemorySaver(), llm=mentor_llm)

    app_instance = create_app()
    voice_router.register_agent_handler(
        "scribe",
        lambda s, et, ed: handle_scribe_turn(s, et, ed, graph=test_scribe_graph),
    )
    voice_router.register_agent_handler(
        "mentor",
        lambda s, et, ed: handle_mentor_turn(s, et, ed, graph=test_mentor_graph),
    )

    with TestClient(app_instance) as client:
        # 1. Scribe session logs and saves a job
        with client.websocket_connect("/ws/e2e-scribe-1") as ws:
            ws.send_json({"type": "agent", "payload": {"session_id": "e2e-scribe-1", "type": "scribe"}})
            assert ws.receive_json()["type"] == "agent_text"

            ws.send_json(
                {
                    "type": "text_input",
                    "payload": {
                        "session_id": "e2e-scribe-1",
                        "text": "Activa 6G UP32AB9999 start nahi ho rahi thi, plug 180 ka badla, labour 200",
                    },
                }
            )
            assert ws.receive_json()["type"] == "thinking"
            card_msg = ws.receive_json()
            assert card_msg["type"] == "job_card"
            assert card_msg["payload"]["total_amount"] == 380.0
            assert ws.receive_json()["type"] == "agent_text"

            ws.send_json({"type": "confirm", "payload": {"confirmed": True}})
            assert ws.receive_json()["type"] == "thinking"
            saved_msg = ws.receive_json()
            assert saved_msg == {"type": "saved", "payload": {"job_id": "kb-job-1"}}
            assert ws.receive_json()["type"] == "agent_text"

        assert len(in_memory_kb) == 1

        # 2. Mentor session retrieves and cites the newly logged job
        with client.websocket_connect("/ws/e2e-mentor-1") as ws:
            ws.send_json({"type": "agent", "payload": {"session_id": "e2e-mentor-1", "type": "mentor"}})
            assert ws.receive_json()["type"] == "agent_text"

            ws.send_json({"type": "text_input", "payload": {"session_id": "e2e-mentor-1", "text": "Activa start nahi ho rahi"}})
            assert ws.receive_json()["type"] == "thinking"
            clarify_msg = ws.receive_json()
            assert clarify_msg["payload"]["text"].endswith("?")

            ws.send_json({"type": "text_input", "payload": {"session_id": "e2e-mentor-1", "text": "Kick bhi nahi lag rahi"}})
            assert ws.receive_json()["type"] == "thinking"
            diag_msg = ws.receive_json()
            assert "2 पिछले मामलों में यह पैटर्न मिला" in diag_msg["payload"]["text"]
            assert "Spark Plug" in diag_msg["payload"]["text"]


def test_duplicate_agent_no_regreet_and_input_before_agent_errors() -> None:
    """Duplicate agent selection is a no-op; inputs before agent return an error."""
    voice_session.sessions.clear()
    app_instance = create_app()

    with TestClient(app_instance) as client:
        with client.websocket_connect("/ws/guard-sess-1") as ws:
            ws.send_json({"type": "text_input", "payload": {"session_id": "guard-sess-1", "text": "hello"}})
            assert ws.receive_json()["type"] == "thinking"
            err1 = ws.receive_json()
            assert err1["type"] == "error"

            ws.send_json({"type": "audio_end", "payload": {"session_id": "guard-sess-1"}})
            err2 = ws.receive_json()
            assert err2["type"] == "error"

            ws.send_json({"type": "agent", "payload": {"session_id": "guard-sess-1", "type": "mentor"}})
            greet = ws.receive_json()
            assert greet["type"] == "agent_text"

            # Duplicate agent message should not re-greet; verify next message is from text_input.
            ws.send_json({"type": "agent", "payload": {"session_id": "guard-sess-1", "type": "mentor"}})
            ws.send_json({"type": "text_input", "payload": {"session_id": "guard-sess-1", "text": ""}})
            err3 = ws.receive_json()
            assert err3["type"] == "error"


def test_short_audio_rejected_and_stale_ws_cleanup_ignored() -> None:
    """Audio under 500 bytes fails fast and stale socket cleanup preserves new socket."""
    from app.voice.stt import transcribe

    voice_session.sessions.clear()

    async def _run() -> None:
        with pytest.raises(TranscriptionError, match="Audio too short"):
            await transcribe(b"\x00" * 100)

        s1, _ = voice_session.get_or_create_session("dup-ws", websocket="ws-old")  # type: ignore[arg-type]
        s2, reconnected = voice_session.get_or_create_session("dup-ws", websocket="ws-new")  # type: ignore[arg-type]
        assert reconnected is True
        assert s1 is s2
        voice_session.schedule_session_cleanup("dup-ws", grace_seconds=1, websocket="ws-old")  # type: ignore[arg-type]
        assert s2.websocket == "ws-new"
        assert s2.grace_task is None

    asyncio.run(_run())
