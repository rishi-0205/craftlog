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


def test_scribe_correction_clears_parts_and_saves_agent_transcript(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Correction setting parts_none=True clears parts, recomputes total, and saves full transcript."""
    saved_payloads: list[dict[str, Any]] = []

    async def fake_save_job(job_card: dict[str, Any], raw_transcript: str | None = None) -> str:
        saved_payloads.append({"job_card": job_card, "raw_transcript": raw_transcript})
        return "saved-job-corr-1"

    monkeypatch.setattr(scribe_nodes, "save_job", fake_save_job)

    initial = {
        "vehicle_number": "AB12ZM1234",
        "vehicle_model": "Honda Activa",
        "symptom": "Vehicle not starting",
        "diagnosis": "Dirty spark plug",
        "actions": [{"type": "change", "description": "Replaced Spark Plug"}],
        "parts": [{"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 180}],
        "parts_none": False,
        "labour_charge": 150,
        "total_amount": None,
    }
    correction = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [{"type": "clean", "description": "Cleaned Spark Plug"}],
        "parts": [],
        "parts_none": True,
        "labour_charge": None,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([initial, correction]))
    session = VoiceSession(session_id="scribe-sess-corr", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    t1 = asyncio.run(
        handle_scribe_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Activa AB12ZM1234 start nahi ho rahi thi, plug badla 180, labour 150"},
            graph=graph,
        )
    )
    assert t1[0].payload["total_amount"] == 330.0
    assert len(t1[0].payload["parts"]) == 1

    asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "nahi"}, graph=graph))
    t2 = asyncio.run(
        handle_scribe_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "spark plug change nahi kiya, sirf saaf kiya"},
            graph=graph,
        )
    )
    assert t2[0].payload["parts"] == []
    assert t2[0].payload["total_amount"] == 150.0

    asyncio.run(handle_scribe_turn(session, WS_TYPE_CONFIRM, {"confirmed": True}, graph=graph))
    assert len(saved_payloads) == 1
    transcript = saved_payloads[0]["raw_transcript"] or ""
    assert "Agent: नमस्ते!" in transcript
    assert "User: Activa AB12ZM1234" in transcript


def test_scribe_asks_part_price_when_missing_and_recomputes_stale_total(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing part price triggers follow-up; adding a priced part recomputes stale LLM total."""
    monkeypatch.setattr(scribe_nodes, "save_job", AsyncMock(return_value="saved-job-price-1"))

    no_price = {
        "vehicle_number": "MH12AB1234",
        "vehicle_model": "TVS Pep+",
        "symptom": "Electric start issue",
        "diagnosis": "Weak battery",
        "actions": [{"type": "change", "description": "Battery"}],
        "parts": [{"name": "Battery", "quantity": 1, "unit": "piece", "price": None}],
        "parts_none": False,
        "labour_charge": 1500,
        "total_amount": None,
    }
    with_price = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [{"name": "Battery", "quantity": 1, "unit": "piece", "price": 2000}],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": None,
    }
    added_part_stale_total = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [
            {"type": "change", "description": "Battery"},
            {"type": "change", "description": "Spark Plug"},
        ],
        "parts": [
            {"name": "Battery", "quantity": 1, "unit": "piece", "price": 2000},
            {"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 500},
        ],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": 3500,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([no_price, with_price, added_part_stale_total]))
    session = VoiceSession(session_id="scribe-sess-price", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    t1 = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Pep+ MH12AB1234 battery badli labour 1500"}, graph=graph)
    )
    assert len(t1) == 1
    assert "कीमत" in t1[0].payload["text"]

    t2 = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "battery 2000"}, graph=graph))
    assert t2[0].type == WS_TYPE_JOB_CARD
    assert t2[0].payload["total_amount"] == 3500.0

    t3 = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "spark plug bhi badla 500"}, graph=graph)
    )
    assert t3[0].type == WS_TYPE_JOB_CARD
    assert t3[0].payload["total_amount"] == 4000.0


