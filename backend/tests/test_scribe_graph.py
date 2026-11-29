"""Tests for the Scribe job-logging LangGraph workflow."""

import asyncio
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.agents.scribe import nodes as scribe_nodes
from app.agents.scribe.graph import build_scribe_graph, handle_scribe_turn
from app.dependencies import ExtractionError
from app.schemas.ws import (
    WS_TYPE_AGENT,
    WS_TYPE_AGENT_TEXT,
    WS_TYPE_CONFIRM,
    WS_TYPE_JOB_CARD,
    WS_TYPE_SAVED,
    WS_TYPE_TEXT_INPUT,
)
from app.voice.session import VoiceSession
from tests.conftest import make_sequence_llm


def _make_fake_llm(payloads: list[dict[str, Any] | str]) -> Any:
    """Create a deterministic fake chat model returning JSON strings in order."""
    return make_sequence_llm(payloads)


def test_scribe_full_narration_and_button_confirm_saves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Complete narration reaches confirm, emits job_card, and button confirm saves."""
    monkeypatch.setattr(scribe_nodes, "save_job", AsyncMock(return_value="saved-job-101"))

    full_extraction = {
        "vehicle_number": "UP32AB1234",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Won't start in morning",
        "diagnosis": "Dead spark plug",
        "actions": [{"type": "change", "description": "Replaced spark plug"}],
        "parts": [{"name": "plug", "quantity": 1, "unit": "piece", "price": 180}],
        "parts_none": False,
        "labour_charge": 250,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([full_extraction]))
    session = VoiceSession(session_id="scribe-sess-1", agent_type="scribe")

    greet_msgs = asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    assert greet_msgs[0].type == WS_TYPE_AGENT_TEXT
    assert greet_msgs[0].payload["lang"] == "hi-IN"

    turn1 = asyncio.run(
        handle_scribe_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Honda Activa 6G UP32AB1234 start nahi ho rahi thi, plug badla 180 ka, labour 250"},
            graph=graph,
        )
    )
    assert [m.type for m in turn1] == [WS_TYPE_JOB_CARD, WS_TYPE_AGENT_TEXT]
    assert turn1[0].payload["parts"][0]["name"] == "Spark Plug"
    assert turn1[0].payload["total_amount"] == 430.0
    assert "सही है?" in turn1[1].payload["text"]

    confirm_msgs = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_CONFIRM, {"confirmed": True}, graph=graph)
    )
    assert [m.type for m in confirm_msgs] == [WS_TYPE_SAVED, WS_TYPE_AGENT_TEXT]
    assert confirm_msgs[0].payload == {"job_id": "saved-job-101"}


def test_scribe_missing_labour_asks_followup_then_spoken_haan_saves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing labour_charge triggers ask_next; spoken 'haan' at confirm triggers save."""
    monkeypatch.setattr(scribe_nodes, "save_job", AsyncMock(return_value="saved-job-202"))

    partial_1 = {
        "vehicle_number": "DL8SCX4421",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Won't start",
        "diagnosis": "Choked air filter",
        "actions": [{"type": "change", "description": "Replaced air filter"}],
        "parts": [{"name": "air filter", "quantity": 1, "unit": "piece", "price": 220}],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": None,
    }
    partial_2 = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [],
        "parts_none": False,
        "labour_charge": 150,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([partial_1, partial_2]))
    session = VoiceSession(session_id="scribe-sess-2", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    turn1 = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Activa DL8SCX4421 air filter badla"}, graph=graph)
    )
    assert len(turn1) == 1
    assert turn1[0].type == WS_TYPE_AGENT_TEXT
    assert "लेबर चार्ज" in turn1[0].payload["text"]

    turn2 = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "150"}, graph=graph)
    )
    assert [m.type for m in turn2] == [WS_TYPE_JOB_CARD, WS_TYPE_AGENT_TEXT]
    assert turn2[0].payload["labour_charge"] == 150.0

    spoken_yes = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "haan sahi hai"}, graph=graph)
    )
    assert [m.type for m in spoken_yes] == [WS_TYPE_SAVED, WS_TYPE_AGENT_TEXT]
    assert spoken_yes[0].payload == {"job_id": "saved-job-202"}


def test_scribe_reject_triggers_ask_correct_and_overwrites_field(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Saying 'nahi' triggers ask_correct and allows subsequent correction overwrite."""
    monkeypatch.setattr(scribe_nodes, "save_job", AsyncMock(return_value="saved-job-303"))

    initial = {
        "vehicle_number": "MH12DE5590",
        "vehicle_model": "Hero Splendor+",
        "symptom": "Chain slack noise",
        "diagnosis": "Loose drive chain",
        "actions": [{"type": "fix", "description": "Tightened drive chain"}],
        "parts": [],
        "parts_none": True,
        "labour_charge": 100,
        "total_amount": None,
    }
    correction = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [],
        "parts_none": True,
        "labour_charge": 150,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([initial, correction]))
    session = VoiceSession(session_id="scribe-sess-3", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    turn1 = asyncio.run(
        handle_scribe_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Splendor+ MH12DE5590 chain tight ki, koi part nahi laga, labour 100"},
            graph=graph,
        )
    )
    assert turn1[0].type == WS_TYPE_JOB_CARD
    assert turn1[0].payload["parts"] == []

    reject = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "nahi"}, graph=graph)
    )
    assert len(reject) == 1
    assert "क्या बदलना है" in reject[0].payload["text"]

    fixed = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "labour 150 hai"}, graph=graph)
    )
    assert fixed[0].type == WS_TYPE_JOB_CARD
    assert fixed[0].payload["labour_charge"] == 150.0


def test_scribe_invalid_json_raises_extraction_error_after_retry() -> None:
    """Invalid JSON twice raises ExtractionError cleanly."""
    graph = build_scribe_graph(llm=_make_fake_llm(["not json", "still not json"]))
    session = VoiceSession(session_id="scribe-sess-err", agent_type="scribe")
    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))

    with pytest.raises(ExtractionError):
        asyncio.run(
            handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "test"}, graph=graph)
        )
