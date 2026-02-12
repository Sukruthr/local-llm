from __future__ import annotations

import httpx
import pytest

from llm_gateway.config import Settings
from llm_gateway.main import create_app


class RateLimitedBackend:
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
async def test_rate_limit_exceeded_returns_429() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-rate-a",), rate_limit="2/minute"),
        backend_factory=lambda _client, _settings: RateLimitedBackend(),
    )
    headers = {"Authorization": "Bearer sk-rate-a"}

    first = await _request(app, "GET", "/v1/models", headers=headers)
    second = await _request(app, "GET", "/v1/models", headers=headers)
    third = await _request(app, "GET", "/v1/models", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_isolated_per_api_key() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-rate-b", "sk-rate-c"), rate_limit="1/minute"),
        backend_factory=lambda _client, _settings: RateLimitedBackend(),
    )
    headers_key_b = {"Authorization": "Bearer sk-rate-b"}
    headers_key_c = {"Authorization": "Bearer sk-rate-c"}

    b_first = await _request(app, "GET", "/v1/models", headers=headers_key_b)
    c_first = await _request(app, "GET", "/v1/models", headers=headers_key_c)
    b_second = await _request(app, "GET", "/v1/models", headers=headers_key_b)

    assert b_first.status_code == 200
    assert c_first.status_code == 200
    assert b_second.status_code == 429


@pytest.mark.asyncio
async def test_health_not_rate_limited_and_open() -> None:
    app = create_app(
        settings=Settings(api_keys=("sk-rate-d",), rate_limit="1/minute"),
        backend_factory=lambda _client, _settings: RateLimitedBackend(),
    )

    first = await _request(app, "GET", "/health")
    second = await _request(app, "GET", "/health")
    third = await _request(app, "GET", "/health")

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 200
