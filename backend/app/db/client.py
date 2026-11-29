"""Async Supabase client singleton."""

import asyncio

from supabase import AsyncClient, acreate_client

from app.config import Settings, get_settings

_supabase_client: AsyncClient | None = None
_client_loop: asyncio.AbstractEventLoop | None = None
_client_lock = asyncio.Lock()


async def get_supabase_client(settings: Settings | None = None) -> AsyncClient:
    """Return an async Supabase client bound to the active event loop."""
    global _supabase_client, _client_loop
    running_loop = asyncio.get_running_loop()

    if (
        _supabase_client is not None
        and _client_loop is running_loop
        and not running_loop.is_closed()
    ):
        return _supabase_client

    async with _client_lock:
        running_loop = asyncio.get_running_loop()
        if (
            _supabase_client is not None
            and _client_loop is running_loop
            and not running_loop.is_closed()
        ):
            return _supabase_client

        cfg = settings or get_settings()
        if not cfg.supabase_url or not cfg.supabase_key:
            raise ValueError("SUPABASE_URL and SUPABASE_KEY must be configured")

        _supabase_client = await acreate_client(cfg.supabase_url, cfg.supabase_key)
        _client_loop = running_loop
        return _supabase_client


def reset_supabase_client() -> None:
    """Reset the cached Supabase client singleton (primarily for tests)."""
    global _supabase_client, _client_loop
    _supabase_client = None
    _client_loop = None
