"""LangGraph StateGraph compilation and WebSocket adapter for Scribe."""

from functools import partial
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.scribe.nodes import (
    ask_correct,
    ask_next,
    check_complete,
    classify_confirmation_utterance,
    confirm,
    extract,
    greet,
    save,
)
from app.agents.scribe.state import ScribeState
from app.schemas.ws import (
    WS_TYPE_AGENT,
    WS_TYPE_AGENT_TEXT,
    WS_TYPE_CONFIRM,
    WS_TYPE_JOB_CARD,
    WS_TYPE_SAVED,
    WSMessage,
)
from app.voice.session import VoiceSession


def _route_entry(state: ScribeState) -> Literal["greet", "extract", "save", "ask_correct"]:
    """Determine which node executes at the start of the current WebSocket turn."""
    pending = state.get("pending_action")
    if pending == "greet":
        return "greet"
    if pending == "confirm_true":
        return "save"
    if pending == "confirm_false":
        return "ask_correct"

    if state.get("awaiting_confirm"):
        messages = state.get("messages") or []
        human_messages = [m for m in messages if isinstance(m, HumanMessage)]
        if human_messages:
            intent = classify_confirmation_utterance(str(human_messages[-1].content))
            if intent == "confirm":
                return "save"
            if intent == "reject":
                return "ask_correct"
    return "extract"


def _prepare_correction_if_needed(state: ScribeState) -> dict[str, Any]:
    """Ensure spoken corrections at confirm step enable field overwrite."""
    if state.get("awaiting_confirm"):
        return {"awaiting_correction": True, "awaiting_confirm": False, "asked_counts": {}}
    return {}


def build_scribe_graph(
    checkpointer: BaseCheckpointSaver | None = None,
    llm: BaseChatModel | None = None,
) -> Any:
    """Build and compile the Scribe LangGraph state machine with MemorySaver."""
    extract_fn = partial(extract, llm=llm) if llm is not None else extract
    ask_next_fn = partial(ask_next, llm=llm) if llm is not None else ask_next

    async def extract_with_correction(state: ScribeState) -> dict[str, Any]:
        updates = _prepare_correction_if_needed(state)
        merged_state = {**state, **updates} if updates else state
        result = await extract_fn(merged_state)  # type: ignore[arg-type]
        return {**updates, **result}

    graph = StateGraph(ScribeState)
    graph.add_node("greet", greet)
    graph.add_node("extract", extract_with_correction)
    graph.add_node("ask_next", ask_next_fn)
    graph.add_node("confirm", confirm)
    graph.add_node("ask_correct", ask_correct)
    graph.add_node("save", save)

    graph.add_conditional_edges(
        START,
        _route_entry,
        {
            "greet": "greet",
            "extract": "extract",
            "save": "save",
            "ask_correct": "ask_correct",
        },
    )
    graph.add_edge("greet", END)
    graph.add_conditional_edges(
        "extract",
        check_complete,
        {
            "ask_next": "ask_next",
            "confirm": "confirm",
        },
    )
    graph.add_edge("ask_next", END)
    graph.add_edge("confirm", END)
    graph.add_edge("ask_correct", END)
    graph.add_edge("save", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver())


scribe_graph = build_scribe_graph()


async def handle_scribe_turn(
    session: VoiceSession,
    event_type: str,
    event_data: dict[str, Any],
    graph: Any | None = None,
) -> list[WSMessage]:
    """Invoke the Scribe graph for a WebSocket event and format outbound messages."""
    active_graph = graph or scribe_graph
    config = {"configurable": {"thread_id": session.session_id}}

    if event_type == WS_TYPE_AGENT:
        graph_input: dict[str, Any] = {"pending_action": "greet"}
    elif event_type == WS_TYPE_CONFIRM:
        confirmed = bool(event_data.get("confirmed"))
        graph_input = {"pending_action": "confirm_true" if confirmed else "confirm_false"}
    else:
        text = str(event_data.get("text", "")).strip()
        graph_input = {
            "messages": [HumanMessage(content=text)],
            "pending_action": "user_input",
        }

    result_state: dict[str, Any] = await active_graph.ainvoke(graph_input, config=config)
    session.graph_state = result_state

    outbound: list[WSMessage] = []
    last_node = result_state.get("last_node")

    if last_node == "confirm":
        outbound.append(WSMessage(type=WS_TYPE_JOB_CARD, payload=result_state["job_card"]))
    elif last_node == "save" and result_state.get("saved_job_id"):
        outbound.append(
            WSMessage(
                type=WS_TYPE_SAVED,
                payload={"job_id": result_state["saved_job_id"]},
            )
        )

    ai_messages = [m for m in (result_state.get("messages") or []) if isinstance(m, AIMessage)]
    if ai_messages:
        outbound.append(
            WSMessage(
                type=WS_TYPE_AGENT_TEXT,
                payload={"text": str(ai_messages[-1].content), "lang": "hi-IN"},
            )
        )

    return outbound
