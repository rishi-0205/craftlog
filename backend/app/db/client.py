"""Async Supabase client singleton."""

import asyncio

from supabase import AsyncClient, acreate_client

from app.config import Settings, get_settings

_supabase_client: AsyncClient | None = None
_client_lock = asyncio.Lock()


async def get_supabase_client(settings: Settings | None = None) -> AsyncClient:
    """Return the initialized async Supabase client singleton."""
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    async with _client_lock:
        if _supabase_client is not None:
            return _supabase_client

        cfg = settings or get_settings()
        if not cfg.supabase_url or not cfg.supabase_key:
            raise ValueError("SUPABASE_URL and SUPABASE_KEY must be configured")

        _supabase_client = await acreate_client(cfg.supabase_url, cfg.supabase_key)
        return _supabase_client


def reset_supabase_client() -> None:
    """Reset the cached Supabase client singleton (primarily for tests)."""
    global _supabase_client
    _supabase_client = None
