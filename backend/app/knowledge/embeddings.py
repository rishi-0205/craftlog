"""Embedding generation helpers backed by the Modal OpenAI-compatible server."""

from openai import AsyncOpenAI

from app.config import Settings, get_settings
from app.dependencies import CraftlogError, get_embedding_client
from app.schemas.job import JobCard


class EmbeddingError(CraftlogError):
    """Raised when embedding generation fails or dimension mismatches."""


async def embed_text(
    text: str,
    settings: Settings | None = None,
    client: AsyncOpenAI | None = None,
) -> list[float]:
    """Generate an embedding vector for a single string."""
    cleaned = text.strip()
    if not cleaned:
        raise EmbeddingError("Cannot embed empty text")

    cfg = settings or get_settings()
    try:
        emb_client = client or get_embedding_client(cfg)
        response = await emb_client.embeddings.create(
            model=cfg.embedding_model,
            input=cleaned,
        )
        vector = list(response.data[0].embedding)
    except Exception as exc:
        raise EmbeddingError(f"Embedding request failed: {exc}") from exc

    if len(vector) != cfg.embedding_dim:
        raise EmbeddingError(
            f"Expected embedding dimension {cfg.embedding_dim}, got {len(vector)}"
        )
    return vector


async def embed_job(
    job: JobCard,
    settings: Settings | None = None,
    client: AsyncOpenAI | None = None,
) -> list[float]:
    """Build a composite text representation of a JobCard and embed it."""
    actions_text = ", ".join(f"{a.type} {a.description}" for a in job.actions) or "none"
    parts_text = (
        ", ".join(f"{p.quantity:g} {p.unit} {p.name}" for p in job.parts) or "none"
    )
    composite = (
        f"{job.symptom or ''}. {job.diagnosis or ''}. "
        f"Actions: {actions_text}. Parts: {parts_text}."
    )
    return await embed_text(composite, settings=settings, client=client)
