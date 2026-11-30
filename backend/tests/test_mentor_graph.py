"""Tests for the Mentor iterative multi-hypothesis diagnostic LangGraph workflow."""

import asyncio
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.agents.mentor import nodes as mentor_nodes
from app.agents.mentor.graph import build_mentor_graph, handle_mentor_turn
from app.agents.mentor.prompts import INSUFFICIENT_DATA_TEXT
from app.schemas.ws import WS_TYPE_AGENT, WS_TYPE_AGENT_TEXT, WS_TYPE_TEXT_INPUT
from app.voice.session import VoiceSession
from tests.conftest import make_sequence_llm


def _make_fake_llm(payloads: list[dict[str, Any] | str]) -> Any:
    """Create a deterministic fake chat model returning JSON strings or prose."""
    return make_sequence_llm(payloads)


_SPARK_PLUG_JOB = {
    "id": "job-spark-1",
    "vehicle_model": "Honda Activa 6G",
    "symptom": "Won't start with self or kick",
    "diagnosis": "Dead spark plug with carbon deposit",
    "actions": [{"type": "change", "description": "Replaced dead spark plug"}],
    "parts": [{"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 180.0}],
    "labour_charge": 150.0,
    "total_amount": 330.0,
    "similarity_score": 0.91,
}

_SPARK_PLUG_JOB_2 = {
    "id": "job-spark-2",
    "vehicle_model": "Honda Activa 6G",
    "symptom": "Morning starting trouble",
    "diagnosis": "Dead spark plug",
    "actions": [{"type": "change", "description": "Cleaned ignition cap and replaced spark plug"}],
    "parts": [{"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 180.0}],
    "labour_charge": 150.0,
    "total_amount": 330.0,
    "similarity_score": 0.86,
}

_AIR_FILTER_JOB = {
    "id": "job-air-1",
    "vehicle_model": "Honda Activa 6G",
    "symptom": "Won't start and stalls on throttle",
    "diagnosis": "Choked air filter blocking air intake",
    "actions": [
        {"type": "clean", "description": "Cleaned air box"},
        {"type": "change", "description": "Replaced choked air filter"},
    ],
    "parts": [{"name": "Air Filter", "quantity": 1, "unit": "piece", "price": 220.0}],
    "labour_charge": 120.0,
    "total_amount": 340.0,
    "similarity_score": 0.80,
}

_BATTERY_JOB = {
    "id": "job-bat-1",
    "vehicle_model": "Honda Activa 6G",
    "symptom": "Self starter not cranking",
    "diagnosis": "Weak 12V battery failing load test",
    "actions": [{"type": "change", "description": "Replaced weak battery"}],
    "parts": [{"name": "Battery", "quantity": 1, "unit": "piece", "price": 1350.0}],
    "labour_charge": 100.0,
    "total_amount": 1450.0,
    "similarity_score": 0.88,
}


def test_mentor_clarify_then_diagnose_with_count_and_ruled_out_exclusion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Turn 1 triggers ask_clarify; Turn 2 diagnoses with job count and excludes Battery."""
    monkeypatch.setattr(
        mentor_nodes,
        "search",
        AsyncMock(return_value=[_BATTERY_JOB, _SPARK_PLUG_JOB, _SPARK_PLUG_JOB_2, _AIR_FILTER_JOB]),
    )

    llm = _make_fake_llm(
        [
            {"symptoms": ["Activa not starting"], "ruled_out": ["Battery"], "failed_previous_diagnosis": False},
            "क्या स्पार्क प्लग में करंट चेक किया?",
            {"symptoms": ["no spark at plug"], "ruled_out": [], "failed_previous_diagnosis": False},
            "लगता है स्पार्क प्लग खराब है, 2 पिछले मामलों में यही दिक्कत मिली थी।",
        ]
    )
    graph = build_mentor_graph(llm=llm)
    session = VoiceSession(session_id="mentor-sess-1", agent_type="mentor")

    greet = asyncio.run(handle_mentor_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    assert greet[0].type == WS_TYPE_AGENT_TEXT
    assert greet[0].payload["lang"] == "hi-IN"

    # Turn 1 -> ask_clarify
    turn1 = asyncio.run(
        handle_mentor_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Activa start nahi ho rahi, battery theek hai"},
            graph=graph,
        )
    )
    assert turn1[0].payload["text"].endswith("?")
    assert session.graph_state["last_node"] == "ask_clarify"
    # Battery job must have been excluded by ruled_out
    retrieved_ids = [j["id"] for j in session.graph_state["retrieved_jobs"]]
    assert "job-bat-1" not in retrieved_ids

    # Turn 2 -> diagnose + build_repair + respond
    turn2 = asyncio.run(
        handle_mentor_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Plug mein spark nahi aa raha"},
            graph=graph,
        )
    )
    reply_text = turn2[0].payload["text"]
    assert "2 पिछले मामलों में यह पैटर्न मिला" in reply_text
    assert "1." in reply_text
    assert "Spark Plug" in reply_text
    assert "Battery" not in reply_text


def test_mentor_iterative_second_diagnosis_and_exhausted_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When Diagnosis #1 fails and user asks for more, Mentor suggests Diagnosis #2 then fallback."""
    monkeypatch.setattr(
        mentor_nodes,
        "search",
        AsyncMock(return_value=[_SPARK_PLUG_JOB, _SPARK_PLUG_JOB_2, _AIR_FILTER_JOB]),
    )

    llm = _make_fake_llm(
        [
            # Turn 1
            {"symptoms": ["Activa not starting"], "ruled_out": [], "failed_previous_diagnosis": False},
            "क्या स्पार्क प्लग चेक किया?",
            # Turn 2 -> Diagnosis #1 (Spark Plug)
            {"symptoms": ["kick fails too"], "ruled_out": [], "failed_previous_diagnosis": False},
            "लगता है स्पार्क प्लग खराब है।",
            # Turn 3 -> User says Spark Plug changed, still not starting -> Diagnosis #2 (Air Filter)
            {"symptoms": [], "ruled_out": ["Spark Plug"], "failed_previous_diagnosis": True},
            "स्पार्क प्लग के अलावा 1 पिछले मामले में चोक एयर फ़िल्टर वजह निकली थी।",
            # Turn 4 -> User says Air Filter also checked/failed -> Exhausted fallback
            {"symptoms": [], "ruled_out": ["Air Filter"], "failed_previous_diagnosis": True},
        ]
    )
    graph = build_mentor_graph(llm=llm)
    session = VoiceSession(session_id="mentor-sess-2", agent_type="mentor")

    asyncio.run(handle_mentor_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    asyncio.run(handle_mentor_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Activa start nahi ho rahi"}, graph=graph))
    diag1 = asyncio.run(handle_mentor_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Kick bhi kaam nahi kar rahi"}, graph=graph))
    assert "Spark Plug" in diag1[0].payload["text"]

    # Previous diagnosis failed -> next grounded diagnosis (Air Filter)
    diag2 = asyncio.run(
        handle_mentor_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Spark plug badal diya, phir bhi start nahi ho rahi, aur kya ho sakta hai?"},
            graph=graph,
        )
    )
    assert "एयर फ़िल्टर" in diag2[0].payload["text"]
    assert "Air Filter" in diag2[0].payload["text"]
    assert "1." in diag2[0].payload["text"]

    # All remaining KB candidates exhausted -> explicit fallback
    exhausted = asyncio.run(
        handle_mentor_turn(
            session,
            WS_TYPE_TEXT_INPUT,
            {"text": "Air filter bhi saaf hai, nahi chali, aur batao?"},
            graph=graph,
        )
    )
    assert exhausted[0].payload["text"] == INSUFFICIENT_DATA_TEXT


def test_mentor_structured_diagnose_scopes_repair_steps_to_matched_jobs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Structured JSON diagnose scopes repair steps and parts strictly to matching_job_ids."""
    monkeypatch.setattr(
        mentor_nodes,
        "search",
        AsyncMock(return_value=[_AIR_FILTER_JOB, _SPARK_PLUG_JOB, _SPARK_PLUG_JOB_2]),
    )

    llm = _make_fake_llm(
        [
            {"symptoms": ["Activa not starting"], "ruled_out": [], "failed_previous_diagnosis": False},
            "क्या स्पार्क प्लग चेक किया?",
            {"symptoms": ["no spark at plug"], "ruled_out": [], "failed_previous_diagnosis": False},
            {
                "diagnosis_hindi": "लगता है स्पार्क प्लग खराब है।",
                "matching_job_ids": ["job-spark-1", "job-spark-2"],
                "insufficient_data": False,
            },
        ]
    )
    graph = build_mentor_graph(llm=llm)
    session = VoiceSession(session_id="mentor-sess-scoped", agent_type="mentor")

    asyncio.run(handle_mentor_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    asyncio.run(handle_mentor_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Activa start nahi ho rahi"}, graph=graph))
    reply = asyncio.run(handle_mentor_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Plug mein spark nahi hai"}, graph=graph))

    text = reply[0].payload["text"]
    assert "2 पिछले मामलों में यह पैटर्न मिला" in text
    assert "Spark Plug" in text
    assert "Air Filter" not in text


def test_mentor_non_diagnostic_turn_does_not_advance_turn_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Filler/acknowledgment turns with no diagnostic signal do not advance turn_count into diagnose."""
    monkeypatch.setattr(
        mentor_nodes,
        "search",
        AsyncMock(return_value=[_SPARK_PLUG_JOB, _SPARK_PLUG_JOB_2]),
    )
    llm = _make_fake_llm(
        [
            {"symptoms": ["Activa not starting"], "ruled_out": [], "failed_previous_diagnosis": False},
            "Battery check ki?",
            {"symptoms": [], "ruled_out": [], "failed_previous_diagnosis": False},
            "Kya kick se start ho rahi hai?",
        ]
    )
    graph = build_mentor_graph(llm=llm)
    session = VoiceSession(session_id="mentor-sess-gate", agent_type="mentor")

    asyncio.run(handle_mentor_turn(session, WS_TYPE_AGENT, {}, graph=graph))
    t1 = asyncio.run(handle_mentor_turn(session, WS_TYPE_TEXT_INPUT, {"text": "Activa start nahi ho rahi"}, graph=graph))
    assert t1[0].payload["text"].endswith("?")
    assert session.graph_state["turn_count"] == 1

    t2 = asyncio.run(handle_mentor_turn(session, WS_TYPE_TEXT_INPUT, {"text": "ok"}, graph=graph))
    assert t2[0].payload["text"].endswith("?")
    assert session.graph_state["last_node"] == "ask_clarify"
    assert session.graph_state["turn_count"] == 1


@pytest.mark.asyncio
async def test_mentor_listen_truncates_oversized_invalid_output_on_retry() -> None:
    """Ensure listen() does not echo unbounded invalid output into the retry prompt."""
    from langchain_core.messages import AIMessage, HumanMessage

    recorded_prompts: list[str] = []

    class _CapturingLLM:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages: list[Any], **_: Any) -> AIMessage:
            self.calls += 1
            recorded_prompts.append(str(messages[-1].content))
            if self.calls == 1:
                return AIMessage(content="not json " * 1500)
            return AIMessage(
                content='{"symptoms": ["Kick not working"], "ruled_out": [], "failed_previous_diagnosis": false}'
            )

    result = await mentor_nodes.listen(
        {"messages": [HumanMessage(content="Kick nahi lag rahi")], "turn_count": 1},
        llm=_CapturingLLM(),  # type: ignore[arg-type]
    )

    assert result["symptoms"] == ["Kick not working"]
    assert len(recorded_prompts) == 2
    assert len(recorded_prompts[1]) < 1000


def test_get_chat_model_strict_json_and_max_tokens() -> None:
    """Verify get_chat_model defaults to max_tokens=2048, repetition_penalty, and response_format."""
    from app.config import Settings
    from app.dependencies import get_chat_model

    cfg = Settings(
        llm_provider="modal",
        modal_llm_endpoint="https://example.modal.run",
        llm_model="sarvamai/sarvam-30b-fp8",
    )

    text_llm = get_chat_model(temperature=0.2, settings=cfg)
    assert getattr(text_llm, "max_tokens", None) == 2048
    assert getattr(text_llm, "model_kwargs", {}) == {}
    assert "repetition_penalty" not in getattr(text_llm, "extra_body", {})

    json_llm = get_chat_model(temperature=0.0, settings=cfg, json_mode=True)
    assert getattr(json_llm, "max_tokens", None) == 2048
    assert getattr(json_llm, "model_kwargs", {}) == {"response_format": {"type": "json_object"}}

    schema_fmt = {"type": "json_schema", "json_schema": {"name": "s", "strict": True, "schema": {}}}
    schema_llm = get_chat_model(temperature=0.1, settings=cfg, response_format=schema_fmt)
    assert getattr(schema_llm, "model_kwargs", {}) == {"response_format": schema_fmt}

    groq_cfg = Settings(llm_provider="groq", groq_api_key="test-key")
    groq_llm = get_chat_model(temperature=0.1, settings=groq_cfg, response_format=schema_fmt)
    assert getattr(groq_llm, "model_kwargs", {}) == {"response_format": {"type": "json_object"}}


@pytest.mark.asyncio
async def test_mentor_listen_recovers_from_length_finish_reason_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ensure LengthFinishReasonError on attempt 0 falls back to json_mode=False on retry."""
    from types import SimpleNamespace
    from langchain_core.messages import AIMessage, HumanMessage
    from openai import LengthFinishReasonError
    from app import dependencies

    factory_calls: list[dict[str, Any]] = []

    class _FakeLLM:
        def __init__(self, json_mode: bool) -> None:
            self.json_mode = json_mode

        async def ainvoke(self, messages: list[Any], **_: Any) -> AIMessage:
            _ = messages
            if self.json_mode:
                raise LengthFinishReasonError(
                    completion=SimpleNamespace(usage="CompletionUsage(completion_tokens=2048)")  # type: ignore[arg-type]
                )
            return AIMessage(
                content='{"symptoms":["Engine noise"],"ruled_out":[],"failed_previous_diagnosis":false}'
            )

    def _fake_get_chat_model(**kwargs: Any) -> _FakeLLM:
        factory_calls.append(kwargs)
        return _FakeLLM(json_mode=bool(kwargs.get("json_mode")))

    monkeypatch.setattr(dependencies, "get_chat_model", _fake_get_chat_model)

    result = await mentor_nodes.listen(
        {"messages": [HumanMessage(content="Engine awaz kar raha hai")], "turn_count": 0},
    )

    assert result["symptoms"] == ["Engine noise"]
    assert len(factory_calls) == 2
    assert factory_calls[0]["json_mode"] is True
    assert factory_calls[0]["response_format"] is not None
    assert factory_calls[1]["json_mode"] is False
    assert factory_calls[1]["response_format"] is None


def test_parse_diagnose_output_recovers_malformed_json_without_leaking_braces() -> None:
    """Malformed JSON from XGrammar must extract diagnosis_hindi + UUIDs instead of leaking raw JSON."""
    malformed = (
        '{\n  "diagnosis_hindi": "स्पार्क प्लग खराब है।",\n'
        '  "         "matching_job_ids": ["job-spark-1"]'
    )
    diag_text, matched = mentor_nodes._parse_diagnose_output(
        malformed,
        [_SPARK_PLUG_JOB, _AIR_FILTER_JOB],
    )
    assert diag_text == "स्पार्क प्लग खराब है।"
    assert not str(diag_text).startswith("{")
    assert matched == ["job-spark-1"]
