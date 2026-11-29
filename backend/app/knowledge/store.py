"""Persistence helpers for storing and fetching job cards in Supabase."""

from typing import Any

from supabase import AsyncClient

from app.db.client import get_supabase_client
from app.dependencies import SaveError
from app.knowledge.embeddings import embed_job
from app.schemas.job import JobCard, Part
from app.utils.parts_dict import normalize_part_name


def _compute_total_if_complete(card: JobCard) -> float | None:
    """Compute total_amount when explicitly absent and all price inputs are known."""
    if card.total_amount is not None:
        return card.total_amount
    if card.labour_charge is None:
        return None
    if any(part.price is None for part in card.parts):
        return None
    parts_total = sum(part.quantity * (part.price or 0.0) for part in card.parts)
    return round(parts_total + card.labour_charge, 2)


async def save_job(
    job_card: dict[str, Any] | JobCard,
    raw_transcript: str | None = None,
    language: str = "hinglish",
    supabase_client: AsyncClient | None = None,
) -> str:
    """Validate a job card, embed it, insert into Supabase, and return the job id."""
    try:
        card = (
            job_card
            if isinstance(job_card, JobCard)
            else JobCard.model_validate(job_card)
        )
        if not card.symptom or not card.diagnosis:
            raise ValueError("symptom and diagnosis are required before saving")

        normalized_parts = [
            Part(
                name=normalize_part_name(part.name),
                quantity=part.quantity,
                unit=part.unit,
                price=part.price,
            )
            for part in card.parts
        ]
        card = card.model_copy(
            update={
                "parts": normalized_parts,
                "total_amount": _compute_total_if_complete(card),
            }
        )

        embedding = await embed_job(card)
        client = supabase_client or await get_supabase_client()

        row_payload = {
            "vehicle_number": card.vehicle_number,
            "vehicle_model": card.vehicle_model,
            "symptom": card.symptom,
            "diagnosis": card.diagnosis,
            "actions": [action.model_dump() for action in card.actions],
            "parts": [part.model_dump() for part in card.parts],
            "labour_charge": card.labour_charge,
            "total_amount": card.total_amount,
            "raw_transcript": raw_transcript,
            "language": language,
            "embedding": embedding,
        }
        response = await client.table("jobs").insert(row_payload).execute()
        if not response.data:
            raise SaveError("Supabase insert returned no data")
        return str(response.data[0]["id"])
    except SaveError:
        raise
    except Exception as exc:
        raise SaveError(f"Failed to save job card: {exc}") from exc


async def get_job(
    job_id: str,
    supabase_client: AsyncClient | None = None,
) -> dict[str, Any]:
    """Fetch a single job record by UUID from Supabase."""
    try:
        client = supabase_client or await get_supabase_client()
        response = await (
            client.table("jobs")
            .select(
                "id,vehicle_number,vehicle_model,symptom,diagnosis,"
                "actions,parts,labour_charge,total_amount,raw_transcript,language,created_at"
            )
            .eq("id", job_id)
            .single()
            .execute()
        )
        if not response.data:
            raise SaveError(f"Job not found: {job_id}")
        return dict(response.data)
    except SaveError:
        raise
    except Exception as exc:
        raise SaveError(f"Failed to fetch job {job_id}: {exc}") from exc
