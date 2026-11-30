"""Tests for modular STT providers and WebSocket voice pipeline."""

import asyncio
import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.dependencies import TranscriptionError
from app.main import app
from app.voice import router as voice_router
from app.voice import session as voice_session
from app.voice.stt import GroqWhisperProvider, SarvamSTTProvider, get_stt_provider, transcribe


def test_stt_provider_selection() -> None:
    """get_stt_provider selects Groq by default and Sarvam when configured."""
    groq_provider = get_stt_provider(Settings(stt_provider="groq", groq_api_key="g-key"))
    assert isinstance(groq_provider, GroqWhisperProvider)

    sarvam_provider = get_stt_provider(Settings(stt_provider="sarvam", sarvam_api_key="s-key"))
    assert isinstance(sarvam_provider, SarvamSTTProvider)


def test_transcribe_success_and_empty_audio_error() -> None:
    """transcribe returns transcript from provider and raises TranscriptionError on empty audio."""
    fake_provider = MagicMock()
    fake_provider.transcribe = AsyncMock(return_value="Activa start nahi ho rahi")

    text = asyncio.run(transcribe(b"fake-webm-bytes" * 40, language="hi", provider=fake_provider))
    assert text == "Activa start nahi ho rahi"

    with pytest.raises(TranscriptionError):
        asyncio.run(transcribe(b"", language="hi", provider=fake_provider))


def test_sarvam_stt_provider_parses_transcript(monkeypatch: pytest.MonkeyPatch) -> None:
    """SarvamSTTProvider calls /speech-to-text and extracts transcript."""
    mock_response = SimpleNamespace(
        status_code=200,
        json=lambda: {"transcript": "स्पार्क प्लग बदल दिया"},
        text="ok",
    )
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    mock_client.post = AsyncMock(return_value=mock_response)

    monkeypatch.setattr("app.voice.stt.httpx.AsyncClient", lambda timeout: mock_client)

    provider = SarvamSTTProvider(api_key="test-sarvam-key")
    result = asyncio.run(provider.transcribe(b"audio-bytes", language="hi"))
    assert result == "स्पार्क प्लग बदल दिया"

    _, post_kwargs = mock_client.post.call_args
    assert post_kwargs["headers"] == {"api-subscription-key": "test-sarvam-key"}
    assert post_kwargs["data"]["model"] == "saaras:v4"
    assert post_kwargs["data"]["mode"] == "codemix"
    assert post_kwargs["data"]["language_code"] == "hi-IN"
    import json

    keyterms = json.loads(post_kwargs["data"]["keyterms"])
    assert 1 <= len(keyterms) <= 50
    assert "Spark Plug" in keyterms


def test_websocket_audio_and_text_input_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """audio_end emits thinking -> transcript -> agent_text; text_input skips transcript."""
    voice_session.sessions.clear()
    voice_router._agent_handlers.clear()
    monkeypatch.setattr(
        voice_router,
        "transcribe",
        AsyncMock(return_value="spark plug badla"),
    )

    client = TestClient(app)
    with client.websocket_connect("/ws/session-test-1") as ws:
        ws.send_json({"type": "agent", "payload": {"session_id": "session-test-1", "type": "scribe"}})
        greet = ws.receive_json()
        assert greet["type"] == "agent_text"
        assert greet["payload"]["lang"] == "hi-IN"

        chunk_b64 = base64.b64encode(b"webm-chunk-bytes").decode("ascii")
        ws.send_json({"type": "audio_chunk", "payload": {"session_id": "session-test-1", "data": chunk_b64}})
        ws.send_json({"type": "audio_end", "payload": {"session_id": "session-test-1"}})

        thinking = ws.receive_json()
        transcript = ws.receive_json()
        reply = ws.receive_json()
        assert thinking["type"] == "thinking"
        assert transcript == {"type": "transcript", "payload": {"text": "spark plug badla"}}
        assert reply["type"] == "agent_text"
        assert reply["payload"]["text"] == "spark plug badla"

        # Typed input must NOT emit transcript
        ws.send_json({"type": "text_input", "payload": {"session_id": "session-test-1", "text": "labour 200"}})
        thinking_2 = ws.receive_json()
        reply_2 = ws.receive_json()
        assert thinking_2["type"] == "thinking"
        assert reply_2["type"] == "agent_text"
        assert reply_2["payload"]["text"] == "labour 200"
