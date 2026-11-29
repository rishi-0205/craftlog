"""Pydantic v2 models representing raw Supabase database rows."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class JobRow(BaseModel):
    """Schema matching a row in the `jobs` Postgres table."""

    id: UUID
    vehicle_number: str | None = None
    vehicle_model: str | None = None
    symptom: str
    diagnosis: str
    actions: list[dict[str, Any]] = Field(default_factory=list)
    parts: list[dict[str, Any]] = Field(default_factory=list)
    labour_charge: float | None = None
    total_amount: float | None = None
    raw_transcript: str | None = None
    language: str = "hinglish"
    created_at: datetime | str
    embedding: list[float] | None = None
