"""Minimal liveness health endpoint per docs/api-spec.md."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/health", tags=["health"])


@router.get("/live")
def health_live() -> dict[str, str]:
    """Unauthenticated minimal liveness probe (never leaks internal details)."""
    return {"status": "ok"}
