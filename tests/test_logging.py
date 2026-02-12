from __future__ import annotations

import json
import logging

import httpx
import pytest

from llm_gateway.config import Settings
from llm_gateway.main import create_app


class LoggingBackend:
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
        if path == "/v1/chat/completions":
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-log",
                    "choices": [{"message": {"role": "assistant", "content": "ok"}}],
                },
            )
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


def _access_log_payloads(caplog: pytest.LogCaptureFixture) -> list[dict]:
    payloads: list[dict] = []
    for record in caplog.records:
        if record.name != "llm_gateway.access":
            continue
        try:
            payloads.append(json.loads(record.getMessage()))
        except json.JSONDecodeError:
            continue
    return payloads


@pytest.mark.asyncio
async def test_logging_includes_structured_fields_for_chat(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="llm_gateway.access")
    app = create_app(
        settings=Settings(api_keys=("sk-valid-1234",), rate_limit="100/minute"),
        backend_factory=lambda _client, _settings: LoggingBackend(),
    )

    payload = {
        "model": "llama3.2:3b",
        "messages": [{"role": "user", "content": "ping"}],
        "stream": False,
    }
    response = await _request(
        app,
        "POST",
        "/v1/chat/completions",
        headers={"Authorization": "Bearer sk-valid-1234"},
        json=payload,
    )

    assert response.status_code == 200
    access_logs = _access_log_payloads(caplog)
    assert access_logs
    log = access_logs[-1]
    assert log["method"] == "POST"
    assert log["path"] == "/v1/chat/completions"
    assert log["status"] == 200
    assert log["model"] == "llama3.2:3b"
    assert log["api_key"] == "sk-...34"
    assert isinstance(log["latency_ms"], (int, float))
    assert "timestamp" in log


@pytest.mark.asyncio
async def test_logging_captures_unauthorized_requests(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="llm_gateway.access")
    app = create_app(
        settings=Settings(api_keys=("sk-valid-0000",), rate_limit="100/minute"),
        backend_factory=lambda _client, _settings: LoggingBackend(),
    )

    response = await _request(
        app,
        "GET",
        "/v1/models",
        headers={"Authorization": "Bearer sk-wrong-9999"},
    )

    assert response.status_code == 401
    access_logs = _access_log_payloads(caplog)
    assert access_logs
    log = access_logs[-1]
    assert log["path"] == "/v1/models"
    assert log["status"] == 401
    assert log["api_key"] == "sk-...99"
    assert log["model"] is None


@pytest.mark.asyncio
async def test_logging_health_without_api_key(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="llm_gateway.access")
    app = create_app(
        settings=Settings(api_keys=("sk-valid-0000",), rate_limit="100/minute"),
        backend_factory=lambda _client, _settings: LoggingBackend(),
    )

    response = await _request(app, "GET", "/health")

    assert response.status_code == 200
    access_logs = _access_log_payloads(caplog)
    assert access_logs
    log = access_logs[-1]
    assert log["path"] == "/health"
    assert log["status"] == 200
    assert log["api_key"] is None
    assert log["model"] is None
