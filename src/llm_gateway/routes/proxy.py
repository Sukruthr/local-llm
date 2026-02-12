"""Proxy routes that forward OpenAI-compatible calls to Ollama."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from llm_gateway.middleware.rate_limit import limiter, rate_limit_value

router = APIRouter(prefix="/v1", tags=["proxy"])

_REQUEST_HEADERS_TO_SKIP = {"host", "content-length", "connection"}
_RESPONSE_HEADERS_TO_SKIP = {"content-length", "connection", "transfer-encoding"}


def _get_backend(request: Request) -> Any:
    backend = getattr(request.app.state, "backend", None)
    if backend is None:
        raise HTTPException(status_code=503, detail="Backend not initialized")
    return backend


def _build_forward_headers(request: Request) -> dict[str, str]:
    return {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in _REQUEST_HEADERS_TO_SKIP
    }


def _build_response_headers(response: httpx.Response) -> dict[str, str]:
    return {
        key: value
        for key, value in response.headers.items()
        if key.lower() not in _RESPONSE_HEADERS_TO_SKIP
    }


async def _optional_json_body(request: Request) -> dict[str, Any] | None:
    if request.method not in {"POST", "PUT", "PATCH"}:
        return None

    raw_body = await request.body()
    if not raw_body:
        return None

    try:
        parsed = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Request body must be valid JSON") from exc

    if not isinstance(parsed, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object")
    return parsed


async def _stream_bytes_and_close(response: httpx.Response) -> AsyncIterator[bytes]:
    try:
        async for chunk in response.aiter_raw():
            yield chunk
    finally:
        await response.aclose()


@router.get("/models")
@limiter.limit(rate_limit_value)
async def list_models(request: Request) -> Response:
    backend = _get_backend(request)
    upstream = await backend.proxy_request(
        method="GET",
        path="/v1/models",
        headers=_build_forward_headers(request),
        params=dict(request.query_params),
    )
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=_build_response_headers(upstream),
    )


@router.post("/chat/completions")
@limiter.limit(rate_limit_value)
async def chat_completions(request: Request) -> Response:
    backend = _get_backend(request)
    body = await _optional_json_body(request)
    should_stream = bool(body and body.get("stream"))
    headers = _build_forward_headers(request)
    params = dict(request.query_params)

    if should_stream:
        upstream = await backend.proxy_stream_request(
            method="POST",
            path="/v1/chat/completions",
            headers=headers,
            params=params,
            json_body=body,
        )
        return StreamingResponse(
            _stream_bytes_and_close(upstream),
            status_code=upstream.status_code,
            headers=_build_response_headers(upstream),
        )

    upstream = await backend.proxy_request(
        method="POST",
        path="/v1/chat/completions",
        headers=headers,
        params=params,
        json_body=body,
    )
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=_build_response_headers(upstream),
    )
