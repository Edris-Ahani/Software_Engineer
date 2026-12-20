"""Comprehensive integration test suite for the Task Management Capstone API."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

# Ensure `project/` is importable regardless of working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Provide an isolated FastAPI TestClient backed by a fresh SQLite database."""
    db_file = tmp_path / "test_capstone.db"
    application = create_app(database_url=f"sqlite:///{db_file.as_posix()}")
    with TestClient(application) as test_client:
        yield test_client


def _register_and_login(
    client: TestClient,
    *,
    email: str,
    full_name: str,
    password: str = "StrongPass123!",
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_probes_and_request_id_headers(client: TestClient) -> None:
    live = client.get("/health/live", headers={"X-Request-ID": "trace-abc-123"})
    assert live.status_code == 200
    assert live.json()["status"] == "alive"
    assert live.headers["x-request-id"] == "trace-abc-123"
    assert "x-process-time-ms" in live.headers

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "checks": {"database": "up"}}
    assert len(ready.headers["x-request-id"]) > 0


def test_auth_register_duplicate_login_invalid_and_me(client: TestClient) -> None:
    # 1. Register user
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Alice@Example.com",
            "full_name": "Alice Architect",
            "password": "SuperSecretPassword1",
        },
    )
    assert reg.status_code == 201, reg.text
    user_body = reg.json()
    assert user_body["email"] == "alice@example.com"
    assert "password" not in user_body and "password_hash" not in user_body

    # 2. Duplicate registration returns 409 RFC 7807 Problem Details
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Duplicate",
            "password": "AnotherPassword123",
        },
    )
    assert dup.status_code == 409
    assert dup.headers["content-type"].startswith("application/problem+json")
    assert dup.json()["status"] == 409

    # 3. Invalid password login returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.headers["www-authenticate"] == "Bearer"

    # 4. Valid login + /auth/me
    good_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "SuperSecretPassword1"},
    )
    assert good_login.status_code == 200
    token = good_login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # 5. Missing token returns 401
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401


def test_project_and_task_crud_filtering_and_pagination(client: TestClient) -> None:
    headers = _register_and_login(
        client,
        email="owner@example.com",
        full_name="Project Owner",
    )

    # Create two projects
    p1 = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Backend Platform", "description": "Core APIs"},
    )
    assert p1.status_code == 201, p1.text
    project_id = p1.json()["id"]

    p2 = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Mobile App", "description": "iOS & Android"},
    )
    assert p2.status_code == 201

    # Paginated project listing
    page1 = client.get("/api/v1/projects", headers=headers, params={"limit": 1, "offset": 0})
    assert page1.status_code == 200
    assert page1.json()["total"] == 2
    assert len(page1.json()["items"]) == 1

    # Update project
    updated_p1 = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=headers,
        json={"name": "Backend Platform v2"},
    )
    assert updated_p1.status_code == 200
    assert updated_p1.json()["name"] == "Backend Platform v2"

    # Create 4 tasks with different statuses
    specs = [
        ("Setup CI pipeline", "todo", "high"),
        ("Write DB migrations", "in_progress", "high"),
        ("Add Prometheus metrics", "done", "medium"),
        ("Document OpenAPI schemas", "todo", "low"),
    ]
    created_task_ids: list[int] = []
    for title, task_status, priority in specs:
        res = client.post(
            f"/api/v1/projects/{project_id}/tasks",
            headers=headers,
            json={"title": title, "status": task_status, "priority": priority},
        )
        assert res.status_code == 201, res.text
        created_task_ids.append(res.json()["id"])

    # Status filtering
    todo_tasks = client.get(
        f"/api/v1/projects/{project_id}/tasks",
        headers=headers,
        params={"status": "todo"},
    )
    assert todo_tasks.status_code == 200
    assert todo_tasks.json()["total"] == 2
    assert all(item["status"] == "todo" for item in todo_tasks.json()["items"])

    # Task pagination
    paged_tasks = client.get(
        f"/api/v1/projects/{project_id}/tasks",
        headers=headers,
        params={"limit": 2, "offset": 2},
    )
    assert paged_tasks.status_code == 200
    assert paged_tasks.json()["total"] == 4
    assert len(paged_tasks.json()["items"]) == 2

    # Update & get single task
    task_id = created_task_ids[0]
    patched = client.patch(
        f"/api/v1/projects/{project_id}/tasks/{task_id}",
        headers=headers,
        json={"status": "done", "priority": "low"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "done"

    fetched = client.get(f"/api/v1/projects/{project_id}/tasks/{task_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == task_id

    # Delete task -> verify 404 afterward
    deleted_task = client.delete(
        f"/api/v1/projects/{project_id}/tasks/{task_id}",
        headers=headers,
    )
    assert deleted_task.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}/tasks/{task_id}", headers=headers).status_code == 404

    # Delete project -> verify 404 afterward
    deleted_proj = client.delete(f"/api/v1/projects/{project_id}", headers=headers)
    assert deleted_proj.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}", headers=headers).status_code == 404


def test_cross_user_isolation_returns_403_and_missing_returns_404(client: TestClient) -> None:
    alice_headers = _register_and_login(client, email="alice@org.com", full_name="Alice")
    bob_headers = _register_and_login(client, email="bob@org.com", full_name="Bob")

    proj = client.post(
        "/api/v1/projects",
        headers=alice_headers,
        json={"name": "Alice Private Project"},
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    task = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        headers=alice_headers,
        json={"title": "Confidential roadmap item"},
    )
    assert task.status_code == 201
    task_id = task.json()["id"]

    # Bob cannot read, update, delete Alice's project or access its tasks
    assert client.get(f"/api/v1/projects/{project_id}", headers=bob_headers).status_code == 403
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}",
            headers=bob_headers,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/projects/{project_id}", headers=bob_headers).status_code == 403
    assert client.get(f"/api/v1/projects/{project_id}/tasks", headers=bob_headers).status_code == 403
    assert (
        client.get(f"/api/v1/projects/{project_id}/tasks/{task_id}", headers=bob_headers).status_code
        == 403
    )

    # Bob's project list remains completely empty
    bob_list = client.get("/api/v1/projects", headers=bob_headers)
    assert bob_list.status_code == 200
    assert bob_list.json()["total"] == 0

    # Nonexistent project returns 404
    assert client.get("/api/v1/projects/99999", headers=bob_headers).status_code == 404


def test_rfc7807_validation_error_format(client: TestClient) -> None:
    bad_register = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "full_name": "A", "password": "short"},
    )
    assert bad_register.status_code == 422
    assert bad_register.headers["content-type"].startswith("application/problem+json")
    body = bad_register.json()
    assert body["title"] == "Validation Error"
    assert body["status"] == 422
    assert body["instance"] == "/api/v1/auth/register"
    assert isinstance(body["errors"], list) and len(body["errors"]) >= 3
    assert "request_id" in body
