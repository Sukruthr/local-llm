"""FastAPI application entrypoint for the LLM gateway."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Callable

import httpx
from fastapi import FastAPI

from llm_gateway.backends.base import LLMBackend
from llm_gateway.backends.ollama import OllamaBackend
from llm_gateway.config import Settings, get_settings
from llm_gateway.middleware.auth import register_auth_middleware
from llm_gateway.middleware.logging import register_logging_middleware
from llm_gateway.middleware.rate_limit import configure_rate_limiter
from llm_gateway.routes.health import router as health_router
from llm_gateway.routes.proxy import router as proxy_router

BackendFactory = Callable[[httpx.AsyncClient, Settings], LLMBackend]


def _default_backend_factory(client: httpx.AsyncClient, settings: Settings) -> LLMBackend:
    return OllamaBackend(client=client, base_url=settings.ollama_base_url)


def _build_lifespan(settings: Settings, backend_factory: BackendFactory):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        client = httpx.AsyncClient(timeout=settings.request_timeout_seconds)
        app.state.http_client = client
        app.state.backend = backend_factory(client, settings)
        try:
            yield
        finally:
            await client.aclose()

    return lifespan


def create_app(
    settings: Settings | None = None,
    backend_factory: BackendFactory | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_backend_factory = backend_factory or _default_backend_factory

    app = FastAPI(
        title="Local LLM Gateway",
        lifespan=_build_lifespan(resolved_settings, resolved_backend_factory),
    )
    app.state.settings = resolved_settings
    register_auth_middleware(app)
    register_logging_middleware(app)
    configure_rate_limiter(app, resolved_settings.rate_limit)
    app.include_router(health_router)
    app.include_router(proxy_router)
    return app


app = create_app()
