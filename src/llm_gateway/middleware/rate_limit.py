"""Rate limiting integration powered by slowapi."""

from __future__ import annotations

from fastapi import FastAPI, Request
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.extension import _rate_limit_exceeded_handler

_current_rate_limit = "60/minute"


def _extract_bearer_token(request: Request) -> str | None:
    authorization = request.headers.get("authorization")
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None

    cleaned = token.strip()
    return cleaned or None


def api_key_rate_limit_key(request: Request) -> str:
    """Use API key identity so Cloudflare-shared IPs do not collapse buckets."""

    api_key = getattr(request.state, "api_key", None)
    if api_key:
        return api_key

    x_api_key = request.headers.get("x-api-key")
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()

    bearer_token = _extract_bearer_token(request)
    if bearer_token:
        return bearer_token

    return "anonymous"


def rate_limit_value() -> str:
    return _current_rate_limit


limiter = Limiter(key_func=api_key_rate_limit_key, headers_enabled=True)


def configure_rate_limiter(app: FastAPI, rate_limit: str) -> None:
    global _current_rate_limit
    _current_rate_limit = rate_limit
    limiter.reset()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
