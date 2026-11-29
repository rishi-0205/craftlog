-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Jobs table
CREATE TABLE IF NOT EXISTS jobs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_number  TEXT,
    vehicle_model   TEXT,
    symptom         TEXT NOT NULL,
    diagnosis       TEXT NOT NULL,
    actions         JSONB NOT NULL DEFAULT '[]',
    parts           JSONB NOT NULL DEFAULT '[]',
    labour_charge   NUMERIC,
    total_amount    NUMERIC,
    raw_transcript  TEXT,
    language        TEXT DEFAULT 'hinglish',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    embedding       VECTOR(1536)
);

-- Semantic search index (HNSW works accurately even on small 15-row seed datasets)
CREATE INDEX IF NOT EXISTS jobs_embedding_idx
    ON jobs USING hnsw (embedding vector_cosine_ops);

-- Cosine similarity RPC for supabase-py AsyncClient
CREATE OR REPLACE FUNCTION match_jobs(
    query_embedding VECTOR(1536),
    match_count INT DEFAULT 5
)
RETURNS TABLE (
    id UUID,
    vehicle_number TEXT,
    vehicle_model TEXT,
    symptom TEXT,
    diagnosis TEXT,
    actions JSONB,
    parts JSONB,
    labour_charge NUMERIC,
    total_amount NUMERIC,
    raw_transcript TEXT,
    language TEXT,
    created_at TIMESTAMPTZ,
    similarity_score FLOAT
)
LANGUAGE sql STABLE
AS $$
    SELECT
        j.id,
        j.vehicle_number,
        j.vehicle_model,
        j.symptom,
        j.diagnosis,
        j.actions,
        j.parts,
        j.labour_charge,
        j.total_amount,
        j.raw_transcript,
        j.language,
        j.created_at,
        1 - (j.embedding <=> query_embedding) AS similarity_score
    FROM jobs j
    WHERE j.embedding IS NOT NULL
    ORDER BY j.embedding <=> query_embedding
    LIMIT match_count;
$$;
