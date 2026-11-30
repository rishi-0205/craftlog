"""LangGraph node functions for the Mentor iterative diagnostic agent."""

import json
import logging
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
from app.config import get_settings
from app.dependencies import (
    ExtractionError,
    get_chat_model,
    invoke_json_with_retry,
    strip_json_fences,
)
from app.knowledge.retrieval import search
from app.utils.parts_dict import normalize_part_name

logger = logging.getLogger("craftlog.mentor")

_STOPWORDS = {
    "the",
    "and",
    "not",
    "with",
    "for",
    "hai",
    "nahi",
    "nhi",
    "ho",
    "rahi",
    "raha",
    "bhi",
    "mein",
    "theek",
    "vehicle",
    "problem",
}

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


_LISTEN_RESPONSE_FORMAT: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "mentor_listen",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "symptoms": {"type": "array", "items": {"type": "string"}},
                "ruled_out": {"type": "array", "items": {"type": "string"}},
                "failed_previous_diagnosis": {"type": "boolean"},
            },
            "required": ["symptoms", "ruled_out", "failed_previous_diagnosis"],
        },
    },
}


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


def _job_searchable_text(job: dict[str, Any]) -> str:
    """Flatten key job fields into lowercase text for exclusion and lexical re-ranking."""
    model_name = str(job.get("vehicle_model") or "").lower()
    symptom_text = str(job.get("symptom") or "").lower()
    diagnosis_text = str(job.get("diagnosis") or "").lower()
    part_names = [str(p.get("name") or "").lower() for p in (job.get("parts") or [])]
    action_descs = [str(a.get("description") or "").lower() for a in (job.get("actions") or [])]
    return " ".join([model_name, symptom_text, diagnosis_text, *part_names, *action_descs])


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
    searchable = _job_searchable_text(job)

    for term in [*ruled_out, *attempted_diagnoses]:
        norm = normalize_part_name(term).lower()
        raw_lower = term.lower().strip()
        for needle in {raw_lower, norm}:
            if len(needle) >= 3 and (needle in diagnosis_text or needle in searchable):
                return True
    return False


