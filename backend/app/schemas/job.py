"""Pydantic v2 schemas for structured two-wheeler job cards."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class Action(BaseModel):
    """Single repair action performed during a service job."""

    type: Literal["change", "fix", "clean"]
    description: str


class Part(BaseModel):
    """Part consumed or replaced during a service job."""

    name: str
    quantity: float = Field(gt=0)
    unit: Literal["piece", "ml", "litre", "set"] = "piece"
    price: float | None = Field(default=None, ge=0)


class JobCard(BaseModel):
    """Structured job card extracted by Scribe and displayed in UI."""

    vehicle_number: str | None = None
    vehicle_model: str | None = None
    symptom: str | None = None
    diagnosis: str | None = None
    actions: list[Action] = Field(default_factory=list)
    parts: list[Part] = Field(default_factory=list)
    labour_charge: float | None = Field(default=None, ge=0)
    total_amount: float | None = Field(default=None, ge=0)


class SavedJob(JobCard):
    """Persisted job card record returned from Supabase."""

    id: UUID
    raw_transcript: str | None = None
    language: str = "hinglish"
    created_at: str
