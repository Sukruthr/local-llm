from __future__ import annotations

import httpx
import pytest

from llm_gateway.config import Settings
from llm_gateway.main import create_app


class HealthyBackend:
    async def health_check(self) -> dict[str, str]:
        return {"status": "ok"}


class UnhealthyBackend:
    async def health_check(self) -> dict[str, str]:
        raise RuntimeError("upstream down")


async def _get_response(app, path: str) -> httpx.Response:
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path)


@pytest.mark.asyncio
async def test_health_returns_ok() -> None:
    app = create_app(
        settings=Settings(),
        backend_factory=lambda _client, _settings: HealthyBackend(),
    )
    response = await _get_response(app, "/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_ready_returns_ready_when_backend_is_healthy() -> None:
    app = create_app(
        settings=Settings(),
        backend_factory=lambda _client, _settings: HealthyBackend(),
    )
    response = await _get_response(app, "/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


@pytest.mark.asyncio
async def test_ready_returns_503_when_backend_is_unhealthy() -> None:
    app = create_app(
        settings=Settings(),
        backend_factory=lambda _client, _settings: UnhealthyBackend(),
    )
    response = await _get_response(app, "/ready")
    assert response.status_code == 503
    assert "Backend unavailable" in response.json()["detail"]