def _rerank_jobs(jobs: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Boost dense retrieval results that share exact model/symptom/part tokens."""
    tokens = {
        tok
        for tok in re.findall(r"[a-z0-9]+", query.lower())
        if len(tok) >= 3 and tok not in _STOPWORDS
    }
    if not tokens:
        return jobs

    def _score(job: dict[str, Any]) -> float:
        base_sim = float(job.get("similarity_score", 0.0))
        haystack = _job_searchable_text(job)
        hits = sum(1 for tok in tokens if tok in haystack)
        return base_sim + 0.07 * min(hits, 5)

    return sorted(jobs, key=_score, reverse=True)


def _get_active_jobs(state: MentorState) -> list[dict[str, Any]]:
    """Return the subset of retrieved_jobs supporting the active diagnosis."""
    retrieved = state.get("retrieved_jobs") or []
    matched_ids = {str(jid) for jid in (state.get("matched_job_ids") or []) if jid}
    if not matched_ids:
        return retrieved
    subset = [job for job in retrieved if str(job.get("id", "")) in matched_ids]
    return subset or retrieved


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
        "matched_job_ids": [],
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

    parsed, _ = await invoke_json_with_retry(
        system_prompt=prompt,
        user_prompt=latest_text,
        retry_schema_hint='{"symptoms": [...], "ruled_out": [...], "failed_previous_diagnosis": false}',
        temperature=0.1,
        llm=llm,
        response_format=_LISTEN_RESPONSE_FORMAT,
        require_json=True,
        log=logger,
        label="mentor.listen",
    )
    if parsed is None:
        raise ExtractionError("Mentor listen node failed to parse JSON after retry")

    new_symptoms = [str(s) for s in (parsed.get("symptoms") or []) if str(s).strip()]
    new_ruled_out = [str(r) for r in (parsed.get("ruled_out") or []) if str(r).strip()]
    failed_prev = bool(parsed.get("failed_previous_diagnosis", False))

    symptoms = _merge_unique(state.get("symptoms") or [], new_symptoms)
    ruled_out = _merge_unique(state.get("ruled_out") or [], new_ruled_out)
    attempted = list(state.get("attempted_diagnoses") or [])
    excluded_ids = list(state.get("excluded_job_ids") or [])
    matched_ids = list(state.get("matched_job_ids") or [])
    diagnosis = current_diagnosis
    repair_steps = list(state.get("repair_steps") or [])

    if failed_prev and current_diagnosis:
        ruled_out = _merge_unique(ruled_out, [current_diagnosis])
        attempted = _merge_unique(attempted, [current_diagnosis])
        if matched_ids:
            excluded_ids = _merge_unique(excluded_ids, matched_ids)
        else:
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
        matched_ids = []

    has_diagnostic_signal = bool(new_symptoms or new_ruled_out or failed_prev)
    next_turn = state.get("turn_count", 0) + (1 if has_diagnostic_signal else 0)
    logger.info(
        "mentor.listen turn=%s symptoms=%s ruled_out=%s failed_prev=%s",
        next_turn,
        symptoms,
        ruled_out,
        failed_prev,
    )

    return {
        "symptoms": symptoms,
        "ruled_out": ruled_out,
        "attempted_diagnoses": attempted,
        "excluded_job_ids": excluded_ids,
        "matched_job_ids": matched_ids,
        "diagnosis": diagnosis,
        "repair_steps": repair_steps,
        "pending_action": None,
        "last_node": "listen",
        "turn_count": next_turn,
    }


@traceable(name="mentor.retrieve", run_type="chain")
async def retrieve(state: MentorState) -> dict[str, Any]:
    """Run pgvector semantic search, exclude ruled-out causes, and lexically re-rank."""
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
    ]
    reranked = _rerank_jobs(filtered, query)[:5]

    logger.info(
        "mentor.retrieve query=%r top=%s",
        query,
        [(j.get("diagnosis"), round(float(j.get("similarity_score", 0.0)), 4)) for j in reranked],
    )

    return {
        "retrieved_jobs": reranked,
        "last_node": "retrieve",
    }


def enough_to_act(state: MentorState) -> Literal["ask_clarify", "diagnose", "respond"]:
    """Decide whether to clarify, diagnose from remaining jobs, or return fallback."""
    cfg = get_settings()
    retrieved = state.get("retrieved_jobs") or []
    attempted = state.get("attempted_diagnoses") or []
    turn_count = state.get("turn_count", 0)
    top_similarity = float(retrieved[0].get("similarity_score", 0.0)) if retrieved else 0.0

    if not attempted:
        if len(retrieved) >= 2 and top_similarity >= cfg.mentor_min_similarity and turn_count >= 2:
            decision: Literal["ask_clarify", "diagnose", "respond"] = "diagnose"
        elif turn_count >= 4:
            decision = "respond"
        else:
            decision = "ask_clarify"
    elif len(retrieved) >= 1 and top_similarity >= cfg.mentor_retry_similarity:
        decision = "diagnose"
    else:
        decision = "respond"

    logger.info(
        "mentor.enough_to_act decision=%s turn=%s jobs=%s top_sim=%.4f attempted=%s",
        decision,
        turn_count,
        len(retrieved),
        top_similarity,
        len(attempted),
    )
    return decision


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
        response = await chat_model.ainvoke(
            [
                SystemMessage(content=prompt),
                HumanMessage(content="Ask one short clarifying question in Hindi."),
            ]
        )
        raw_q = strip_json_fences(str(response.content))
        cleaned_q = re.sub(r"[।.?\s]+$", "", raw_q)
        question = (cleaned_q or "गाड़ी में क्या दिक्कत आ रही है") + "?"

    return {
        "messages": [AIMessage(content=question)],
        "last_node": "ask_clarify",
    }


def _parse_diagnose_output(
    raw: str,
    retrieved: list[dict[str, Any]],
) -> tuple[str | None, list[str]]:
    """Parse structured JSON diagnosis output with graceful fallback to plain prose."""
    valid_ids = {str(j["id"]): j for j in retrieved if j.get("id") is not None}
    stripped = strip_json_fences(raw)

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            if parsed.get("insufficient_data"):
                return None, []
            diag_text = str(parsed.get("diagnosis_hindi") or "").strip()
            if (
                not diag_text
                or "paryapt data nahi" in diag_text.lower()
                or "पर्याप्त डेटा नहीं" in diag_text
            ):
                return None, []
            raw_ids = [str(jid) for jid in (parsed.get("matching_job_ids") or [])]
            matched_ids = [jid for jid in raw_ids if jid in valid_ids]
            if not matched_ids and retrieved:
                diag_tokens = {tok for tok in re.findall(r"[a-z0-9]+", diag_text.lower()) if len(tok) >= 3}
                scored_matches = [
                    (sum(1 for tok in diag_tokens if tok in _job_searchable_text(j)), str(j["id"]))
                    for j in retrieved
                    if j.get("id") is not None
                ]
                scored_matches.sort(reverse=True)
                if scored_matches and scored_matches[0][0] > 0:
                    matched_ids = [scored_matches[0][1]]
                elif retrieved[0].get("id") is not None:
                    matched_ids = [str(retrieved[0]["id"])]
            return diag_text, matched_ids
    except Exception:
        pass

    if stripped.startswith("{"):
        if re.search(r'"insufficient_data"\s*:\s*true', stripped, flags=re.IGNORECASE):
            return None, []
        diag_match = re.search(r'"diagnosis_hindi"\s*:\s*"((?:[^"\\]|\\.)*)"', stripped)
        if not diag_match:
            return None, []
        diag_text = diag_match.group(1).replace('\\"', '"').strip()
        if (
            not diag_text
            or "paryapt data nahi" in diag_text.lower()
            or "पर्याप्त डेटा नहीं" in diag_text
        ):
            return None, []
        matched_ids = [jid for jid in valid_ids if jid in stripped]
        if not matched_ids and retrieved and retrieved[0].get("id") is not None:
            matched_ids = [str(retrieved[0]["id"])]
        return diag_text, matched_ids

    plain = stripped
    if (
        not plain
        or "paryapt data nahi" in plain.lower()
        or "पर्याप्त डेटा नहीं" in plain
    ):
        return None, []
    if not retrieved:
        return plain, []
    primary_diag = str(retrieved[0].get("diagnosis") or "").lower().strip()
    cluster_ids = [
        str(j["id"])
        for j in retrieved
        if j.get("id") is not None
        and (
            j is retrieved[0]
            or (primary_diag and str(j.get("diagnosis") or "").lower().strip() in primary_diag)
            or (primary_diag and primary_diag in str(j.get("diagnosis") or "").lower().strip())
        )
    ]
    return plain, cluster_ids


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
            "matched_job_ids": [],
            "last_node": "diagnose",
        }

    symptoms = state.get("symptoms") or []
    ruled_out = _merge_unique(
        state.get("ruled_out") or [],
        state.get("attempted_diagnoses") or [],
    )

    prompt = DIAGNOSE_SYSTEM_PROMPT.format(
        retrieved_jobs=json.dumps(retrieved, ensure_ascii=False),
        symptoms=", ".join(symptoms) or "None",
        ruled_out=", ".join(ruled_out) or "None",
    )
    _, raw_output = await invoke_json_with_retry(
        system_prompt=prompt,
        user_prompt="Diagnose the issue strictly from Past jobs and return JSON.",
        retry_schema_hint='{"diagnosis_hindi":"...","matching_job_ids":[],"insufficient_data":false}',
        temperature=0.1,
        llm=llm,
        use_json_mode=False,
        require_json=False,
        log=logger,
        label="mentor.diagnose",
    )
    diagnosis_text, matched_ids = _parse_diagnose_output(raw_output, retrieved)

    logger.info(
        "mentor.diagnose matched_ids=%s raw=%r",
        matched_ids,
        raw_output[:200],
    )

    if diagnosis_text is None:
        return {
            "diagnosis": None,
            "matched_job_ids": [],
            "last_node": "diagnose",
        }

    matched_diag_labels = [
        str(j.get("diagnosis") or "")
        for j in retrieved
        if str(j.get("id", "")) in set(matched_ids)
    ]
    attempted = _merge_unique(
        state.get("attempted_diagnoses") or [],
        [diagnosis_text, *matched_diag_labels],
    )
    return {
        "diagnosis": diagnosis_text,
        "matched_job_ids": matched_ids,
        "attempted_diagnoses": attempted,
        "last_node": "diagnose",
    }


@traceable(name="mentor.build_repair", run_type="chain")
async def build_repair(state: MentorState) -> dict[str, Any]:
    """Extract ordered repair steps purely from matching supporting jobs (no LLM call)."""
    if not state.get("diagnosis"):
        return {"repair_steps": [], "last_node": "build_repair"}

    active_jobs = _get_active_jobs(state)
    ordered_buckets: dict[str, list[str]] = {"fix": [], "clean": [], "change": []}
    seen: set[str] = set()

    for job in active_jobs:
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
    active_jobs = _get_active_jobs(state)
    repair_steps = state.get("repair_steps") or []

    if not diagnosis or not active_jobs:
        return {
            "messages": [AIMessage(content=INSUFFICIENT_DATA_TEXT)],
            "has_responded_once": True,
            "last_node": "respond",
        }

    part_names: list[str] = []
    seen_parts: set[str] = set()
    for job in active_jobs:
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
    case_count = len(active_jobs)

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
