"""Pytest fixtures for API tests."""

import asyncio
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from app.database import engine
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Synchronous test client (use async_client for auth tests to avoid event loop issues)."""
    with TestClient(app) as c:
        yield c


class SyncASGIClient:
    """Sync wrapper around httpx.AsyncClient - uses one event loop per test to avoid asyncpg issues."""

    def __init__(self) -> None:
        self._client: AsyncClient | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def _run(self, coro):  # type: ignore[no-untyped-def]
        assert self._loop and not self._loop.is_closed()
        return self._loop.run_until_complete(coro)

    def __enter__(self) -> "SyncASGIClient":
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        async def _open() -> AsyncClient:
            cli = AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            )
            return await cli.__aenter__()

        self._client = self._loop.run_until_complete(_open())
        return self

    def __exit__(self, *args: object) -> None:
        if self._client and self._loop:
            self._loop.run_until_complete(self._client.aclose())
        self._client = None
        if self._loop:
            # Dispose pool before closing loop so next test gets fresh connections
            self._loop.run_until_complete(engine.dispose())
            self._loop.close()
        self._loop = None

    def post(self, url: str, **kwargs):  # type: ignore[no-untyped-def]
        assert self._client
        return self._run(self._client.post(url, **kwargs))

    def get(self, url: str, **kwargs):  # type: ignore[no-untyped-def]
        assert self._client
        return self._run(self._client.get(url, **kwargs))


@pytest.fixture
def async_client() -> Generator[SyncASGIClient, None, None]:
    """HTTP client using ASGI transport in isolated event loop (avoids asyncpg event loop issues)."""
    wrapper = SyncASGIClient()
    with wrapper:
        yield wrapper
