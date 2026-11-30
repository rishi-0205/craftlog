"""LangGraph node functions for the Scribe job-logging agent."""

import json
import logging
import re
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langsmith import traceable

from app.agents.scribe.prompts import (
    ASK_CORRECT_TEXT,
    EXTRACTION_SYSTEM_PROMPT,
    FOLLOWUP_QUESTIONS,
    GREETING_TEXT,
    REQUIRED_FIELDS,
    SAVED_CONFIRMATION_TEXT,
)
from app.agents.scribe.state import ScribeState
from app.dependencies import (
    ExtractionError,
    get_chat_model,
    invoke_json_with_retry,
    strip_json_fences,
)
from app.knowledge.store import save_job
from app.schemas.job import Action, JobCard, Part
from app.utils.parts_dict import normalize_part_name

logger = logging.getLogger("craftlog.scribe")

_VALID_ACTION_TYPES = {"change", "fix", "clean"}
_VALID_UNITS = {"piece", "ml", "litre", "set"}
_MAX_FIELD_ASKS = 2
_PART_QUALIFIER_TOKENS = {"new", "old", "naya", "purana", "front", "rear", "left", "right"}
_BARE_AMOUNT_PATTERN = re.compile(
    r"^\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*(?:rupees?|rs\.?|रुपये|रुपे|रुपए|का|के|की)?\s*[।.?]*\s*$",
    flags=re.IGNORECASE,
)

_AFFIRMATIVE_TOKENS = {
    "haan",
    "ha",
    "han",
    "ji",
    "yes",
    "ok",
    "okay",
    "sahi",
    "sahi hai",
    "theek hai",
    "thik hai",
    "kar do",
    "save",
    "save kar do",
    "confirm",
    "हाँ",
    "हां",
    "जी",
    "जी हाँ",
    "जी हां",
    "सही",
    "सही है",
    "ठीक",
    "ठीक है",
    "बिल्कुल सही",
    "एकदम सही",
    "कर दो",
    "सेव कर दो",
}

_NEGATIVE_ONLY_TOKENS = {
    "nahi",
    "nhi",
    "na",
    "no",
    "galat",
    "galat hai",
    "change",
    "badalna hai",
    "नहीं",
    "ना",
    "गलत",
    "गलत है",
    "बदलना है",
}


def classify_confirmation_utterance(text: str) -> Literal["confirm", "reject", "correct"]:
    """Classify a spoken/typed utterance received while Scribe is awaiting confirmation."""
    cleaned = re.sub(r"[।.!?,\s]+", " ", text.lower()).strip()
    cleaned = cleaned.replace("हैं", "है").replace("हाँ", "हां")
    if not cleaned:
        return "reject"
    if cleaned in _AFFIRMATIVE_TOKENS:
        return "confirm"
    if cleaned in _NEGATIVE_ONLY_TOKENS:
        return "reject"
    if any(
        cleaned.startswith(prefix)
        for prefix in ("haan ", "ha ", "yes ", "ok ", "ji ", "sahi hai", "हां ", "जी ")
    ) and not any(neg in cleaned for neg in ("nahi", "nhi", "galat", "नहीं", "गलत", "change")):
        return "confirm"
    return "correct"


def _compute_missing_fields(job_card: dict[str, Any], parts_confirmed_empty: bool) -> list[str]:
    """Return missing required field names in canonical ask order."""
    missing: list[str] = []
    for field_name in REQUIRED_FIELDS:
        value = job_card.get(field_name)
        if field_name == "actions":
            if not value:
                missing.append(field_name)
        elif field_name == "parts":
            if not value and not parts_confirmed_empty:
                missing.append(field_name)
            elif (
                isinstance(value, list)
                and value
                and job_card.get("total_amount") is None
                and any(p.get("price") is None for p in value if isinstance(p, dict))
            ):
                missing.append("part_price")
        elif field_name == "labour_charge":
            if value is None:
                missing.append(field_name)
        else:
            if not value or (isinstance(value, str) and not value.strip()):
                missing.append(field_name)
    return missing


