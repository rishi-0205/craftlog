"""Seed script that inserts the 15 sample jobs with embeddings into Supabase."""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

# Ensure backend/ is on sys.path when run as `python scripts/seed_db.py`
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.client import get_supabase_client  # noqa: E402
from app.knowledge.embeddings import embed_job  # noqa: E402
from app.schemas.job import JobCard  # noqa: E402
from tests.fixtures.sample_jobs import SAMPLE_JOBS  # noqa: E402


async def seed_database() -> int:
    """Compute embeddings and idempotently seed all 15 sample jobs into Supabase.

    Returns the number of newly inserted job records.
    """
    load_dotenv(BACKEND_DIR / ".env")
    client = await get_supabase_client()

    existing_resp = await client.table("jobs").select("vehicle_number,symptom").execute()
    existing_keys = {
        (row.get("vehicle_number"), row.get("symptom"))
        for row in (existing_resp.data or [])
    }

    inserted = 0
    for item in SAMPLE_JOBS:
        key = (item.get("vehicle_number"), item.get("symptom"))
        if key in existing_keys:
            print(f"Skipping existing job: {item['vehicle_model']} ({item['vehicle_number']})")
            continue

        card = JobCard.model_validate(item)
        embedding = await embed_job(card)

        payload = {
            "vehicle_number": card.vehicle_number,
            "vehicle_model": card.vehicle_model,
            "symptom": card.symptom,
            "diagnosis": card.diagnosis,
            "actions": [a.model_dump() for a in card.actions],
            "parts": [p.model_dump() for p in card.parts],
            "labour_charge": card.labour_charge,
            "total_amount": card.total_amount,
            "raw_transcript": item.get("raw_transcript"),
            "language": item.get("language", "hinglish"),
            "embedding": embedding,
        }
        await client.table("jobs").insert(payload).execute()
        inserted += 1
        print(f"Seeded [{inserted}]: {card.vehicle_model} — {card.diagnosis}")

    print(f"Done. Inserted {inserted} new jobs (total fixtures: {len(SAMPLE_JOBS)}).")
    return inserted


if __name__ == "__main__":
    asyncio.run(seed_database())
