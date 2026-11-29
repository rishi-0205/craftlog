"""Pydantic v2 schemas for pgvector semantic search results."""

from pydantic import BaseModel, Field

from app.schemas.job import Action, Part


class SearchResult(BaseModel):
    """Single matched past job returned from vector retrieval."""

    id: str
    vehicle_model: str | None = None
    symptom: str
    diagnosis: str
    actions: list[Action] = Field(default_factory=list)
    parts: list[Part] = Field(default_factory=list)
    labour_charge: float | None = None
    total_amount: float | None = None
    similarity_score: float = Field(ge=-1.0, le=1.0)
