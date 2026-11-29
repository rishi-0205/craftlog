"""Pytest configuration, shared path setup, and serialization-safe mock LLM."""

import json
import os
import sys
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import PrivateAttr

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")


class SequenceChatModel(BaseChatModel):
    """Deterministic fake chat model backed by a list (safe under tracer serialization)."""

    responses: list[str]
    _idx: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "sequence-fake-chat"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        _ = (messages, stop, run_manager, kwargs)
        if self._idx >= len(self.responses):
            raise RuntimeError(f"SequenceChatModel exhausted after {self._idx} calls")
        content = self.responses[self._idx]
        self._idx += 1
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])


def make_sequence_llm(payloads: list[dict[str, Any] | str]) -> SequenceChatModel:
    """Create a SequenceChatModel from dicts (auto-JSON-encoded) or strings."""
    encoded = [
        p if isinstance(p, str) else json.dumps(p, ensure_ascii=False)
        for p in payloads
    ]
    return SequenceChatModel(responses=encoded)
