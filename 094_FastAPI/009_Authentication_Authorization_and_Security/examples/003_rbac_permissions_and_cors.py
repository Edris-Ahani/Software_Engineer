"""
Example 003: Role-Based Access Control (RBAC), CORS Policy, and Security Headers.

Demonstrates:
1. Building a reusable `require_roles(*allowed_roles)` dependency factory that
   enforces authorization (403 Forbidden) separately from authentication (401).
2. Configuring `CORSMiddleware` with explicit origins, methods, and headers
   (never wildcard `*` combined with `allow_credentials=True`).
3. Adding a lightweight pure ASGI security-headers middleware injecting
   `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.testclient import TestClient
from starlette.types import ASGIApp, Message, Receive, Scope, Send


@dataclass(frozen=True)
class AuthenticatedUser:
    username: str
    role: str


TOKEN_DIRECTORY: dict[str, AuthenticatedUser] = {
    "token-viewer": AuthenticatedUser(username="dara", role="viewer"),
    "token-editor": AuthenticatedUser(username="nima", role="editor"),
    "token-admin": AuthenticatedUser(username="leila", role="admin"),
}


class SecurityHeadersMiddleware:
    """Pure ASGI middleware appending defensive HTTP security response headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    ]
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


app = FastAPI(title="RBAC, CORS, and Security Headers Demo")

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.example.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> AuthenticatedUser:
    """Authentication dependency: identifies who the caller is (401 on failure)."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = TOKEN_DIRECTORY.get(credentials.credentials)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Authorization dependency factory: verifies role permissions (403 on failure)."""
    allowed = frozenset(allowed_roles)

    def role_guard(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted; required: {sorted(allowed)}",
            )
        return user

    return role_guard


@app.get("/articles")
def list_articles(
    user: AuthenticatedUser = Depends(require_roles("viewer", "editor", "admin")),
) -> dict[str, Any]:
    return {"requested_by": user.username, "articles": ["FastAPI Security", "ASGI Internals"]}


@app.post("/articles")
def publish_article(
    user: AuthenticatedUser = Depends(require_roles("editor", "admin")),
) -> dict[str, str]:
    return {"published_by": user.username, "role": user.role}


@app.delete("/admin/audit-reset")
def reset_audit(
    user: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict[str, str]:
    return {"status": "audit_reset_authorized", "admin": user.username}


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Unauthenticated -> 401
        unauth = client.get("/articles")
        assert unauth.status_code == 401

        # 2. Viewer can read (200) but cannot publish (403) or admin-reset (403)
        viewer_headers = {"Authorization": "Bearer token-viewer"}
        read_resp = client.get("/articles", headers=viewer_headers)
        assert read_resp.status_code == 200
        assert read_resp.headers["x-content-type-options"] == "nosniff"
        assert read_resp.headers["x-frame-options"] == "DENY"
        print("GET /articles (viewer) ->", read_resp.json())

        forbidden_pub = client.post("/articles", headers=viewer_headers)
        assert forbidden_pub.status_code == 403
        print("POST /articles (viewer) -> 403:", forbidden_pub.json())

        # 3. Editor can publish (200) but cannot reset audit (403)
        editor_headers = {"Authorization": "Bearer token-editor"}
        ok_pub = client.post("/articles", headers=editor_headers)
        assert ok_pub.status_code == 200
        assert client.delete("/admin/audit-reset", headers=editor_headers).status_code == 403

        # 4. Admin succeeds on admin route (200)
        admin_headers = {"Authorization": "Bearer token-admin"}
        ok_admin = client.delete("/admin/audit-reset", headers=admin_headers)
        assert ok_admin.status_code == 200
        print("DELETE /admin/audit-reset (admin) ->", ok_admin.json())

        # 5. CORS preflight OPTIONS check for allowed vs disallowed origin
        allowed_preflight = client.options(
            "/articles",
            headers={
                "Origin": "https://app.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization, Content-Type",
            },
        )
        assert allowed_preflight.status_code == 200
        assert (
            allowed_preflight.headers.get("access-control-allow-origin")
            == "https://app.example.com"
        )
        assert allowed_preflight.headers.get("access-control-allow-credentials") == "true"
        print(
            "CORS preflight allowed ->",
            allowed_preflight.headers.get("access-control-allow-origin"),
        )

        blocked_preflight = client.options(
            "/articles",
            headers={
                "Origin": "https://evil.example.org",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert blocked_preflight.headers.get("access-control-allow-origin") is None

    print("All RBAC, CORS, and security-header assertions passed.")
