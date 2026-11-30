"""Application configuration loaded via pydantic-settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for Craftlog backend services."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: str = "development"

    # STT
    stt_provider: Literal["groq", "sarvam"] = "groq"
    groq_api_key: str = ""
    sarvam_api_key: str = ""

    # LLM / Modal
    llm_provider: Literal["modal", "groq"] = "modal"
    llm_model: str = "sarvamai/sarvam-30b-fp8"
    groq_llm_model: str = "llama-3.3-70b-versatile"
    modal_token_id: str = ""
    modal_token_secret: str = ""
    modal_llm_endpoint: str = ""
    modal_embedding_endpoint: str = ""
    modal_api_key: str = ""

    # Supabase
    supabase_url: str = ""
    supabase_key: str = ""

    # Embeddings
    embedding_model: str = "Alibaba-NLP/gte-Qwen2-1.5B-instruct"
    embedding_dim: int = 1536

    # Mentor retrieval thresholds (calibrated for gte-Qwen2-1.5B-instruct cosine scores)
    mentor_min_similarity: float = 0.30
    mentor_retry_similarity: float = 0.20

    # CORS
    allowed_origins: str = "http://localhost:3000,https://the-craftlog.vercel.app"

    # LangSmith
    langsmith_api_key: str = ""
    langsmith_project: str = "craftlog-dev"
    langchain_tracing_v2: bool = True

    @property
    def cors_origins(self) -> list[str]:
        """Parse comma-separated CORS origins, preserving localhost in development."""
        origins = [
            origin.strip().rstrip("/")
            for origin in self.allowed_origins.split(",")
            if origin.strip().rstrip("/")
        ]
        if self.environment == "development" and "http://localhost:3000" not in origins:
            origins.insert(0, "http://localhost:3000")
        return origins or ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
