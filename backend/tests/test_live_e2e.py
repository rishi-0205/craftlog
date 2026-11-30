"""Live end-to-end pytest suite exercising real Supabase, Modal, Groq, and LangSmith."""

import asyncio
import random
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db.client import get_supabase_client, reset_supabase_client
from app.knowledge.embeddings import embed_text
from app.knowledge.retrieval import search
from app.knowledge.store import get_job
from app.main import create_app
from app.voice.session import sessions as voice_sessions


def _has_live_config() -> bool:
    """Return True when minimum live credentials are present in .env."""
    get_settings.cache_clear()
    cfg = get_settings()
    has_llm = bool(cfg.groq_api_key) if cfg.llm_provider == "groq" else bool(cfg.modal_llm_endpoint)
    has_emb = bool(cfg.modal_embedding_endpoint or cfg.modal_llm_endpoint)
    return bool(cfg.supabase_url and cfg.supabase_key and has_llm and has_emb)


pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not _has_live_config(),
        reason="Live API keys / Modal endpoints not configured in backend/.env",
    ),
]


def test_live_startup_dependencies() -> None:
    """Verify Supabase jobs table, STT, LLM, and embedding configs are live."""
    get_settings.cache_clear()
    cfg = get_settings()
    with TestClient(create_app()) as client:
        report = client.app.state.startup_report
        assert report["stt"] == "configured"
        assert report["llm"] == "configured"
        assert report["embeddings"] == "configured"
        assert report["supabase"] == "connected", (
            f"Supabase check failed ({report['supabase']}). "
            "Ensure 001_initial.sql was executed in Supabase SQL Editor."
        )
        res = client.get("/health")
        assert res.status_code == 200
        assert cfg.embedding_dim == 1536
    reset_supabase_client()


def test_live_embeddings_and_seeded_retrieval() -> None:
    """Verify live 1536-dim embeddings and pgvector match_jobs retrieval on seeded data."""

    async def _run() -> None:
        try:
            vec = await embed_text("Activa start nahi ho rahi")
            assert len(vec) == 1536

            results = await search("start nahi ho raha", top_k=5)
            for r in results:
                print(
                    f"[live-search] sim={r['similarity_score']:.4f} "
                    f"model={r['vehicle_model']} diag={r['diagnosis']}",
                    flush=True,
                )
            assert len(results) >= 2, (
                "Expected >= 2 matching jobs in Supabase. Run `python scripts/seed_db.py` first."
            )
            assert results[0]["similarity_score"] > 0.0
        finally:
            reset_supabase_client()

    asyncio.run(_run())


def test_live_scribe_and_mentor_websocket_roundtrip() -> None:
    """Run live Scribe logging -> Supabase save -> Mentor diagnosis over WebSocket."""
    app_instance = create_app()
    unique_plate = f"UP32AB{random.randint(1000, 9999)}"
    saved_job_id: str | None = None

    try:
        with TestClient(app_instance) as client:
            # 1. Live Scribe session
            scribe_sid = f"live-scribe-{uuid.uuid4().hex[:8]}"
            with client.websocket_connect(f"/ws/{scribe_sid}") as ws:
                ws.send_json({"type": "agent", "payload": {"session_id": scribe_sid, "type": "scribe"}})
                greet = ws.receive_json()
                assert greet["type"] == "agent_text"
                assert greet["payload"]["lang"] == "hi-IN"

                ws.send_json(
                    {
                        "type": "text_input",
                        "payload": {
                            "session_id": scribe_sid,
                            "text": (
                                f"Honda Activa 6G vehicle number {unique_plate} subah start nahi ho rahi thi. "
                                "Check kiya toh spark plug dead tha. Naya spark plug 180 ka daala, "
                                "labour charge 200 rupaye."
                            ),
                        },
                    }
                )
                assert ws.receive_json()["type"] == "thinking"
                msg = ws.receive_json()

                for _ in range(2):
                    if msg["type"] == "job_card":
                        break
                    assert msg["type"] == "agent_text", f"Unexpected message: {msg}"
                    ws.send_json(
                        {
                            "type": "text_input",
                            "payload": {
                                "session_id": scribe_sid,
                                "text": f"Vehicle number {unique_plate}, Honda Activa 6G, labour 200 rupaye.",
                            },
                        }
                    )
                    assert ws.receive_json()["type"] == "thinking"
                    msg = ws.receive_json()

                assert msg["type"] == "job_card", f"Expected job_card, got: {msg}"
                assert msg["payload"]["vehicle_number"] is not None
                assert any(p["name"] == "Spark Plug" for p in msg["payload"]["parts"])

                confirm_prompt = ws.receive_json()
                assert confirm_prompt["type"] == "agent_text"
                assert "सही है?" in confirm_prompt["payload"]["text"]

                ws.send_json(
                    {"type": "text_input", "payload": {"session_id": scribe_sid, "text": "haan sahi hai"}}
                )
                assert ws.receive_json()["type"] == "thinking"
                saved_msg = ws.receive_json()
                assert saved_msg["type"] == "saved", f"Expected saved, got: {saved_msg}"
                saved_job_id = saved_msg["payload"]["job_id"]
                assert ws.receive_json()["type"] == "agent_text"

            # Verify persisted in Supabase
            assert saved_job_id is not None
            fetched = asyncio.run(get_job(saved_job_id))
            assert fetched["id"] == saved_job_id
            reset_supabase_client()

            # 2. Live Mentor session
            mentor_sid = f"live-mentor-{uuid.uuid4().hex[:8]}"
            with client.websocket_connect(f"/ws/{mentor_sid}") as ws:
                ws.send_json({"type": "agent", "payload": {"session_id": mentor_sid, "type": "mentor"}})
                assert ws.receive_json()["type"] == "agent_text"

                ws.send_json(
                    {
                        "type": "text_input",
                        "payload": {"session_id": mentor_sid, "text": "Activa start nahi ho rahi, battery theek hai"},
                    }
                )
                assert ws.receive_json()["type"] == "thinking"
                clarify = ws.receive_json()
                assert clarify["type"] == "agent_text"
                assert clarify["payload"]["text"].endswith("?")

                ws.send_json(
                    {
                        "type": "text_input",
                        "payload": {"session_id": mentor_sid, "text": "Kick bhi nahi lag rahi, plug mein spark nahi hai"},
                    }
                )
                assert ws.receive_json()["type"] == "thinking"
                diag = ws.receive_json()
                assert diag["type"] == "agent_text"
                if "1." not in diag["payload"]["text"]:
                    st = voice_sessions.get(mentor_sid)
                    gs = st.graph_state if st else {}
                    print(
                        f"\n[mentor-debug] symptoms={gs.get('symptoms')} "
                        f"ruled_out={gs.get('ruled_out')} "
                        f"last_node={gs.get('last_node')} "
                        f"matched_job_ids={gs.get('matched_job_ids')} "
                        f"top_jobs={[(j.get('diagnosis'), round(float(j.get('similarity_score', 0)), 4)) for j in (gs.get('retrieved_jobs') or [])]}",
                        flush=True,
                    )
                assert "1." in diag["payload"]["text"]
                assert not diag["payload"]["text"].lstrip().startswith("{")
    finally:
        if saved_job_id:
            async def _cleanup() -> None:
                try:
                    sb = await get_supabase_client()
                    await sb.table("jobs").delete().eq("id", saved_job_id).execute()
                finally:
                    reset_supabase_client()

            asyncio.run(_cleanup())
        reset_supabase_client()