def test_scribe_adds_part_despite_stale_parts_none_asks_price_and_confirms_sahi_hain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Adding an unpriced part during confirm overrides parts_none, asks price, and 'सही हैं.' saves."""
    monkeypatch.setattr(scribe_nodes, "save_job", AsyncMock(return_value="saved-job-hain-1"))

    initial_no_parts = {
        "vehicle_number": "UP32H1624",
        "vehicle_model": "TVS Jupiter 6G",
        "symptom": "Engine noise",
        "diagnosis": "Dirt in carburetor",
        "actions": [{"type": "change", "description": "Carburetor"}],
        "parts": [],
        "parts_none": True,
        "labour_charge": 1000,
        "total_amount": None,
    }
    added_part_with_stale_flag = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [{"name": "Carburetor", "quantity": 1, "unit": "piece", "price": None}],
        "parts_none": True,
        "labour_charge": None,
        "total_amount": 1000,
    }
    priced_part = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [{"name": "Carburetor", "quantity": 1, "unit": "piece", "price": 1200}],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([initial_no_parts, added_part_with_stale_flag, priced_part]))
    session = VoiceSession(session_id="scribe-sess-hain", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    t1 = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Jupiter UP32H1624 carburetor clean labour 1000"}, graph=graph)
    )
    assert t1[0].type == WS_TYPE_JOB_CARD
    assert t1[0].payload["parts"] == []

    # Correction adds Carburetor without price (and even has stale parts_none=True): must ask part price
    t2 = asyncio.run(
        handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "naya carburetor lagaya parts mein likh lo"}, graph=graph)
    )
    assert len(t2) == 1
    assert "कीमत" in t2[0].payload["text"]

    t3 = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "1200"}, graph=graph))
    assert t3[0].type == WS_TYPE_JOB_CARD
    assert t3[0].payload["total_amount"] == 2200.0

    # Nasal Hindi 'सही हैं.' must save cleanly
    saved = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "सही हैं."}, graph=graph))
    assert [m.type for m in saved] == [WS_TYPE_SAVED, WS_TYPE_AGENT_TEXT]
    assert saved[0].payload == {"job_id": "saved-job-hain-1"}


def test_scribe_part_price_handles_cleaned_removal_fuzzy_merge_and_bare_amount() -> None:
    """Cleaned part removal, token-subset merge, and bare rupee reply resolve part_price without duplicate parts."""
    merged_parts = scribe_nodes._merge_parts_list(
        [{"name": "Rear Brake Shoe", "quantity": 1.0, "unit": "piece", "price": None}],
        [{"name": "Brake Shoe", "quantity": 1.0, "unit": "piece", "price": 220.0}],
        overwrite=False,
    )
    assert len(merged_parts) == 1
    assert merged_parts[0]["name"] == "Rear Brake Shoe"
    assert merged_parts[0]["price"] == 220.0

    # 1. Cleaned component mistakenly extracted as unpriced part -> removed via not_replaced_parts
    initial = {
        "vehicle_number": "UP32CD5678",
        "vehicle_model": "TVS Jupiter 6G",
        "symptom": "Rear brake noise",
        "diagnosis": "Worn rear brake shoe",
        "actions": [
            {"type": "change", "description": "Rear Brake Shoe"},
            {"type": "clean", "description": "Brake Drum"},
        ],
        "parts": [
            {"name": "Rear Brake Shoe", "quantity": 1.0, "unit": "piece", "price": None},
            {"name": "Brake Drum", "quantity": 1.0, "unit": "piece", "price": None},
        ],
        "not_replaced_parts": [],
        "parts_none": False,
        "labour_charge": 150,
        "total_amount": None,
    }
    drop_drum = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [],
        "not_replaced_parts": ["Brake Drum"],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": None,
    }
    bare_empty_llm = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [],
        "not_replaced_parts": [],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([initial, drop_drum, bare_empty_llm]))
    session = VoiceSession(session_id="scribe-sess-clean-drop", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    t1 = asyncio.run(
        handle_scribe_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "UP32CD5678 Jupiter 6G rear brake shoe badla brake drum saaf kiya labour 150"},
            graph=graph,
        )
    )
    assert "Brake Drum" in t1[0].payload["text"]
    assert "Rear Brake Shoe" in t1[0].payload["text"]

    # Clarify Brake Drum was only cleaned -> only Rear Brake Shoe remains unpriced
    t2 = asyncio.run(
        handle_scribe_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Brake drum naya nahi lagaya, sirf saaf kiya"},
            graph=graph,
        )
    )
    assert len(session.graph_state["job_card"]["parts"]) == 1
    assert "Rear Brake Shoe" in t2[0].payload["text"]

    # Bare amount "220 रुपे" fills the single remaining unpriced part and completes card
    t3 = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "220 रुपे"}, graph=graph))
    assert t3[0].type == WS_TYPE_JOB_CARD
    assert t3[0].payload["parts"][0]["price"] == 220.0
    assert t3[0].payload["total_amount"] == 370.0


def test_scribe_skips_stuck_followup_field_after_max_asks() -> None:
    """Unresolved part_price never loops past _MAX_FIELD_ASKS; advances to job_card/confirm."""
    unpriced = {
        "vehicle_number": "UP32CD5678",
        "vehicle_model": "TVS Jupiter 6G",
        "symptom": "Rear brake noise",
        "diagnosis": "Worn rear brake shoe",
        "actions": [{"type": "change", "description": "Rear Brake Shoe"}],
        "parts": [{"name": "Rear Brake Shoe", "quantity": 1.0, "unit": "piece", "price": None}],
        "not_replaced_parts": [],
        "parts_none": False,
        "labour_charge": 150,
        "total_amount": None,
    }
    noop = {
        "vehicle_number": None,
        "vehicle_model": None,
        "symptom": None,
        "diagnosis": None,
        "actions": [],
        "parts": [],
        "not_replaced_parts": [],
        "parts_none": False,
        "labour_charge": None,
        "total_amount": None,
    }
    graph = build_scribe_graph(llm=_make_fake_llm([unpriced, noop, noop]))
    session = VoiceSession(session_id="scribe-sess-loop-guard", agent_type="scribe")

    asyncio.run(handle_scribe_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    t1 = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "init"}, graph=graph))
    assert "कीमत" in t1[0].payload["text"]

    t2 = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "2 O BIS"}, graph=graph))
    assert "कीमत" in t2[0].payload["text"]

    # After 2 asks, Scribe must advance to job_card + confirm instead of asking a 3rd time
    t3 = asyncio.run(handle_scribe_turn(session, WS_TYPE_TEXT_INPUT, {"text": "still unclear"}, graph=graph))
    assert t3[0].type == WS_TYPE_JOB_CARD
    assert "सही है?" in t3[1].payload["text"]


def test_scribe_recomputes_total_when_labour_added_after_partial_llm_total() -> None:
    """Partial total_amount from turn 1 must recompute to parts+labour once labour_charge arrives."""
    merged = scribe_nodes._merge_job_card(
        {
            "vehicle_number": "UP32CD5678",
            "vehicle_model": "TVS Jupiter 6G",
            "symptom": "Brake noise",
            "diagnosis": "Worn brake shoe",
            "actions": [{"type": "fix", "description": "Rear Brake Shoe"}],
            "parts": [{"name": "Rear Brake Shoe", "quantity": 1.0, "unit": "piece", "price": 220.0}],
            "labour_charge": None,
            "total_amount": 220.0,
        },
        {
            "vehicle_number": None,
            "vehicle_model": None,
            "symptom": None,
            "diagnosis": None,
            "actions": [],
            "parts": [],
            "labour_charge": 150.0,
            "total_amount": 370.0,
        },
        overwrite=False,
    )
    assert merged["total_amount"] == 370.0

    # Also recompute even if LLM echoes the stale 220.0
    merged_stale = scribe_nodes._merge_job_card(
        {
            "parts": [{"name": "Rear Brake Shoe", "quantity": 1.0, "unit": "piece", "price": 220.0}],
            "labour_charge": None,
            "total_amount": 220.0,
        },
        {"labour_charge": 150.0, "total_amount": 220.0},
        overwrite=False,
    )
    assert merged_stale["total_amount"] == 370.0