def _sanitize_actions(raw_actions: Any) -> list[dict[str, str]]:
    """Validate, coerce, and deduplicate extracted action entries."""
    if not isinstance(raw_actions, list):
        return []
    cleaned: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in raw_actions:
        if not isinstance(item, dict):
            continue
        action_type = str(item.get("type", "fix")).lower().strip()
        if action_type not in _VALID_ACTION_TYPES:
            action_type = "fix"
        desc = str(item.get("description", "")).strip()
        key = (action_type, desc.lower())
        if desc and key not in seen:
            seen.add(key)
            cleaned.append(Action(type=action_type, description=desc).model_dump())  # type: ignore[arg-type]
    return cleaned


def _sanitize_parts(raw_parts: Any) -> list[dict[str, Any]]:
    """Validate, normalize names, and coerce extracted part entries."""
    if not isinstance(raw_parts, list):
        return []
    cleaned: list[dict[str, Any]] = []
    for item in raw_parts:
        if not isinstance(item, dict):
            continue
        raw_name = str(item.get("name", "")).strip()
        if not raw_name:
            continue
        unit = str(item.get("unit", "piece")).lower().strip()
        if unit not in _VALID_UNITS:
            unit = "piece"
        qty_raw = item.get("quantity", 1)
        try:
            qty = float(qty_raw) if qty_raw is not None else 1.0
        except (TypeError, ValueError):
            qty = 1.0
        if qty <= 0:
            qty = 1.0
        price_raw = item.get("price")
        price: float | None = None
        if price_raw is not None:
            try:
                price_val = float(price_raw)
                if price_val >= 0:
                    price = price_val
            except (TypeError, ValueError):
                price = None
        part = Part(
            name=normalize_part_name(raw_name),
            quantity=qty,
            unit=unit,  # type: ignore[arg-type]
            price=price,
        )
        cleaned.append(part.model_dump())
    return cleaned


def _core_part_tokens(name: str) -> set[str]:
    """Extract significant lowercase alphanumeric tokens from a part name."""
    tokens = set(re.findall(r"[a-z0-9]+", normalize_part_name(name).lower()))
    core = tokens - _PART_QUALIFIER_TOKENS
    return core or tokens


def _find_matching_part_idx(merged: list[dict[str, Any]], incoming_name: str) -> int | None:
    """Match an incoming part by exact lowercase name, or token subset against unpriced parts."""
    key = incoming_name.strip().lower()
    for idx, existing_part in enumerate(merged):
        if str(existing_part.get("name", "")).strip().lower() == key:
            return idx

    in_tokens = _core_part_tokens(incoming_name)
    if not in_tokens:
        return None
    for idx, existing_part in enumerate(merged):
        if existing_part.get("price") is not None:
            continue
        ex_tokens = _core_part_tokens(str(existing_part.get("name", "")))
        if ex_tokens and (in_tokens <= ex_tokens or ex_tokens <= in_tokens):
            return idx
    return None


def _extract_bare_amount(text: str) -> float | None:
    """Parse a standalone rupee amount (e.g. '220 रुपे', '222 rupees') from a concise reply."""
    match = _BARE_AMOUNT_PATTERN.match(text or "")
    if not match:
        return None
    value = float(match.group(1))
    return value if value >= 0 else None


def _recompute_total_amount(card: dict[str, Any]) -> None:
    """Recompute total_amount from priced parts + labour_charge when all parts are priced."""
    parts = card.get("parts") or []
    labour = card.get("labour_charge")
    if labour is None:
        return
    if all(p.get("price") is not None for p in parts):
        parts_sum = sum(float(p["quantity"]) * float(p["price"]) for p in parts)
        card["total_amount"] = round(parts_sum + float(labour), 2)


def _merge_parts_list(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
    overwrite: bool,
) -> list[dict[str, Any]]:
    """Merge part prices/additions during follow-up turns or replace on overwrite."""
    if overwrite or not existing:
        return incoming
    merged = [dict(p) for p in existing]
    for part in incoming:
        idx = _find_matching_part_idx(merged, str(part.get("name", "")))
        if idx is not None:
            if merged[idx].get("price") is None and part.get("price") is not None:
                merged[idx]["price"] = part["price"]
        else:
            merged.append(part)
    return merged


