"""pgvector cosine similarity retrieval via Supabase match_jobs RPC."""

from typing import Any

from supabase import AsyncClient

from app.db.client import get_supabase_client
from app.dependencies import RetrievalError
from app.knowledge.embeddings import embed_text
from app.schemas.search import SearchResult


_QUERY_INSTRUCTION = (
    "Instruct: Given a two-wheeler service symptom or vehicle problem, "
    "retrieve relevant past repair jobs.\nQuery: "
)


async def search(
    query: str,
    top_k: int = 5,
    supabase_client: AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """Embed query string and run pgvector cosine similarity search in Supabase."""
    cleaned = query.strip()
    if not cleaned:
        return []

    try:
        query_embedding = await embed_text(f"{_QUERY_INSTRUCTION}{cleaned}")
        client = supabase_client or await get_supabase_client()
        response = await client.rpc(
            "match_jobs",
            {
                "query_embedding": query_embedding,
                "match_count": top_k,
            },
        ).execute()

        results: list[dict[str, Any]] = []
        for row in response.data or []:
            parsed = SearchResult(
                id=str(row["id"]),
                vehicle_model=row.get("vehicle_model"),
                symptom=row["symptom"],
                diagnosis=row["diagnosis"],
                actions=row.get("actions") or [],
                parts=row.get("parts") or [],
                labour_charge=row.get("labour_charge"),
                total_amount=row.get("total_amount"),
                similarity_score=float(row.get("similarity_score", 0.0)),
            )
            results.append(parsed.model_dump())
        return results
    except RetrievalError:
        raise
    except Exception as exc:
        raise RetrievalError(f"Semantic job retrieval failed: {exc}") from exc
