"""Modular speech-to-text pipeline defaulting to Groq Whisper with Sarvam adapter."""

import json
import logging
import time
from typing import Protocol

import httpx
from langsmith import traceable

from app.config import Settings, get_settings
from app.dependencies import TranscriptionError
from app.utils.parts_dict import CANONICAL_PARTS

logger = logging.getLogger("craftlog.stt")

MIN_AUDIO_BYTES = 500
MAX_AUDIO_BYTES = 2_000_000

_WORKSHOP_TERMS = [
    "Activa 6G",
    "Splendor Plus",
    "Pulsar 150",
    "Jupiter",
    "Access 125",
    "TVS Pep+",
    "Apache",
    "electric start",
    "self start",
    "kick start",
    "labour charge",
]
SARVAM_KEYTERMS: list[str] = list(dict.fromkeys([*CANONICAL_PARTS, *_WORKSHOP_TERMS]))[:50]

HINGLISH_WORKSHOP_PROMPT = (
    "Activa 6G, Splendor Plus, Pulsar 150, Jupiter, Dio, "
    "spark plug, carburetor, air filter, oil filter, brake shoe, brake pad, "
    "clutch cable, accelerator cable, battery, engine oil, coolant, labour charge."
)


class BaseSTTProvider(Protocol):
    """Protocol implemented by pluggable speech-to-text providers."""

    async def transcribe(self, audio_bytes: bytes, language: str = "hi") -> str:
        """Transcribe raw audio bytes into text."""


class GroqWhisperProvider:
    """Groq Whisper STT implementation using whisper-large-v3-turbo."""

    def __init__(self, api_key: str, model: str = "whisper-large-v3-turbo") -> None:
        self._api_key = api_key
        self._model = model

    async def transcribe(self, audio_bytes: bytes, language: str = "hi") -> str:
        """Send audio_bytes to Groq whisper-large-v3-turbo and return transcript."""
        if not self._api_key:
            raise TranscriptionError("GROQ_API_KEY is not configured")

        try:
            from groq import AsyncGroq
        except ImportError as exc:
            raise TranscriptionError("groq package is not installed") from exc

        client = AsyncGroq(api_key=self._api_key)
        try:
            result = await client.audio.transcriptions.create(
                file=("audio.webm", audio_bytes, "audio/webm"),
                model=self._model,
                language=language,
                prompt=HINGLISH_WORKSHOP_PROMPT,
                response_format="json",
            )
            text = (getattr(result, "text", None) or "").strip()
            if not text:
                raise TranscriptionError("Groq Whisper returned an empty transcript")
            return text
        except TranscriptionError:
            raise
        except Exception as exc:
            raise TranscriptionError(f"Groq transcription failed: {exc}") from exc


class SarvamSTTProvider:
    """Sarvam AI STT implementation using saaras:v4."""

    ENDPOINT = "https://api.sarvam.ai/speech-to-text"

    def __init__(self, api_key: str, model: str = "saaras:v4") -> None:
        self._api_key = api_key
        self._model = model

    async def transcribe(self, audio_bytes: bytes, language: str = "hi") -> str:
        """Send audio_bytes to Sarvam AI /speech-to-text and return transcript."""
        if not self._api_key:
            raise TranscriptionError("SARVAM_API_KEY is not configured")

        lang_code = "en-IN" if language == "en" else "hi-IN"
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.post(
                    self.ENDPOINT,
                    headers={"api-subscription-key": self._api_key},
                    files={"file": ("audio.webm", audio_bytes, "audio/webm")},
                    data={
                        "model": self._model,
                        "mode": "codemix",
                        "language_code": lang_code,
                        "keyterms": json.dumps(SARVAM_KEYTERMS),
                    },
                )
            if response.status_code >= 400:
                raise TranscriptionError(
                    f"Sarvam API error {response.status_code}: {response.text}"
                )
            payload = response.json()
            text = (payload.get("transcript") or "").strip()
            if not text:
                raise TranscriptionError("Sarvam STT returned an empty transcript")
            return text
        except TranscriptionError:
            raise
        except Exception as exc:
            raise TranscriptionError(f"Sarvam transcription failed: {exc}") from exc


def get_stt_provider(settings: Settings | None = None) -> BaseSTTProvider:
    """Instantiate the configured modular STT provider."""
    cfg = settings or get_settings()
    if cfg.stt_provider == "sarvam":
        return SarvamSTTProvider(api_key=cfg.sarvam_api_key)
    return GroqWhisperProvider(api_key=cfg.groq_api_key)


@traceable(name="voice.stt.transcribe", run_type="tool")
async def transcribe(
    audio_bytes: bytes,
    language: str = "hi",
    provider: BaseSTTProvider | None = None,
    settings: Settings | None = None,
) -> str:
    """Transcribe audio bytes via the configured STT provider and trace latency in LangSmith."""
    if not audio_bytes:
        raise TranscriptionError("No audio data received")
    if len(audio_bytes) < MIN_AUDIO_BYTES:
        raise TranscriptionError("Audio too short, please hold the mic a bit longer")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise TranscriptionError("Audio clip too long, please keep it under 60 seconds")

    cfg = settings or get_settings()
    active_provider = provider or get_stt_provider(cfg)
    start_ns = time.perf_counter_ns()
    transcript = ""
    try:
        transcript = await active_provider.transcribe(audio_bytes, language=language)
        return transcript
    finally:
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
        logger.info(
            "stt.transcribe provider=%s bytes=%s elapsed_ms=%.1f chars=%s",
            type(active_provider).__name__,
            len(audio_bytes),
            elapsed_ms,
            len(transcript),
        )