def _merge_job_card(
    existing: dict[str, Any],
    extracted: dict[str, Any],
    overwrite: bool,
) -> dict[str, Any]:
    """Merge extracted fields into existing job_card respecting overwrite rules."""
    merged = dict(existing) if existing else JobCard().model_dump()

    for scalar in ("vehicle_number", "vehicle_model", "symptom", "diagnosis"):
        new_val = extracted.get(scalar)
        if isinstance(new_val, str):
            new_val = new_val.strip() or None
        if new_val is not None and (overwrite or not merged.get(scalar)):
            merged[scalar] = new_val

    for num_field in ("labour_charge", "total_amount"):
        raw_num = extracted.get(num_field)
        if raw_num is not None:
            try:
                val = float(raw_num)
                if val >= 0 and (overwrite or merged.get(num_field) is None):
                    merged[num_field] = val
            except (TypeError, ValueError):
                pass

    new_actions = _sanitize_actions(extracted.get("actions"))
    if new_actions:
        if overwrite or not merged.get("actions"):
            merged["actions"] = new_actions

    new_parts = _sanitize_parts(extracted.get("parts"))
    parts_cleared = overwrite and not new_parts and extracted.get("parts_none") is True
    parts_updated = False
    if new_parts:
        updated_parts = _merge_parts_list(merged.get("parts") or [], new_parts, overwrite)
        parts_updated = updated_parts != (merged.get("parts") or [])
        merged["parts"] = updated_parts
    elif parts_cleared:
        merged["parts"] = []
        parts_updated = bool(existing.get("parts"))

    raw_not_replaced = extracted.get("not_replaced_parts") or []
    if isinstance(raw_not_replaced, list) and merged.get("parts"):
        drop_keys = {
            k
            for item in raw_not_replaced
            if str(item).strip()
            for k in (str(item).strip().lower(), normalize_part_name(str(item)).lower())
        }
        drop_tokens = [_core_part_tokens(dk) for dk in drop_keys]
        kept_parts = [
            p
            for p in (merged.get("parts") or [])
            if str(p.get("name", "")).strip().lower() not in drop_keys
            and not any(_core_part_tokens(str(p.get("name", ""))) == dt for dt in drop_tokens if dt)
        ]
        if len(kept_parts) != len(merged.get("parts") or []):
            merged["parts"] = kept_parts
            parts_updated = True

    labour_updated = (
        extracted.get("labour_charge") is not None
        and merged.get("labour_charge") != existing.get("labour_charge")
    )
    stale_llm_total = extracted.get("total_amount") in (None, existing.get("total_amount"))

    # Auto-calculate total_amount when absent, or recompute/reset whenever parts or labour change
    parts = merged.get("parts") or []
    all_parts_priced = all(p.get("price") is not None for p in parts)
    if (parts_updated or labour_updated) and not all_parts_priced and stale_llm_total:
        merged["total_amount"] = None
    elif (parts_updated or labour_updated) and all_parts_priced and merged.get("labour_charge") is not None:
        _recompute_total_amount(merged)
    elif merged.get("total_amount") is None:
        _recompute_total_amount(merged)

    return merged


@traceable(name="scribe.greet", run_type="chain")
async def greet(state: ScribeState) -> dict[str, Any]:
    """Return opening Devanagari Hindi greeting without an LLM call."""
    return {
        "messages": [AIMessage(content=GREETING_TEXT)],
        "job_card": state.get("job_card") or JobCard().model_dump(),
        "missing_fields": list(REQUIRED_FIELDS),
        "asked_counts": {},
        "confirmed": False,
        "parts_confirmed_empty": False,
        "awaiting_confirm": False,
        "awaiting_correction": False,
        "saved_job_id": None,
        "pending_action": None,
        "last_node": "greet",
        "turn_count": state.get("turn_count", 0),
    }


