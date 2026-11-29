"""Pydantic v2 schemas and constants for the WebSocket message contract."""

from typing import Any, Literal

from pydantic import BaseModel

# Frontend -> Backend message types
WS_TYPE_AGENT = "agent"
WS_TYPE_AUDIO_CHUNK = "audio_chunk"
WS_TYPE_AUDIO_END = "audio_end"
WS_TYPE_TEXT_INPUT = "text_input"
WS_TYPE_CONFIRM = "confirm"

# Backend -> Frontend message types
WS_TYPE_TRANSCRIPT = "transcript"
WS_TYPE_AGENT_TEXT = "agent_text"
WS_TYPE_JOB_CARD = "job_card"
WS_TYPE_SAVED = "saved"
WS_TYPE_ERROR = "error"
WS_TYPE_THINKING = "thinking"


class WSMessage(BaseModel):
    """Standard JSON envelope for all WebSocket messages in both directions."""

    type: str
    payload: Any = None


class AgentPayload(BaseModel):
    """Payload for selecting the active agent on connection."""

    type: Literal["scribe", "mentor"]
    session_id: str | None = None


class AudioChunkPayload(BaseModel):
    """Payload carrying a base64-encoded audio/webm;codecs=opus chunk."""

    data: str
    session_id: str | None = None


class AudioEndPayload(BaseModel):
    """Payload signaling end of user speech."""

    session_id: str | None = None


class TextInputPayload(BaseModel):
    """Payload for typed fallback input."""

    text: str
    session_id: str | None = None


class ConfirmPayload(BaseModel):
    """Payload for Scribe job card confirmation or rejection."""

    confirmed: bool
    session_id: str | None = None


class TranscriptPayload(BaseModel):
    """Payload containing the transcribed user speech."""

    text: str


class AgentTextPayload(BaseModel):
    """Payload containing the agent's spoken reply and BCP-47 TTS language."""

    text: str
    lang: str = "hi-IN"


class SavedPayload(BaseModel):
    """Payload confirming job persistence in Supabase."""

    job_id: str


class ErrorPayload(BaseModel):
    """Payload describing a non-fatal error."""

    message: str
