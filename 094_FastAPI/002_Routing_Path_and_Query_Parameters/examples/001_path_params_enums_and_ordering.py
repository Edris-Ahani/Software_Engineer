"""Example 001: Path parameters, Enum constraints, and route ordering.

Demonstrates:
- Declaring static routes (/users/me) before dynamic routes (/users/{user_id}).
- Using str + Enum subclasses for constrained path segments and OpenAPI dropdowns.
- Applying numeric constraints with Annotated[int, Path(gt=0)].
- Observing automatic 422 Unprocessable Entity validation errors.
"""

from enum import Enum
from typing import Annotated

from fastapi import FastAPI, Path

app = FastAPI(title="Path Parameters & Route Ordering Demo")


class EnvironmentName(str, Enum):
    """Allowed deployment environments for configuration lookup."""

    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@app.get("/users/me")
def get_current_user() -> dict[str, str]:
    """Static route MUST be registered before /users/{user_id}."""
    return {"user": "current_authenticated_user", "role": "engineer"}


@app.get("/users/{user_id}")
def get_user_by_id(
    user_id: Annotated[
        int,
        Path(
            title="User Identifier",
            description="Positive numeric identifier of the target user.",
            gt=0,
            le=1_000_000,
        ),
    ],
) -> dict[str, int | str]:
    """Dynamic route matching positive integer user IDs."""
    return {"user_id": user_id, "profile": f"user-{user_id}"}


@app.get("/deployments/{env}")
def get_deployment_config(env: EnvironmentName) -> dict[str, str | bool]:
    """Enum-constrained path parameter automatically documented in OpenAPI."""
    return {
        "environment": env.value,
        "debug_enabled": env is EnvironmentName.DEV,
    }


def run_self_tests() -> None:
    """Verify route precedence, Enum parsing, and Path validation."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    me_resp = client.get("/users/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["user"] == "current_authenticated_user"
    print("GET /users/me ->", me_resp.status_code, me_resp.json())

    user_resp = client.get("/users/42")
    assert user_resp.status_code == 200
    assert user_resp.json() == {"user_id": 42, "profile": "user-42"}
    print("GET /users/42 ->", user_resp.status_code, user_resp.json())

    invalid_id_resp = client.get("/users/0")
    assert invalid_id_resp.status_code == 422
    print(
        "GET /users/0 ->",
        invalid_id_resp.status_code,
        invalid_id_resp.json()["detail"][0]["type"],
    )

    non_int_resp = client.get("/users/alice")
    assert non_int_resp.status_code == 422
    print(
        "GET /users/alice ->",
        non_int_resp.status_code,
        non_int_resp.json()["detail"][0]["type"],
    )

    env_resp = client.get("/deployments/staging")
    assert env_resp.status_code == 200
    assert env_resp.json() == {"environment": "staging", "debug_enabled": False}
    print("GET /deployments/staging ->", env_resp.status_code, env_resp.json())

    bad_env_resp = client.get("/deployments/qa")
    assert bad_env_resp.status_code == 422
    print(
        "GET /deployments/qa ->",
        bad_env_resp.status_code,
        bad_env_resp.json()["detail"][0]["type"],
    )

    print("All Chapter 002 Example 001 checks passed.")


if __name__ == "__main__":
    run_self_tests()