@traceable(name="scribe.extract", run_type="chain")
async def extract(
    state: ScribeState,
    llm: BaseChatModel | None = None,
) -> dict[str, Any]:
    """Extract job card fields from the latest HumanMessage and recompute missing fields."""
    messages = state.get("messages") or []
    human_messages = [m for m in messages if isinstance(m, HumanMessage)]
    if not human_messages:
        raise ExtractionError("No user message found for extraction")

    latest_text = str(human_messages[-1].content)
    ai_messages = [m for m in messages[:-1] if isinstance(m, AIMessage)]
    last_question = str(ai_messages[-1].content) if ai_messages else "None"
    recent_lines = [
        f"{'User' if isinstance(m, HumanMessage) else 'Agent'}: {str(m.content).strip()}"
        for m in messages[-6:]
        if str(m.content).strip()
    ]
    recent_context = "\n".join(recent_lines) or "None"

    current_card = state.get("job_card") or JobCard().model_dump()
    user_prompt = (
        f"Recent conversation:\n{recent_context}\n\n"
        f"Previous question asked: {last_question}\n"
        f"Current job card: {json.dumps(current_card, ensure_ascii=False)}\n"
        f"Technician narration: {latest_text}"
    )

    extracted, raw_extract = await invoke_json_with_retry(
        system_prompt=EXTRACTION_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        retry_schema_hint=(
            '{"vehicle_number":null,"vehicle_model":null,"symptom":null,"diagnosis":null,'
            '"actions":[],"parts":[],"not_replaced_parts":[],"parts_none":false,"labour_charge":null,"total_amount":null}'
        ),
        temperature=0.0,
        llm=llm,
        require_json=True,
        log=logger,
        label="scribe.extract",
    )
    if extracted is None:
        raise ExtractionError("LLM returned invalid JSON for job extraction after retry")

    awaiting_correction = bool(state.get("awaiting_correction", False))
    merged_card = _merge_job_card(current_card, extracted, overwrite=awaiting_correction)

    # Fallback: if we just asked for part_price and exactly 1 part still lacks price while user replied with a bare number
    prior_missing = state.get("missing_fields") or []
    if (
        state.get("last_node") == "ask_next"
        and prior_missing
        and prior_missing[0] == "part_price"
        and extracted.get("labour_charge") is None
        and not any(isinstance(p, dict) and p.get("price") is not None for p in (extracted.get("parts") or []))
    ):
        bare_amount = _extract_bare_amount(latest_text)
        if bare_amount is not None:
            card_parts = [dict(p) for p in (merged_card.get("parts") or [])]
            unpriced_idx = [i for i, p in enumerate(card_parts) if p.get("price") is None]
            if len(unpriced_idx) == 1:
                card_parts[unpriced_idx[0]]["price"] = bare_amount
                merged_card["parts"] = card_parts
                _recompute_total_amount(merged_card)

    parts_confirmed_empty = bool(state.get("parts_confirmed_empty", False))
    if extracted.get("parts_none") is True and not merged_card.get("parts"):
        parts_confirmed_empty = True
    elif merged_card.get("parts"):
        parts_confirmed_empty = False

    raw_missing = _compute_missing_fields(merged_card, parts_confirmed_empty)
    asked_counts = {
        field: count
        for field, count in (state.get("asked_counts") or {}).items()
        if field in raw_missing
    }
    missing = [
        field for field in raw_missing if asked_counts.get(field, 0) < _MAX_FIELD_ASKS
    ]
    logger.info(
        "scribe.extract overwrite=%s missing=%s raw=%r",
        awaiting_correction,
        missing,
        raw_extract[:200],
    )
    return {
        "job_card": merged_card,
        "missing_fields": missing,
        "asked_counts": asked_counts,
        "parts_confirmed_empty": parts_confirmed_empty,
        "awaiting_correction": False,
        "awaiting_confirm": False,
        "pending_action": None,
        "last_node": "extract",
        "turn_count": state.get("turn_count", 0) + 1,
    }


def check_complete(state: ScribeState) -> Literal["ask_next", "confirm"]:
    """Route to ask_next when required fields remain missing, else confirm."""
    if state.get("missing_fields"):
        return "ask_next"
    return "confirm"


@traceable(name="scribe.ask_next", run_type="chain")
async def ask_next(
    state: ScribeState,
    llm: BaseChatModel | None = None,
) -> dict[str, Any]:
    """Generate one short Devanagari Hindi follow-up question for the first missing field."""
    missing = state.get("missing_fields") or []
    first_missing = missing[0] if missing else "symptom"
    asked_counts = dict(state.get("asked_counts") or {})
    asked_counts[first_missing] = asked_counts.get(first_missing, 0) + 1

    if first_missing == "part_price":
        parts = (state.get("job_card") or {}).get("parts") or []
        unpriced_names = [
            str(p.get("name", "")).strip()
            for p in parts
            if isinstance(p, dict) and p.get("price") is None and str(p.get("name", "")).strip()
        ]
        if unpriced_names:
            names_str = ", ".join(unpriced_names)
            if asked_counts[first_missing] >= 2:
                question = f"{names_str} की कीमत कितनी थी? अगर नया पार्ट नहीं लगा तो बताओ।"
            else:
                question = f"{names_str} की कीमत कितनी थी?"
        else:
            question = FOLLOWUP_QUESTIONS["part_price"]
    else:
        question = FOLLOWUP_QUESTIONS.get(first_missing)

    if question is None:
        chat_model = llm or get_chat_model(temperature=0.2)
        resp = await chat_model.ainvoke(
            [
                SystemMessage(
                    content=(
                        "Ask one short follow-up question in Hindi (Devanagari script) "
                        f"under 15 words to get the missing field: {first_missing}."
                    )
                ),
                HumanMessage(content="Ask the follow-up question."),
            ]
        )
        question = strip_json_fences(str(resp.content)) or f"कृपया {first_missing} बताएं।"

    return {
        "messages": [AIMessage(content=question)],
        "asked_counts": asked_counts,
        "awaiting_confirm": False,
        "last_node": "ask_next",
    }


