"""Structured request logging middleware."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, Request

_ACCESS_LOGGER = logging.getLogger("llm_gateway.access")


def _extract_bearer_token(request: Request) -> str | None:
    authorization = request.headers.get("authorization")
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None

    cleaned = token.strip()
    return cleaned or None


def _get_api_key(request: Request) -> str | None:
    from_state = getattr(request.state, "api_key", None)
    if from_state:
        return from_state

    x_api_key = request.headers.get("x-api-key")
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()

    return _extract_bearer_token(request)


def _mask_api_key(api_key: str | None) -> str | None:
    if not api_key:
        return None
    if len(api_key) <= 6:
        return "***"
    return f"{api_key[:3]}...{api_key[-2:]}"


async def _extract_model(request: Request) -> str | None:
    if request.method not in {"POST", "PUT", "PATCH"}:
        return None

    content_type = request.headers.get("content-type", "").lower()
    if "application/json" not in content_type:
        return None

    raw_body = await request.body()
    if not raw_body:
        return None

    try:
        payload: Any = json.loads(raw_body)
    except json.JSONDecodeError:
        return None

    if not isinstance(payload, dict):
        return None

    model = payload.get("model")
    if isinstance(model, str) and model.strip():
        return model.strip()
    return None


def register_logging_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def structured_request_logging(request: Request, call_next):
        start = time.perf_counter()
        status_code = 500
        model = await _extract_model(request)

        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            log_payload = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "method": request.method,
                "path": request.url.path,
                "api_key": _mask_api_key(_get_api_key(request)),
                "status": status_code,
                "latency_ms": elapsed_ms,
                "model": model,
            }
            _ACCESS_LOGGER.info(json.dumps(log_payload, separators=(",", ":"), sort_keys=True))
