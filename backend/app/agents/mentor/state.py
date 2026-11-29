"""Typed state definition for the Mentor iterative diagnostic LangGraph agent."""

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class MentorState(TypedDict):
    """Diagnostic conversation state persisted per session by MemorySaver."""

    messages: Annotated[list[Any], add_messages]
    symptoms: list[str]
    ruled_out: list[str]
    attempted_diagnoses: list[str]
    excluded_job_ids: list[str]
    matched_job_ids: list[str]
    retrieved_jobs: list[dict[str, Any]]
    diagnosis: str | None
    repair_steps: list[str]
    pending_action: str | None
    has_responded_once: bool
    last_node: str | None
    turn_count: int
