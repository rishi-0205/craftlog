"""Tests for parts normalization, embeddings, storage, and semantic retrieval."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.dependencies import RetrievalError, SaveError
from app.knowledge import retrieval, store
from app.knowledge.embeddings import embed_job, embed_text
from app.schemas.job import Action, JobCard, Part
from app.utils.parts_dict import normalize_part_name, normalize_transcript


def test_normalize_part_name_and_transcript() -> None:
    """Colloquial part names and transcript mentions normalize cleanly."""
    assert normalize_part_name("plug") == "Spark Plug"
    assert normalize_part_name("kaarbo") == "Carburetor"
    assert normalize_part_name("throttle cable") == "Accelerator Cable"
    assert normalize_part_name("custom gasket") == "Custom Gasket"

    text = "Activa ka spark plug aur kaarbo saaf kiya, petcock bhi badla"
    normalized = normalize_transcript(text)
    assert "Spark Plug" in normalized
    assert "Carburetor" in normalized
    assert "Fuel Valve" in normalized


def test_embed_text_and_embed_job(monkeypatch: pytest.MonkeyPatch) -> None:
    """embed_text and embed_job return 1536-dim vectors from the OpenAI-compatible client."""
    fake_vector = [0.01] * 1536
    mock_client = MagicMock()
    mock_client.embeddings.create = AsyncMock(
        return_value=SimpleNamespace(data=[SimpleNamespace(embedding=fake_vector)])
    )
    monkeypatch.setenv("EMBEDDING_DIM", "1536")

    vec = asyncio.run(embed_text("start nahi ho raha", client=mock_client))
    assert len(vec) == 1536

    card = JobCard(
        vehicle_model="Honda Activa 6G",
        symptom="Won't start",
        diagnosis="Dead spark plug",
        actions=[Action(type="change", description="Replaced spark plug")],
        parts=[Part(name="Spark Plug", quantity=1, unit="piece", price=180.0)],
        labour_charge=150.0,
    )
    job_vec = asyncio.run(embed_job(card, client=mock_client))
    assert len(job_vec) == 1536
    call_kwargs = mock_client.embeddings.create.call_args.kwargs
    assert "Won't start" in call_kwargs["input"]
    assert "Spark Plug" in call_kwargs["input"]


def test_save_job_normalizes_parts_and_computes_total(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """save_job validates, normalizes part names, computes total, and inserts to Supabase."""
    monkeypatch.setattr(store, "embed_job", AsyncMock(return_value=[0.1] * 1536))

    insert_chain = MagicMock()
    insert_chain.execute = AsyncMock(return_value=SimpleNamespace(data=[{"id": "job-uuid-1"}]))
    table_mock = MagicMock()
    table_mock.insert.return_value = insert_chain
    supabase_mock = MagicMock()
    supabase_mock.table.return_value = table_mock

    card = {
        "vehicle_number": "UP32AB1234",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Start nahi ho raha",
        "diagnosis": "Dead spark plug",
        "actions": [{"type": "change", "description": "Replaced spark plug"}],
        "parts": [{"name": "plug", "quantity": 1, "unit": "piece", "price": 180.0}],
        "labour_charge": 150.0,
    }
    job_id = asyncio.run(save_job_call := store.save_job(card, "raw", supabase_client=supabase_mock))
    assert job_id == "job-uuid-1"
    inserted_row = table_mock.insert.call_args.args[0]
    assert inserted_row["parts"][0]["name"] == "Spark Plug"
    assert inserted_row["total_amount"] == 330.0


def test_save_job_raises_save_error_on_missing_required() -> None:
    """save_job raises typed SaveError when symptom or diagnosis is missing."""
    with pytest.raises(SaveError):
        asyncio.run(store.save_job({"vehicle_model": "Activa"}, "raw"))


def test_retrieval_search_start_nahi_ho_raha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """search('start nahi ho raha') returns >= 2 matching jobs with similarity scores."""
    monkeypatch.setattr(retrieval, "embed_text", AsyncMock(return_value=[0.2] * 1536))

    rpc_chain = MagicMock()
    rpc_chain.execute = AsyncMock(
        return_value=SimpleNamespace(
            data=[
                {
                    "id": "11111111-1111-1111-1111-111111111111",
                    "vehicle_model": "Honda Activa 6G",
                    "symptom": "Vehicle won't start with self or kick",
                    "diagnosis": "Dead spark plug with carbon deposit",
                    "actions": [{"type": "change", "description": "Replaced dead spark plug"}],
                    "parts": [{"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 180.0}],
                    "labour_charge": 150.0,
                    "total_amount": 330.0,
                    "similarity_score": 0.91,
                },
                {
                    "id": "22222222-2222-2222-2222-222222222222",
                    "vehicle_model": "Honda Activa 6G",
                    "symptom": "Vehicle won't start and engine stalls on throttle",
                    "diagnosis": "Choked air filter blocking air intake",
                    "actions": [{"type": "change", "description": "Replaced choked air filter"}],
                    "parts": [{"name": "Air Filter", "quantity": 1, "unit": "piece", "price": 220.0}],
                    "labour_charge": 120.0,
                    "total_amount": 340.0,
                    "similarity_score": 0.86,
                },
            ]
        )
    )
    supabase_mock = MagicMock()
    supabase_mock.rpc.return_value = rpc_chain

    results = asyncio.run(
        retrieval.search("start nahi ho raha", top_k=5, supabase_client=supabase_mock)
    )
    assert len(results) >= 2
    assert results[0]["similarity_score"] == pytest.approx(0.91)
    assert results[1]["diagnosis"] == "Choked air filter blocking air intake"


def test_retrieval_search_raises_retrieval_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """search wraps unexpected RPC failures in RetrievalError."""
    monkeypatch.setattr(retrieval, "embed_text", AsyncMock(side_effect=RuntimeError("boom")))
    with pytest.raises(RetrievalError):
        asyncio.run(retrieval.search("start nahi ho raha"))