@traceable(name="scribe.confirm", run_type="chain")
async def confirm(state: ScribeState) -> dict[str, Any]:
    """Build a plain-language Devanagari Hindi summary of job_card and ask for confirmation."""
    card = state.get("job_card") or {}
    model = card.get("vehicle_model") or "वाहन"
    number = card.get("vehicle_number") or ""
    header = f"ठीक है। {model}" + (f", {number}।" if number else "।")

    symptom = card.get("symptom") or "नहीं बताया"
    diagnosis = card.get("diagnosis") or "नहीं बताया"

    actions = card.get("actions") or []
    actions_str = (
        ", ".join(
            f"{a.get('type', 'fix')} {a.get('description', '')}".strip()
            for a in actions
            if a.get("description")
        )
        or "कोई नहीं"
    )

    parts = card.get("parts") or []
    if parts:
        part_items: list[str] = []
        for p in parts:
            qty = p.get("quantity", 1)
            qty_str = f"{qty:g}" if isinstance(qty, (int, float)) else str(qty)
            part_text = f"{qty_str} {p.get('name', '')}".strip()
            if p.get("price") is not None:
                part_text += f" (₹{p['price']:g})"
            part_items.append(part_text)
        parts_str = ", ".join(part_items)
    else:
        parts_str = "कोई पार्ट नहीं"

    labour = card.get("labour_charge")
    labour_str = f"{labour:g} रुपये" if labour is not None else "नहीं बताया"

    lines = [
        header,
        f"दिक्कत: {symptom}।",
        f"वजह: {diagnosis}।",
        f"काम: {actions_str}।",
        f"पार्ट्स: {parts_str}।",
        f"लेबर चार्ज: {labour_str}।",
    ]
    if card.get("total_amount") is not None:
        lines.append(f"कुल राशि: {card['total_amount']:g} रुपये।")
    lines.append("सही है?")

    summary = "\n".join(lines)
    return {
        "messages": [AIMessage(content=summary)],
        "awaiting_confirm": True,
        "confirmed": False,
        "last_node": "confirm",
    }


@traceable(name="scribe.ask_correct", run_type="chain")
async def ask_correct(state: ScribeState) -> dict[str, Any]:
    """Ask the technician what needs correction when confirmation is rejected."""
    _ = state
    return {
        "messages": [AIMessage(content=ASK_CORRECT_TEXT)],
        "asked_counts": {},
        "confirmed": False,
        "awaiting_confirm": False,
        "awaiting_correction": True,
        "pending_action": None,
        "last_node": "ask_correct",
    }


@traceable(name="scribe.save", run_type="chain")
async def save(state: ScribeState) -> dict[str, Any]:
    """Embed and save the confirmed job card and full conversation transcript to Supabase."""
    messages = state.get("messages") or []
    transcript_lines = [
        f"{'User' if isinstance(m, HumanMessage) else 'Agent'}: {str(m.content).strip()}"
        for m in messages
        if isinstance(m, (HumanMessage, AIMessage)) and str(m.content).strip()
    ]
    raw_transcript = "\n".join(transcript_lines) or None

    job_id = await save_job(state.get("job_card") or {}, raw_transcript=raw_transcript)
    logger.info("scribe.save job_id=%s transcript_turns=%s", job_id, len(transcript_lines))
    return {
        "messages": [AIMessage(content=SAVED_CONFIRMATION_TEXT)],
        "confirmed": True,
        "awaiting_confirm": False,
        "awaiting_correction": False,
        "saved_job_id": job_id,
        "pending_action": None,
        "last_node": "save",
    }
