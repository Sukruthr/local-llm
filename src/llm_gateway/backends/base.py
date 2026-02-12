"""Abstract backend interface used by API routes."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import httpx


class LLMBackend(ABC):
    """Contract for upstream backend implementations."""

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Return backend health payload."""

    @abstractmethod
    async def proxy_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Forward a non-streaming HTTP request to backend."""

    @abstractmethod
    async def proxy_stream_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Forward a streaming HTTP request to backend."""

