"""API key authentication middleware."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

_OPENAI_INVALID_KEY_ERROR = {
    "error": {
        "message": "Invalid API key",
        "type": "invalid_request_error",
        "param": None,
        "code": "invalid_api_key",
    }
}

_OPENAI_AUTH_NOT_CONFIGURED_ERROR = {
    "error": {
        "message": "Authentication is not configured",
        "type": "invalid_request_error",
        "param": None,
        "code": "invalid_api_key",
    }
}


def _get_api_key(request: Request) -> str | None:
    authorization = request.headers.get("authorization")
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip()

    x_api_key = request.headers.get("x-api-key")
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()

    return None


def _openai_unauthorized(payload: dict) -> JSONResponse:
    return JSONResponse(status_code=401, content=payload)


def register_auth_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def api_key_auth(request: Request, call_next):
        path = request.url.path
        if not path.startswith("/v1"):
            return await call_next(request)

        settings = getattr(request.app.state, "settings", None)
        if settings is None or not settings.api_keys:
            return _openai_unauthorized(_OPENAI_AUTH_NOT_CONFIGURED_ERROR)

        provided_key = _get_api_key(request)
        if provided_key is None or provided_key not in set(settings.api_keys):
            return _openai_unauthorized(_OPENAI_INVALID_KEY_ERROR)

        request.state.api_key = provided_key
        return await call_next(request)
