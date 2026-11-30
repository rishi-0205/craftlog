"""LangGraph StateGraph compilation and WebSocket adapter for Mentor."""

from functools import partial
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.mentor.nodes import (
    ask_clarify,
    build_repair,
    check_done,
    diagnose,
    enough_to_act,
    greet_mentor,
    listen,
    resolve_session,
    respond,
    retrieve,
)
from app.agents.mentor.state import MentorState
from app.schemas.ws import WS_TYPE_AGENT, WS_TYPE_AGENT_TEXT, WSMessage
from app.voice.session import VoiceSession


def _route_entry(state: MentorState) -> Literal["greet", "listen", "check_done"]:
    """Route incoming WebSocket turn cleanly into Mentor's state machine."""
    if state.get("pending_action") == "greet":
        return "greet"
    if state.get("has_responded_once"):
        return "check_done"
    return "listen"


def _pass_through(state: MentorState) -> dict[str, Any]:
    """No-op state holder node for post-response check_done routing."""
    _ = state
    return {}


def build_mentor_graph(
    checkpointer: BaseCheckpointSaver | None = None,
    llm: BaseChatModel | None = None,
) -> Any:
    """Build and compile the Mentor LangGraph state machine with MemorySaver."""
    listen_fn = partial(listen, llm=llm) if llm is not None else listen
    clarify_fn = partial(ask_clarify, llm=llm) if llm is not None else ask_clarify
    diagnose_fn = partial(diagnose, llm=llm) if llm is not None else diagnose

    graph = StateGraph(MentorState)
    graph.add_node("greet", greet_mentor)
    graph.add_node("check_done_gate", _pass_through)
    graph.add_node("listen", listen_fn)
    graph.add_node("retrieve", retrieve)
    graph.add_node("ask_clarify", clarify_fn)
    graph.add_node("diagnose", diagnose_fn)
    graph.add_node("build_repair", build_repair)
    graph.add_node("respond", respond)
    graph.add_node("resolve", resolve_session)

    graph.add_conditional_edges(
        START,
        _route_entry,
        {
            "greet": "greet",
            "listen": "listen",
            "check_done": "check_done_gate",
        },
    )
    graph.add_edge("greet", END)
    graph.add_conditional_edges(
        "check_done_gate",
        check_done,
        {
            "listen": "listen",
            "end": "resolve",
        },
    )
    graph.add_edge("resolve", END)
    graph.add_edge("listen", "retrieve")
    graph.add_conditional_edges(
        "retrieve",
        enough_to_act,
        {
            "ask_clarify": "ask_clarify",
            "diagnose": "diagnose",
            "respond": "respond",
        },
    )
    graph.add_edge("ask_clarify", END)
    graph.add_edge("diagnose", "build_repair")
    graph.add_edge("build_repair", "respond")
    graph.add_edge("respond", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver())


mentor_graph = build_mentor_graph()


async def handle_mentor_turn(
    session: VoiceSession,
    event_type: str,
    event_data: dict[str, Any],
    graph: Any | None = None,
) -> list[WSMessage]:
    """Invoke the Mentor graph for a WebSocket event and return agent_text replies."""
    active_graph = graph or mentor_graph
    config = {"configurable": {"thread_id": session.session_id}}

    if event_type == WS_TYPE_AGENT:
        graph_input: dict[str, Any] = {"pending_action": "greet"}
    else:
        text = str(event_data.get("text", "")).strip()
        graph_input = {
            "messages": [HumanMessage(content=text)],
            "pending_action": "user_input",
        }

    result_state: dict[str, Any] = await active_graph.ainvoke(graph_input, config=config)
    session.graph_state = result_state

    ai_messages = [m for m in (result_state.get("messages") or []) if isinstance(m, AIMessage)]
    if not ai_messages:
        return []

    return [
        WSMessage(
            type=WS_TYPE_AGENT_TEXT,
            payload={"text": str(ai_messages[-1].content), "lang": "en-IN"},
        )
    ]
