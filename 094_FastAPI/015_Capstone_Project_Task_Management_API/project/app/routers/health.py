"""Kubernetes-style liveness and readiness probe endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response, status

from app.database import check_database_health

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness_probe(request: Request) -> dict[str, str]:
    """Confirm the process is alive without touching external dependencies."""
    return {
        "status": "alive",
        "service": request.app.state.settings.app_name,
    }


@router.get("/ready")
def readiness_probe(request: Request, response: Response) -> dict[str, Any]:
    """Confirm database connectivity before accepting production traffic."""
    db_healthy = check_database_health(request.app.state.engine)
    if not db_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "checks": {"database": "down"}}
    return {"status": "ready", "checks": {"database": "up"}}
