"""Chapter 012 - Example 003: Typed Configuration, Health Probes, JSON Logs, and Metrics.

Demonstrates 12-Factor environment-driven configuration via Pydantic BaseModel,
Kubernetes-style `/health/live` and `/health/ready` probes, structured JSON
access logging, and a Prometheus text exposition `/metrics` endpoint.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import PlainTextResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    """Typed, immutable-by-convention application settings loaded from env vars."""

    app_name: str = Field(default="inventory-api", min_length=1)
    environment: str = Field(default="development", pattern=r"^(development|staging|production)$")
    log_level: str = Field(default="INFO", pattern=r"^(DEBUG|INFO|WARNING|ERROR)$")
    database_ready: bool = Field(default=True)
    max_page_size: int = Field(default=100, ge=1, le=1000)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AppSettings":
        """Parse settings from an environment mapping with strict validation."""
        source = os.environ if env is None else env
        raw_ready = source.get("APP_DATABASE_READY", "true").strip().lower()
        return cls(
            app_name=source.get("APP_NAME", "inventory-api"),
            environment=source.get("APP_ENV", "development"),
            log_level=source.get("APP_LOG_LEVEL", "INFO").upper(),
            database_ready=raw_ready in {"1", "true", "yes", "on"},
            max_page_size=int(source.get("APP_MAX_PAGE_SIZE", "100")),
        )


class MetricsRegistry:
    """Minimal in-memory Prometheus-compatible request counter and latency tracker."""

    def __init__(self) -> None:
        self.request_counts: dict[tuple[str, str, int], int] = defaultdict(int)
        self.duration_sum_seconds: dict[tuple[str, str], float] = defaultdict(float)
        self.duration_count: dict[tuple[str, str], int] = defaultdict(int)

    def observe(self, method: str, path: str, status_code: int, duration_seconds: float) -> None:
        """Record one completed HTTP request."""
        self.request_counts[(method, path, status_code)] += 1
        self.duration_sum_seconds[(method, path)] += duration_seconds
        self.duration_count[(method, path)] += 1

    def render_prometheus(self) -> str:
        """Render counters and latency sums in Prometheus text exposition format."""
        lines = [
            "# HELP http_requests_total Total number of HTTP requests processed.",
            "# TYPE http_requests_total counter",
        ]
        for (method, path, code), count in sorted(self.request_counts.items()):
            lines.append(
                f'http_requests_total{{method="{method}",path="{path}",status="{code}"}} {count}'
            )

        lines.extend(
            [
                "# HELP http_request_duration_seconds_sum Total time spent handling HTTP requests.",
                "# TYPE http_request_duration_seconds_sum counter",
            ]
        )
        for (method, path), total in sorted(self.duration_sum_seconds.items()):
            lines.append(
                f'http_request_duration_seconds_sum{{method="{method}",path="{path}"}} {total:.6f}'
            )

        lines.extend(
            [
                "# HELP http_request_duration_seconds_count Number of timed HTTP requests.",
                "# TYPE http_request_duration_seconds_count counter",
            ]
        )
        for (method, path), count in sorted(self.duration_count.items()):
            lines.append(
                f'http_request_duration_seconds_count{{method="{method}",path="{path}"}} {count}'
            )
        return "\n".join(lines) + "\n"


def create_observable_app(settings: AppSettings | None = None) -> FastAPI:
    """Factory that constructs an instrumented FastAPI application."""
    active_settings = settings or AppSettings.from_env()
    metrics = MetricsRegistry()
    structured_logs: list[dict[str, Any]] = []

    logger = logging.getLogger("observable_api")
    logger.setLevel(getattr(logging, active_settings.log_level))

    application = FastAPI(title=active_settings.app_name, version="1.0.0")
    application.state.settings = active_settings
    application.state.metrics = metrics
    application.state.structured_logs = structured_logs

    @application.middleware("http")
    async def observability_middleware(request: Request, call_next: Callable[..., Any]) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start

        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)

        if route_path != "/metrics":
            metrics.observe(
                method=request.method,
                path=route_path,
                status_code=response.status_code,
                duration_seconds=duration,
            )

        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": "INFO",
            "service": active_settings.app_name,
            "environment": active_settings.environment,
            "method": request.method,
            "path": route_path,
            "status_code": response.status_code,
            "duration_ms": round(duration * 1000, 3),
        }
        structured_logs.append(log_entry)
        logger.debug(json.dumps(log_entry))
        return response

    @application.get("/health/live")
    def liveness_probe() -> dict[str, str]:
        """Fast process liveness check with zero external dependencies."""
        return {"status": "alive", "service": active_settings.app_name}

    @application.get("/health/ready")
    def readiness_probe(response: Response) -> dict[str, Any]:
        """Readiness check validating critical downstream dependencies."""
        db_ok = application.state.settings.database_ready
        if not db_ok:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "not_ready", "checks": {"database": "down"}}
        return {"status": "ready", "checks": {"database": "up"}}

    @application.get("/api/v1/items/{item_id}")
    def read_item(item_id: int) -> dict[str, Any]:
        """Sample business route generating low-cardinality route metrics."""
        return {
            "item_id": item_id,
            "environment": active_settings.environment,
            "max_page_size": active_settings.max_page_size,
        }

    @application.get("/metrics", response_class=PlainTextResponse)
    def prometheus_metrics() -> PlainTextResponse:
        """Expose Prometheus-formatted operational counters."""
        return PlainTextResponse(
            content=metrics.render_prometheus(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    return application


app = create_observable_app()


def run_self_test() -> None:
    """Verify env config parsing, liveness/readiness probes, JSON logs, and metrics."""
    custom_env = {
        "APP_NAME": "billing-api",
        "APP_ENV": "staging",
        "APP_LOG_LEVEL": "INFO",
        "APP_DATABASE_READY": "true",
        "APP_MAX_PAGE_SIZE": "50",
    }
    test_app = create_observable_app(AppSettings.from_env(custom_env))

    with TestClient(test_app) as client:
        live = client.get("/health/live")
        assert live.status_code == 200
        assert live.json() == {"status": "alive", "service": "billing-api"}

        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"

        item_a = client.get("/api/v1/items/10")
        item_b = client.get("/api/v1/items/20")
        assert item_a.status_code == 200 and item_b.status_code == 200
        assert item_a.json()["max_page_size"] == 50

        # Simulate database outage for readiness check
        test_app.state.settings.database_ready = False
        unready = client.get("/health/ready")
        assert unready.status_code == 503
        assert unready.json()["checks"]["database"] == "down"

        metrics_res = client.get("/metrics")
        assert metrics_res.status_code == 200
        text = metrics_res.text
        assert 'http_requests_total{method="GET",path="/api/v1/items/{item_id}",status="200"} 2' in text
        assert 'http_requests_total{method="GET",path="/health/ready",status="503"} 1' in text

        # Verify structured JSON log entries were captured
        logs = test_app.state.structured_logs
        assert len(logs) >= 5
        assert all({"timestamp", "service", "method", "path", "status_code", "duration_ms"} <= set(entry) for entry in logs)

    print("[PASS] 003_settings_health_probes_and_metrics verified probes, logs, and Prometheus metrics.")


if __name__ == "__main__":
    run_self_test()
