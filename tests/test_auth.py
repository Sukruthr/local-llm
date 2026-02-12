from __future__ import annotations

import httpx
import pytest

from llm_gateway.config import Settings
from llm_gateway.main import create_app


class AuthBackend:
    async def health_check(self) -> dict[str, str]:
        return {"status": "ok"}

    async def proxy_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
        json_body: dict | None = None,
    ) -> httpx.Response:
        return httpx.Response(200, json={"ok": True, "path": path})

    async def proxy_stream_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
        json_body: dict | None = None,
    ) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=httpx.ByteStream(b"data: done\n\n"),
        )


async def _request(app, method: str, path: str, **kwargs) -> httpx.Response:
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)


@pytest.mark.asyncio
async def test_v1_rejects_request_without_api_key() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-valid",)),
        backend_factory=lambda _client, _settings: AuthBackend(),
    )

    response = await _request(app, "GET", "/v1/models")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_api_key"


@pytest.mark.asyncio
async def test_v1_rejects_request_with_wrong_api_key() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-valid",)),
        backend_factory=lambda _client, _settings: AuthBackend(),
    )

    response = await _request(
        app,
        "GET",
        "/v1/models",
        headers={"Authorization": "Bearer sk-wrong"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_api_key"


@pytest.mark.asyncio
async def test_v1_allows_request_with_valid_bearer_api_key() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-valid",)),
        backend_factory=lambda _client, _settings: AuthBackend(),
    )

    response = await _request(
        app,
        "GET",
        "/v1/models",
        headers={"Authorization": "Bearer sk-valid"},
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True


@pytest.mark.asyncio
async def test_v1_allows_request_with_valid_x_api_key() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-valid",)),
        backend_factory=lambda _client, _settings: AuthBackend(),
    )

    response = await _request(
        app,
        "GET",
        "/v1/models",
        headers={"X-API-Key": "sk-valid"},
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True


@pytest.mark.asyncio
async def test_health_and_ready_are_open_without_api_key() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-valid",)),
        backend_factory=lambda _client, _settings: AuthBackend(),
    )

    health_response = await _request(app, "GET", "/health")
    ready_response = await _request(app, "GET", "/ready")

    assert health_response.status_code == 200
    assert ready_response.status_code == 200
