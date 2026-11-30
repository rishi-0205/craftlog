"""WebSocket router and message orchestration for Craftlog voice sessions."""

import base64
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.dependencies import CraftlogError
from app.schemas.ws import (
    WS_TYPE_AGENT,
    WS_TYPE_AGENT_TEXT,
    WS_TYPE_AUDIO_CHUNK,
    WS_TYPE_AUDIO_END,
    WS_TYPE_CONFIRM,
    WS_TYPE_ERROR,
    WS_TYPE_JOB_CARD,
    WS_TYPE_SAVED,
    WS_TYPE_TEXT_INPUT,
    WS_TYPE_THINKING,
    WS_TYPE_TRANSCRIPT,
    AgentPayload,
    AudioChunkPayload,
    ConfirmPayload,
    TextInputPayload,
    WSMessage,
)
from app.voice.session import (
    VoiceSession,
    get_or_create_session,
    schedule_session_cleanup,
    sessions,
)
from app.voice.stt import transcribe

router = APIRouter()
logger = logging.getLogger("craftlog.voice")

AgentTurnHandler = Callable[[VoiceSession, str, dict[str, Any]], Awaitable[list[WSMessage]]]


async def _send_ws_message(websocket: WebSocket, message: WSMessage) -> None:
    """Serialize and send a WSMessage envelope over an open WebSocket."""
    await websocket.send_json(message.model_dump())


async def _default_agent_handler(
    session: VoiceSession,
    event_type: str,
    event_data: dict[str, Any],
) -> list[WSMessage]:
    """Temporary Phase 2 handler before Scribe and Mentor graphs are attached."""
    if event_type == WS_TYPE_AGENT:
        greeting = (
            "Namaste! Job poori ho gayi? Batao kya hua tha gaadi mein."
            if session.agent_type == "scribe"
            else "Namaste! Gaadi mein kya dikkat aa rahi hai? Batao."
        )
        return [
            WSMessage(
                type=WS_TYPE_AGENT_TEXT,
                payload={"text": greeting, "lang": "en-IN"},
            )
        ]

    if event_type in (WS_TYPE_AUDIO_END, WS_TYPE_TEXT_INPUT):
        text = str(event_data.get("text", "")).strip()
        return [
            WSMessage(
                type=WS_TYPE_AGENT_TEXT,
                payload={"text": text, "lang": "en-IN"},
            )
        ]

    return []


_agent_handlers: dict[str, AgentTurnHandler] = {}


def register_agent_handler(agent_type: str, handler: AgentTurnHandler) -> None:
    """Register an agent turn handler for 'scribe' or 'mentor'."""
    _agent_handlers[agent_type] = handler


async def _dispatch_to_agent(
    session: VoiceSession,
    event_type: str,
    event_data: dict[str, Any],
) -> list[WSMessage]:
    """Invoke the registered agent handler or fall back to Phase 2 echo."""
    if session.agent_type is None:
        raise CraftlogError("Agent must be selected before sending input")

    handler = _agent_handlers.get(session.agent_type, _default_agent_handler)
    return await handler(session, event_type, event_data)


async def handle_ws_message(session: VoiceSession, raw_message: WSMessage) -> list[WSMessage]:
    """Process one parsed WSMessage and return outbound WSMessage objects."""
    msg_type = raw_message.type
    payload = raw_message.payload or {}

    if msg_type == WS_TYPE_AGENT:
        parsed = AgentPayload.model_validate(payload)
        if session.agent_type == parsed.type:
            session.audio_buffer.clear()
            return []
        session.agent_type = parsed.type
        session.audio_buffer.clear()
        return await _dispatch_to_agent(session, WS_TYPE_AGENT, {"agent_type": parsed.type})

    if msg_type == WS_TYPE_AUDIO_CHUNK:
        parsed_chunk = AudioChunkPayload.model_validate(payload)
        try:
            chunk_bytes = base64.b64decode(parsed_chunk.data, validate=True)
        except Exception as exc:
            raise CraftlogError(f"Invalid base64 audio_chunk: {exc}") from exc
        session.audio_buffer.extend(chunk_bytes)
        return []

    if msg_type == WS_TYPE_AUDIO_END:
        audio_bytes = bytes(session.audio_buffer)
        session.audio_buffer.clear()
        if session.agent_type is None:
            raise CraftlogError("Agent must be selected before sending input")
        if session.websocket is not None:
            await _send_ws_message(session.websocket, WSMessage(type=WS_TYPE_THINKING, payload={}))
        transcript_text = await transcribe(audio_bytes, language="hi")
        if session.websocket is not None:
            await _send_ws_message(
                session.websocket,
                WSMessage(type=WS_TYPE_TRANSCRIPT, payload={"text": transcript_text}),
            )
        return await _dispatch_to_agent(
            session, WS_TYPE_AUDIO_END, {"text": transcript_text}
        )

    if msg_type == WS_TYPE_TEXT_INPUT:
        parsed_text = TextInputPayload.model_validate(payload)
        cleaned = parsed_text.text.strip()
        if not cleaned:
            raise CraftlogError("Text input cannot be empty")
        if session.websocket is not None:
            await _send_ws_message(session.websocket, WSMessage(type=WS_TYPE_THINKING, payload={}))
        return await _dispatch_to_agent(session, WS_TYPE_TEXT_INPUT, {"text": cleaned})

    if msg_type == WS_TYPE_CONFIRM:
        parsed_confirm = ConfirmPayload.model_validate(payload)
        if session.websocket is not None:
            await _send_ws_message(session.websocket, WSMessage(type=WS_TYPE_THINKING, payload={}))
        return await _dispatch_to_agent(
            session,
            WS_TYPE_CONFIRM,
            {"confirmed": parsed_confirm.confirmed},
        )

    raise CraftlogError(f"Unsupported WebSocket message type: {msg_type}")


@router.websocket("/ws/{session_id}")
async def voice_websocket(websocket: WebSocket, session_id: str) -> None:
    """Persistent WebSocket endpoint handling voice and text turns for a session."""
    await websocket.accept()
    existing = sessions.get(session_id)
    if existing is not None and existing.websocket is not None and existing.websocket is not websocket:
        try:
            await existing.websocket.close(code=1000)
        except Exception:
            pass
    session, reconnected = get_or_create_session(session_id, websocket)
    logger.info("ws.connect session=%s reconnected=%s", session_id, reconnected)

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                data = json.loads(raw_text)
                message = WSMessage.model_validate(data)
                outbound = await handle_ws_message(session, message)
                for reply in outbound:
                    await _send_ws_message(websocket, reply)
            except (CraftlogError, ValidationError, json.JSONDecodeError) as exc:
                logger.warning("ws.error session=%s err=%s", session_id, exc)
                await _send_ws_message(
                    websocket,
                    WSMessage(type=WS_TYPE_ERROR, payload={"message": str(exc)}),
                )
            except Exception as exc:
                logger.exception("ws.internal_error session=%s", session_id)
                await _send_ws_message(
                    websocket,
                    WSMessage(
                        type=WS_TYPE_ERROR,
                        payload={"message": f"Internal error: {exc}"},
                    ),
                )
    except WebSocketDisconnect:
        logger.info("ws.disconnect session=%s", session_id)
        schedule_session_cleanup(session_id, websocket=websocket)


__all__ = [
    "WS_TYPE_JOB_CARD",
    "WS_TYPE_SAVED",
    "handle_ws_message",
    "register_agent_handler",
    "router",
]
