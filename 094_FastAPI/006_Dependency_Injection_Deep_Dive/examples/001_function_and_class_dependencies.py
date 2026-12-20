"""Example 001: Function dependencies, callable class dependencies, and router-level guards.

Demonstrates:
- Reusable function dependency for pagination (PaginationParams).
- Parameterized callable class dependency (RoleChecker) for RBAC authorization.
- Attaching router-level dependencies=[Depends(...)] to protect an entire APIRouter.
"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, status

app = FastAPI(title="Function, Class & Router Dependencies Demo")


@dataclass(frozen=True)
class PaginationParams:
    """Validated pagination slice returned by a reusable dependency."""

    offset: int
    limit: int


def get_pagination(
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> PaginationParams:
    """Reusable function dependency shared across list endpoints."""
    return PaginationParams(offset=offset, limit=limit)


PaginationDep = Annotated[PaginationParams, Depends(get_pagination)]


def verify_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    """Router-level guard that enforces a valid X-API-Key header."""
    if x_api_key != "secret-ops-key":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header",
        )


class RoleChecker:
    """Parameterized callable class dependency for role-based access control."""

    def __init__(self, allowed_roles: set[str]) -> None:
        self.allowed_roles = allowed_roles

    def __call__(
        self,
        x_user_role: Annotated[str, Header()] = "guest",
    ) -> str:
        if x_user_role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{x_user_role}' is not permitted; requires {sorted(self.allowed_roles)}",
            )
        return x_user_role


require_admin = RoleChecker(allowed_roles={"admin", "superadmin"})

admin_router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(verify_api_key)],
)


@app.get("/articles")
def list_articles(pagination: PaginationDep) -> dict[str, object]:
    """Public list endpoint reusing the PaginationDep dependency."""
    all_articles = [f"article-{i}" for i in range(1, 21)]
    sliced = all_articles[pagination.offset : pagination.offset + pagination.limit]
    return {
        "offset": pagination.offset,
        "limit": pagination.limit,
        "items": sliced,
    }


@admin_router.get("/audit-logs")
def read_audit_logs(
    pagination: PaginationDep,
    role: Annotated[str, Depends(require_admin)],
) -> dict[str, object]:
    """Protected by both router-level API key guard and RoleChecker class dependency."""
    return {
        "actor_role": role,
        "offset": pagination.offset,
        "limit": pagination.limit,
        "logs": ["deploy:v1.2", "rotate:key"],
    }


app.include_router(admin_router)


def run_self_tests() -> None:
    """Verify reusable pagination, router API-key guard, and callable RoleChecker."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    art_resp = client.get("/articles?offset=5&limit=3")
    assert art_resp.status_code == 200
    assert art_resp.json()["items"] == ["article-6", "article-7", "article-8"]
    print("GET /articles?offset=5&limit=3 ->", art_resp.status_code, art_resp.json()["items"])

    no_key_resp = client.get("/admin/audit-logs")
    assert no_key_resp.status_code == 401
    print("GET /admin/audit-logs (no API key) ->", no_key_resp.status_code, no_key_resp.json())

    wrong_role_resp = client.get(
        "/admin/audit-logs",
        headers={"X-API-Key": "secret-ops-key", "X-User-Role": "viewer"},
    )
    assert wrong_role_resp.status_code == 403
    print(
        "GET /admin/audit-logs (viewer role) ->",
        wrong_role_resp.status_code,
        wrong_role_resp.json(),
    )

    ok_admin_resp = client.get(
        "/admin/audit-logs?offset=0&limit=5",
        headers={"X-API-Key": "secret-ops-key", "X-User-Role": "admin"},
    )
    assert ok_admin_resp.status_code == 200
    assert ok_admin_resp.json()["actor_role"] == "admin"
    print("GET /admin/audit-logs (admin) ->", ok_admin_resp.status_code, ok_admin_resp.json())

    print("All Chapter 006 Example 001 checks passed.")


if __name__ == "__main__":
    run_self_tests()
