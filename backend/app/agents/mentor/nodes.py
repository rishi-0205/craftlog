"""LangGraph node functions for the Mentor iterative diagnostic agent."""

import json
import re
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langsmith import traceable

from app.agents.mentor.prompts import (
    CLARIFY_SYSTEM_PROMPT,
    DIAGNOSE_SYSTEM_PROMPT,
    INSUFFICIENT_DATA_TEXT,
    LISTEN_SYSTEM_PROMPT,
    MENTOR_GREETING_TEXT,
    MENTOR_RESOLVED_TEXT,
)
from app.agents.mentor.state import MentorState
from app.dependencies import ExtractionError, get_chat_model
from app.knowledge.retrieval import search
from app.utils.parts_dict import normalize_part_name

_FOLLOWUP_MARKERS = (
    "?",
    "kya",
    "aur",
    "phir",
    "kaise",
    "nahi",
    "nhi",
    "still",
    "doosra",
    "dusra",
    "next",
    "check",
    "failed",
    "didn't",
    "not working",
    "क्या",
    "और",
    "नहीं",
    "कैसे",
    "फिर",
    "दूसरा",
)


def _strip_json_fences(raw: str) -> str:
    """Remove optional markdown code fences around JSON output."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _merge_unique(existing: list[str], incoming: list[str]) -> list[str]:
    """Append unique case-insensitive strings while preserving order."""
    seen = {item.lower().strip() for item in existing}
    merged = list(existing)
    for item in incoming:
        cleaned = str(item).strip()
        if cleaned and cleaned.lower() not in seen:
            merged.append(cleaned)
            seen.add(cleaned.lower())
    return merged


def _job_matches_exclusions(
    job: dict[str, Any],
    ruled_out: list[str],
    attempted_diagnoses: list[str],
    excluded_job_ids: list[str],
) -> bool:
    """Return True if a past job matches any ruled-out cause or already-attempted diagnosis."""
    if str(job.get("id", "")) in set(excluded_job_ids):
        return True

    diagnosis_text = str(job.get("diagnosis") or "").lower()
    part_names = [str(p.get("name") or "").lower() for p in (job.get("parts") or [])]
    action_descs = [str(a.get("description") or "").lower() for a in (job.get("actions") or [])]
    searchable = " ".join([diagnosis_text, *part_names, *action_descs])

    for term in [*ruled_out, *attempted_diagnoses]:
        norm = normalize_part_name(term).lower()
        raw_lower = term.lower().strip()
        for needle in {raw_lower, norm}:
            if len(needle) >= 3 and (needle in diagnosis_text or needle in searchable):
                return True
    return False


@traceable(name="mentor.greet", run_type="chain")
async def greet_mentor(state: MentorState) -> dict[str, Any]:
    """Return opening Devanagari Hindi greeting for Mentor without an LLM call."""
    _ = state
    return {
        "messages": [AIMessage(content=MENTOR_GREETING_TEXT)],
        "symptoms": [],
        "ruled_out": [],
        "attempted_diagnoses": [],
        "excluded_job_ids": [],
        "retrieved_jobs": [],
        "diagnosis": None,
        "repair_steps": [],
        "pending_action": None,
        "has_responded_once": False,
        "last_node": "greet",
        "turn_count": 0,
    }


@traceable(name="mentor.listen", run_type="chain")
async def listen(
    state: MentorState,
    llm: BaseChatModel | None = None,
) -> dict[str, Any]:
    """Extract new symptoms, ruled-out causes, and failed-diagnosis feedback."""
    messages = state.get("messages") or []
    human_messages = [m for m in messages if isinstance(m, HumanMessage)]
    if not human_messages:
        raise ExtractionError("No user message found for Mentor listen node")

    latest_text = str(human_messages[-1].content)
    current_diagnosis = state.get("diagnosis")
    prompt = LISTEN_SYSTEM_PROMPT.replace(
        "{current_diagnosis}", current_diagnosis or "None"
    )

    chat_model = llm or get_chat_model(temperature=0.0)
    parsed: dict[str, Any] | None = None
    raw_output = ""

    for attempt in range(2):
        user_msg = (
            latest_text
            if attempt == 0
            else (
                f"{latest_text}\n\n"
                f"Previous output was invalid JSON ({raw_output}). "
                'Return ONLY {"symptoms": [...], "ruled_out": [...], "failed_previous_diagnosis": false}.'
            )
        )
        response = await chat_model.ainvoke(
            [SystemMessage(content=prompt), HumanMessage(content=user_msg)]
        )
        raw_output = str(response.content)
        try:
            candidate = json.loads(_strip_json_fences(raw_output))
            if isinstance(candidate, dict):
                parsed = candidate
                break
        except Exception:
            parsed = None

    if parsed is None:
        raise ExtractionError("Mentor listen node failed to parse JSON after retry")

    new_symptoms = [str(s) for s in (parsed.get("symptoms") or []) if str(s).strip()]
    new_ruled_out = [str(r) for r in (parsed.get("ruled_out") or []) if str(r).strip()]
    failed_prev = bool(parsed.get("failed_previous_diagnosis", False))

    symptoms = _merge_unique(state.get("symptoms") or [], new_symptoms)
    ruled_out = _merge_unique(state.get("ruled_out") or [], new_ruled_out)
    attempted = list(state.get("attempted_diagnoses") or [])
    excluded_ids = list(state.get("excluded_job_ids") or [])
    diagnosis = current_diagnosis
    repair_steps = list(state.get("repair_steps") or [])

    if failed_prev and current_diagnosis:
        ruled_out = _merge_unique(ruled_out, [current_diagnosis])
        attempted = _merge_unique(attempted, [current_diagnosis])
        # Exclude only the primary diagnosed job cluster, preserving distinct alternatives
        prior_jobs = state.get("retrieved_jobs") or []
        if prior_jobs:
            primary_diag = str(prior_jobs[0].get("diagnosis") or "").lower().strip()
            for job in prior_jobs:
                job_id = job.get("id")
                job_diag = str(job.get("diagnosis") or "").lower().strip()
                if job_id is not None and (
                    job is prior_jobs[0]
                    or (primary_diag and job_diag and (primary_diag in job_diag or job_diag in primary_diag))
                ):
                    excluded_ids = _merge_unique(excluded_ids, [str(job_id)])
        diagnosis = None
        repair_steps = []

    return {
        "symptoms": symptoms,
        "ruled_out": ruled_out,
        "attempted_diagnoses": attempted,
        "excluded_job_ids": excluded_ids,
        "diagnosis": diagnosis,
        "repair_steps": repair_steps,
        "pending_action": None,
        "last_node": "listen",
        "turn_count": state.get("turn_count", 0) + 1,
    }


@traceable(name="mentor.retrieve", run_type="chain")
async def retrieve(state: MentorState) -> dict[str, Any]:
    """Run pgvector semantic search on accumulated symptoms and filter ruled-out causes."""
    symptoms = state.get("symptoms") or []
    if not symptoms:
        messages = state.get("messages") or []
        human_messages = [m for m in messages if isinstance(m, HumanMessage)]
        query = str(human_messages[-1].content) if human_messages else ""
    else:
        query = ", ".join(symptoms)

    raw_results = await search(query, top_k=15) if query.strip() else []
    ruled_out = state.get("ruled_out") or []
    attempted = state.get("attempted_diagnoses") or []
    excluded_ids = state.get("excluded_job_ids") or []

    filtered = [
        job
        for job in raw_results
        if not _job_matches_exclusions(job, ruled_out, attempted, excluded_ids)
    ][:5]

    return {
        "retrieved_jobs": filtered,
        "last_node": "retrieve",
    }


def enough_to_act(state: MentorState) -> Literal["ask_clarify", "diagnose", "respond"]:
    """Decide whether to clarify, diagnose from remaining jobs, or return fallback."""
    retrieved = state.get("retrieved_jobs") or []
    attempted = state.get("attempted_diagnoses") or []
    turn_count = state.get("turn_count", 0)
    top_similarity = float(retrieved[0].get("similarity_score", 0.0)) if retrieved else 0.0

    if not attempted:
        if len(retrieved) >= 2 and top_similarity >= 0.75 and turn_count >= 2:
            return "diagnose"
        if turn_count >= 4:
            return "respond"
        return "ask_clarify"

    # Subsequent round after a previously failed diagnosis
    if len(retrieved) >= 1 and top_similarity >= 0.60:
        return "diagnose"
    return "respond"


@traceable(name="mentor.ask_clarify", run_type="chain")
async def ask_clarify(
    state: MentorState,
    llm: BaseChatModel | None = None,
) -> dict[str, Any]:
    """Generate one short Devanagari diagnostic question based on retrieved jobs."""
    retrieved = state.get("retrieved_jobs") or []
    symptoms = state.get("symptoms") or []
    ruled_out = state.get("ruled_out") or []

    if not retrieved and not symptoms:
        question = "गाड़ी का मॉडल कौन सा है और स्टार्ट करते वक्त क्या दिक्कत आ रही है?"
    else:
        chat_model = llm or get_chat_model(temperature=0.2)
        prompt = CLARIFY_SYSTEM_PROMPT.format(
            retrieved_jobs=json.dumps(retrieved, ensure_ascii=False),
            symptoms=", ".join(symptoms) or "None",
            ruled_out=", ".join(ruled_out) or "None",
        )
        response = await chat_model.ainvoke([SystemMessage(content=prompt)])
        question = str(response.content).strip()
        if not question.endswith("?"):
            question = f"{question.rstrip('।.')}?"

    return {
        "messages": [AIMessage(content=question)],
        "last_node": "ask_clarify",
    }


@traceable(name="mentor.diagnose", run_type="chain")
async def diagnose(
    state: MentorState,
    llm: BaseChatModel | None = None,
) -> dict[str, Any]:
    """Synthesize a grounded diagnosis strictly from remaining retrieved_jobs."""
    retrieved = state.get("retrieved_jobs") or []
    if not retrieved:
        return {
            "diagnosis": None,
            "last_node": "diagnose",
        }

    symptoms = state.get("symptoms") or []
    ruled_out = _merge_unique(
        state.get("ruled_out") or [],
        state.get("attempted_diagnoses") or [],
    )

    chat_model = llm or get_chat_model(temperature=0.1)
    prompt = DIAGNOSE_SYSTEM_PROMPT.format(
        retrieved_jobs=json.dumps(retrieved, ensure_ascii=False),
        symptoms=", ".join(symptoms) or "None",
        ruled_out=", ".join(ruled_out) or "None",
    )
    response = await chat_model.ainvoke([SystemMessage(content=prompt)])
    diagnosis_text = str(response.content).strip()

    if "पर्याप्त डेटा नहीं" in diagnosis_text or not diagnosis_text:
        return {
            "diagnosis": None,
            "last_node": "diagnose",
        }

    attempted = _merge_unique(
        state.get("attempted_diagnoses") or [],
        [diagnosis_text, str(retrieved[0].get("diagnosis") or "")],
    )
    return {
        "diagnosis": diagnosis_text,
        "attempted_diagnoses": attempted,
        "last_node": "diagnose",
    }


@traceable(name="mentor.build_repair", run_type="chain")
async def build_repair(state: MentorState) -> dict[str, Any]:
    """Extract ordered repair steps purely from matching retrieved jobs (no LLM call)."""
    if not state.get("diagnosis"):
        return {"repair_steps": [], "last_node": "build_repair"}

    retrieved = state.get("retrieved_jobs") or []
    ordered_buckets: dict[str, list[str]] = {"fix": [], "clean": [], "change": []}
    seen: set[str] = set()

    for job in retrieved:
        for action in job.get("actions") or []:
            action_type = str(action.get("type", "fix")).lower().strip()
            desc = str(action.get("description") or "").strip()
            if desc and desc.lower() not in seen:
                seen.add(desc.lower())
                bucket = ordered_buckets.get(action_type, ordered_buckets["fix"])
                bucket.append(desc)

    steps = ordered_buckets["fix"] + ordered_buckets["clean"] + ordered_buckets["change"]
    return {
        "repair_steps": steps,
        "last_node": "build_repair",
    }


@traceable(name="mentor.respond", run_type="chain")
async def respond(state: MentorState) -> dict[str, Any]:
    """Format diagnosis and numbered repair steps in Devanagari Hindi without LLM."""
    diagnosis = state.get("diagnosis")
    retrieved = state.get("retrieved_jobs") or []
    repair_steps = state.get("repair_steps") or []

    if not diagnosis or not retrieved:
        return {
            "messages": [AIMessage(content=INSUFFICIENT_DATA_TEXT)],
            "has_responded_once": True,
            "last_node": "respond",
        }

    part_names: list[str] = []
    seen_parts: set[str] = set()
    for job in retrieved:
        for part in job.get("parts") or []:
            name = str(part.get("name") or "").strip()
            if name and name.lower() not in seen_parts:
                seen_parts.add(name.lower())
                part_names.append(name)

    steps_lines = (
        "\n".join(f"{idx}. {step}" for idx, step in enumerate(repair_steps, start=1))
        if repair_steps
        else "1. संबंधित पार्ट की जांच करें।"
    )
    parts_str = ", ".join(part_names) if part_names else "कोई अलग पार्ट नहीं"
    case_count = len(retrieved)

    reply = (
        f"{diagnosis}\n"
        f"({case_count} पिछले मामलों में यह पैटर्न मिला।)\n"
        f"यह करो:\n"
        f"{steps_lines}\n"
        f"ज़रूरी पार्ट्स: {parts_str}।"
    )

    return {
        "messages": [AIMessage(content=reply)],
        "has_responded_once": True,
        "last_node": "respond",
    }


def check_done(state: MentorState) -> Literal["listen", "end"]:
    """Determine if a post-response user message is a follow-up/retry or resolved."""
    messages = state.get("messages") or []
    human_messages = [m for m in messages if isinstance(m, HumanMessage)]
    if not human_messages:
        return "end"

    latest = str(human_messages[-1].content).lower()
    if any(marker in latest for marker in _FOLLOWUP_MARKERS):
        return "listen"
    return "end"


@traceable(name="mentor.resolve", run_type="chain")
async def resolve_session(state: MentorState) -> dict[str, Any]:
    """Send polite Devanagari closing when technician indicates issue is resolved."""
    _ = state
    return {
        "messages": [AIMessage(content=MENTOR_RESOLVED_TEXT)],
        "last_node": "resolve",
    }
