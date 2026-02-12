"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe."""

    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> dict[str, str]:
    """Readiness probe that validates backend reachability."""

    backend = getattr(request.app.state, "backend", None)
    if backend is None:
        raise HTTPException(status_code=503, detail="Backend not initialized")

    try:
        await backend.health_check()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Backend unavailable: {exc}") from exc

    return {"status": "ready"}

