"""Typed state definition for the Scribe job-logging LangGraph agent."""

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class ScribeState(TypedDict):
    """Conversation and extraction state persisted per session by MemorySaver."""

    messages: Annotated[list[Any], add_messages]
    job_card: dict[str, Any]
    missing_fields: list[str]
    asked_counts: dict[str, int]
    confirmed: bool
    parts_confirmed_empty: bool
    awaiting_confirm: bool
    awaiting_correction: bool
    saved_job_id: str | None
    pending_action: str | None
    last_node: str | None
    turn_count: int
