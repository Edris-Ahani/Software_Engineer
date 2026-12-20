"""
Example 001: API Key Authentication (Constant-Time Comparison) and HTTP Bearer Tokens.

Demonstrates:
1. Using `APIKeyHeader` with `secrets.compare_digest` to prevent timing attacks
   when validating service-to-service API keys.
2. Using `HTTPBearer` to extract and validate `Authorization: Bearer <token>` tokens.
3. Returning standard 401 Unauthorized responses with `WWW-Authenticate` headers
   without leaking internal validation details.
"""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from fastapi.testclient import TestClient

app = FastAPI(title="API Key and HTTPBearer Auth Demo")

# Demo credentials (in production, load from secret manager / env variables).
SERVICE_API_KEYS: dict[str, str] = {
    "svc-analytics-key-9f3a": "analytics-service",
    "svc-billing-key-7c21": "billing-service",
}
ACTIVE_BEARER_TOKENS: dict[str, dict[str, str]] = {
    "tok-live-alice-001": {"username": "alice", "tier": "pro"},
    "tok-live-bob-002": {"username": "bob", "tier": "free"},
}

api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


def verify_service_api_key(api_key: str | None = Security(api_key_scheme)) -> str:
    """Validate X-API-Key header using constant-time comparison to mitigate timing leaks."""
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header",
        )

    matched_service: str | None = None
    for known_key, service_name in SERVICE_API_KEYS.items():
        if secrets.compare_digest(api_key.encode("utf-8"), known_key.encode("utf-8")):
            matched_service = service_name

    if matched_service is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
    return matched_service


def verify_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> dict[str, str]:
    """Validate Authorization: Bearer <token> using constant-time lookup."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    matched_user: dict[str, str] | None = None
    provided = credentials.credentials.encode("utf-8")
    for known_token, user_info in ACTIVE_BEARER_TOKENS.items():
        if secrets.compare_digest(provided, known_token.encode("utf-8")):
            matched_user = user_info

    if matched_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked Bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return matched_user


@app.get("/internal/metrics")
def internal_metrics(service_name: str = Depends(verify_service_api_key)) -> dict[str, Any]:
    """Service-to-service endpoint guarded by X-API-Key."""
    return {
        "caller_service": service_name,
        "metrics": {"active_connections": 42, "error_rate": 0.002},
    }


@app.get("/profile")
def user_profile(current_user: dict[str, str] = Depends(verify_bearer_token)) -> dict[str, Any]:
    """User endpoint guarded by HTTPBearer token."""
    return {"authenticated": True, "user": current_user}


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Missing and invalid API keys -> 401
        assert client.get("/internal/metrics").status_code == 401
        assert client.get("/internal/metrics", headers={"X-API-Key": "wrong-key"}).status_code == 401

        # 2. Valid API key -> 200
        ok_key = client.get(
            "/internal/metrics",
            headers={"X-API-Key": "svc-analytics-key-9f3a"},
        )
        assert ok_key.status_code == 200
        print("GET /internal/metrics ->", ok_key.json())
        assert ok_key.json()["caller_service"] == "analytics-service"

        # 3. Missing and invalid Bearer token -> 401 with WWW-Authenticate header
        missing_bearer = client.get("/profile")
        assert missing_bearer.status_code == 401
        assert missing_bearer.headers.get("www-authenticate") == "Bearer"

        bad_bearer = client.get("/profile", headers={"Authorization": "Bearer expired-token"})
        assert bad_bearer.status_code == 401

        # 4. Valid Bearer token -> 200
        ok_bearer = client.get(
            "/profile",
            headers={"Authorization": "Bearer tok-live-alice-001"},
        )
        assert ok_bearer.status_code == 200
        print("GET /profile ->", ok_bearer.json())
        assert ok_bearer.json()["user"]["username"] == "alice"

    print("All API Key and HTTPBearer assertions passed.")
