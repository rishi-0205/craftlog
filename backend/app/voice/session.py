"""WebSocket session registry with 60-second reconnect grace period."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import WebSocket

SESSION_GRACE_SECONDS = 60


@dataclass
class VoiceSession:
    """Holds all live state for one WebSocket conversation session."""

    session_id: str
    websocket: WebSocket | None = None
    agent_type: Literal["scribe", "mentor"] | None = None
    audio_buffer: bytearray = field(default_factory=bytearray)
    graph_state: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    disconnected_at: datetime | None = None
    grace_task: asyncio.Task[None] | None = None


sessions: dict[str, VoiceSession] = {}


def get_or_create_session(
    session_id: str,
    websocket: WebSocket,
) -> tuple[VoiceSession, bool]:
    """Attach a WebSocket to an existing session within grace period or create a new one."""
    existing = sessions.get(session_id)
    if existing is not None:
        if existing.grace_task and not existing.grace_task.done():
            existing.grace_task.cancel()
        existing.grace_task = None
        existing.disconnected_at = None
        existing.websocket = websocket
        return existing, True

    created = VoiceSession(session_id=session_id, websocket=websocket)
    sessions[session_id] = created
    return created, False


def schedule_session_cleanup(
    session_id: str,
    grace_seconds: int = SESSION_GRACE_SECONDS,
    websocket: WebSocket | None = None,
) -> None:
    """Keep disconnected session state alive for grace_seconds before removing it."""
    session = sessions.get(session_id)
    if session is None:
        return
    if websocket is not None and session.websocket is not websocket:
        return

    session.websocket = None
    session.disconnected_at = datetime.now(timezone.utc)

    if session.grace_task and not session.grace_task.done():
        session.grace_task.cancel()

    async def _expire_after_grace() -> None:
        try:
            await asyncio.sleep(grace_seconds)
            current = sessions.get(session_id)
            if current is not None and current.websocket is None:
                sessions.pop(session_id, None)
        except asyncio.CancelledError:
            return

    session.grace_task = asyncio.create_task(_expire_after_grace())


def destroy_session(session_id: str) -> None:
    """Immediately cancel any cleanup timer and remove a session."""
    session = sessions.pop(session_id, None)
    if session and session.grace_task and not session.grace_task.done():
        session.grace_task.cancel()
