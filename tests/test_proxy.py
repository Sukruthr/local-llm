from __future__ import annotations

import httpx
import pytest

from llm_gateway.config import Settings
from llm_gateway.main import create_app


class RecordingBackend:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, dict[str, str] | None, dict[str, str] | None, dict | None]] = []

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
        self.calls.append(("proxy_request", method, path, headers, params, json_body))
        if path == "/v1/models":
            return httpx.Response(200, json={"object": "list", "data": [{"id": "llama3.2:3b"}]})
        if path == "/v1/chat/completions":
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-non-stream",
                    "choices": [{"message": {"role": "assistant", "content": "ok"}}],
                },
            )
        return httpx.Response(404, json={"error": "not found"})

    async def proxy_stream_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
        json_body: dict | None = None,
    ) -> httpx.Response:
        self.calls.append(("proxy_stream_request", method, path, headers, params, json_body))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=httpx.ByteStream(b'data: {"id":"chatcmpl-stream"}\n\n'),
        )


async def _request(app, method: str, path: str, **kwargs) -> httpx.Response:
    headers = kwargs.pop("headers", {})
    headers.setdefault("Authorization", "Bearer sk-test")
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, headers=headers, **kwargs)


@pytest.mark.asyncio
async def test_models_passthrough() -> None:
    backend = RecordingBackend()
    app = create_app(
        settings=Settings(api_keys=("sk-test",)),
        backend_factory=lambda _client, _settings: backend,
    )

    response = await _request(app, "GET", "/v1/models")

    assert response.status_code == 200
    assert response.json()["data"][0]["id"] == "llama3.2:3b"
    assert backend.calls[0][0] == "proxy_request"
    assert backend.calls[0][1] == "GET"
    assert backend.calls[0][2] == "/v1/models"


@pytest.mark.asyncio
async def test_chat_completions_non_stream_passthrough() -> None:
    backend = RecordingBackend()
    app = create_app(
        settings=Settings(api_keys=("sk-test",)),
        backend_factory=lambda _client, _settings: backend,
    )

    payload = {
        "model": "llama3.2:3b",
        "messages": [{"role": "user", "content": "ping"}],
        "stream": False,
    }
    response = await _request(app, "POST", "/v1/chat/completions", json=payload)

    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "ok"
    assert backend.calls[0][0] == "proxy_request"
    assert backend.calls[0][1] == "POST"
    assert backend.calls[0][2] == "/v1/chat/completions"
    assert backend.calls[0][5] == payload


@pytest.mark.asyncio
async def test_chat_completions_stream_passthrough() -> None:
    backend = RecordingBackend()
    app = create_app(
        settings=Settings(api_keys=("sk-test",)),
        backend_factory=lambda _client, _settings: backend,
    )

    payload = {
        "model": "llama3.2:3b",
        "messages": [{"role": "user", "content": "ping"}],
        "stream": True,
    }
    response = await _request(app, "POST", "/v1/chat/completions", json=payload)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.text.startswith("data:")
    assert backend.calls[0][0] == "proxy_stream_request"
    assert backend.calls[0][1] == "POST"
    assert backend.calls[0][2] == "/v1/chat/completions"
    assert backend.calls[0][5] == payload
