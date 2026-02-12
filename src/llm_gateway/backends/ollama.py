"""Ollama backend implementation."""

from __future__ import annotations

from typing import Any

import httpx

from llm_gateway.backends.base import LLMBackend


class OllamaBackend(LLMBackend):
    """Proxy backend that forwards requests to Ollama."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    def _build_url(self, path: str) -> str:
        if path.startswith("/"):
            return f"{self._base_url}{path}"
        return f"{self._base_url}/{path}"

    async def health_check(self) -> dict[str, Any]:
        response = await self._client.get(self._build_url("/api/tags"))
        response.raise_for_status()
        return {"status": "ok"}

    async def proxy_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        response = await self._client.request(
            method=method,
            url=self._build_url(path),
            headers=headers,
            params=params,
            json=json_body,
        )
        return response

    async def proxy_stream_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        request = self._client.build_request(
            method=method,
            url=self._build_url(path),
            headers=headers,
            params=params,
            json=json_body,
        )
        response = await self._client.send(request, stream=True)
        return response

