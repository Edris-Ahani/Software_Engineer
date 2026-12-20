# Chapter 015: Capstone Project — Production Task Management API

[Persian](./015_Capstone_Project_Task_Management_API_Persian.md) | [Course Home](../README_English.md) | [Previous: Ch 014 - Performance, Caching & Production Deployment](../014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_English.md) | [Next: Ch 016 - Exercises, Solutions & Troubleshooting](../016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_English.md)

---

## Learning Objectives

In this capstone chapter, you will assemble every architectural concept from Chapters 001–014 into a complete, multi-file **Task Management API** located under [`project/`](./project/README_English.md):

1. Clean Architecture separation across **Routers -> Services -> Repositories -> SQLAlchemy 2.0 Models**.
2. Secure authentication with `bcrypt` password hashing and `PyJWT` Bearer tokens.
3. Strict multi-tenant / per-user authorization preventing cross-user data leaks (`403 Forbidden` vs. `404 Not Found`).
4. Standardized **RFC 7807 Problem Details** (`application/problem+json`) for domain, HTTP, and Pydantic validation errors.
5. Pure ASGI request correlation (`X-Request-ID`) and response timing (`X-Process-Time-Ms`) middleware.
6. Application Factory (`create_app(database_url=...)`) enabling completely isolated `pytest` integration tests.

---

## 1. Layered Architecture Overview

```mermaid
flowchart TD
    Client["HTTP Client / Swagger UI"] --> Middleware["Pure ASGI RequestContextMiddleware (X-Request-ID, Timing)"]
    Middleware --> Routers["Routers (auth, projects, tasks, health) + Pydantic v2 Schemas"]
    Routers --> Security["Security Dependency (Bearer JWT -> get_current_user)"]
    Routers --> Services["Services (AuthService, ProjectService, TaskService)"]
    Services --> Exceptions["DomainError -> RFC 7807 Problem Details Handler"]
    Services --> Repositories["Repositories (UserRepo, ProjectRepo, TaskRepo)"]
    Repositories --> ORM["SQLAlchemy 2.0 ORM Models (User, Project, Task)"]
    ORM --> DB[("SQLite / PostgreSQL Database")]
```

### Why Every Layer Has One Clear Responsibility (SRP)

| Module | Layer | Responsibility | Never Does |
| :--- | :--- | :--- | :--- |
| `app/routers/*.py` | Transport / HTTP | Parse path/query/body params, attach `Depends`, map status codes | Direct SQL queries or business authorization logic |
| `app/schemas.py` | Contracts (DTOs) | Strict Pydantic v2 validation, normalization, safe response serialization | Database access |
| `app/services.py` | Domain / Use Cases | Ownership checks (`project.owner_id == actor.id`), duplicate email checks, orchestration | Building HTTP responses or inspecting headers |
| `app/repositories.py` | Persistence | SQLAlchemy 2.0 `select()`, `func.count()`, `commit()`, `refresh()` | Raising HTTP exceptions |
| `app/models.py` | Data Schema | ORM tables, foreign keys (`ON DELETE CASCADE`), composite indexes | HTTP serialization |
| `app/exceptions.py` | Error Translation | Maps `DomainError`, `RequestValidationError`, and `HTTPException` to RFC 7807 JSON | Business rules |
| `app/middleware.py` | Cross-Cutting ASGI | Injects `X-Request-ID` & `X-Process-Time-Ms` without buffering bodies | Parsing JSON payloads |

---

## 2. Database Schema & Relationships

The relational model consists of three tables with cascading deletes (`PRAGMA foreign_keys=ON` enabled automatically for SQLite connections in `app/database.py`):

- **`users`**: `id`, unique indexed `email`, `full_name`, `password_hash` (never exposed in any response schema), `created_at`.
- **`projects`**: `id`, indexed `owner_id -> users.id`, `name`, `description`, `created_at`, `updated_at`.
- **`tasks`**: `id`, indexed `project_id -> projects.id`, `title`, `description`, `status` (`todo` | `in_progress` | `done`), `priority` (`low` | `medium` | `high`), `created_at`, `updated_at`, plus a composite index `ix_tasks_project_status(project_id, status)` for fast filtered listing.

---

## 3. Complete API Contract

### Health Probes

| Method | Path | Auth | Success Status | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Public | `200 OK` | Process liveness probe (zero DB dependency) |
| `GET` | `/health/ready` | Public | `200 OK` / `503` | Database connectivity probe (`SELECT 1`) |

### Authentication (`/api/v1/auth`)

| Method | Path | Auth | Success / Errors | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | `201 Created`, `409 Conflict`, `422` | Create account with normalized email & bcrypt hash |
| `POST` | `/api/v1/auth/login` | Public | `200 OK`, `401 Unauthorized` | Verify password and issue JWT Bearer token |
| `GET` | `/api/v1/auth/me` | Bearer JWT | `200 OK`, `401 Unauthorized` | Return current authenticated user profile |

### Projects (`/api/v1/projects`)

| Method | Path | Auth | Success / Errors | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/projects?limit=20&offset=0` | Bearer JWT | `200 OK` | List authenticated user's projects with total count |
| `POST` | `/api/v1/projects` | Bearer JWT | `201 Created`, `422` | Create a new project owned by caller |
| `GET` | `/api/v1/projects/{project_id}` | Bearer JWT | `200 OK`, `403`, `404` | Retrieve one owned project |
| `PATCH` | `/api/v1/projects/{project_id}` | Bearer JWT | `200 OK`, `403`, `404` | Partially update project name/description |
| `DELETE` | `/api/v1/projects/{project_id}` | Bearer JWT | `204 No Content`, `403`, `404` | Delete project and cascade-delete its tasks |

### Tasks (`/api/v1/projects/{project_id}/tasks`)

| Method | Path | Auth | Success / Errors | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/projects/{project_id}/tasks?status=todo&limit=20&offset=0` | Bearer JWT | `200 OK`, `403`, `404` | Filter & paginate tasks inside an owned project |
| `POST` | `/api/v1/projects/{project_id}/tasks` | Bearer JWT | `201 Created`, `403`, `404`, `422` | Add task to an owned project |
| `GET` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Bearer JWT | `200 OK`, `403`, `404` | Retrieve single task |
| `PATCH` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Bearer JWT | `200 OK`, `403`, `404` | Update task fields or workflow status |
| `DELETE` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Bearer JWT | `204 No Content`, `403`, `404` | Delete task |

---

## 4. Running and Verifying the Capstone Project

### 4.1 Run the Full `pytest` Integration Suite

Execute from the repository root (`c:\Users\Edris\MyProjects\Software_Engineer`):

```powershell
cmd /c py -3.12 -m pytest 094_FastAPI\015_Capstone_Project_Task_Management_API\project\tests\test_capstone_api.py -v
```

**Expected Output:** All 5 test suites pass (`5 passed`), covering:
- Health probes (`/health/live`, `/health/ready`) and `X-Request-ID` / `X-Process-Time-Ms` headers
- User registration, duplicate email `409`, invalid login `401`, valid login, and `/auth/me`
- Full Project & Task CRUD lifecycle, `status` filtering, and `limit`/`offset` pagination
- Strict cross-user authorization isolation (`403 Forbidden` when Bob tries to read/edit/delete Alice's project or tasks, and `404` for missing IDs)
- RFC 7807 `application/problem+json` response format for `422` validation errors

### 4.2 Run the Live Development Server

```powershell
cmd /c "cd /d c:\Users\Edris\MyProjects\Software_Engineer\094_FastAPI\015_Capstone_Project_Task_Management_API\project && py -3.12 -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
```

Then open `http://127.0.0.1:8000/docs` in your browser to test the entire flow interactively.

---

## 5. Production Hardening Roadmap (Next Steps Beyond Local SQLite)

To promote this capstone project to a multi-replica production cluster:

1. **Swap SQLite for PostgreSQL + Alembic:** Set `TASK_API_DATABASE_URL=postgresql+psycopg://...` and manage schema changes with `alembic revision --autogenerate` instead of `Base.metadata.create_all()`.
2. **Add Refresh Token Rotation & Logout Revocation:** Store hashed refresh tokens in a `refresh_tokens` table with `revoked_at` timestamps.
3. **Add Redis Rate Limiting & Metrics:** Attach the pure ASGI rate limiter (Chapter 014) backed by Redis and Prometheus `/metrics` (Chapter 012).
4. **Externalize Secrets:** Inject `TASK_API_JWT_SECRET_KEY` from a secrets manager (AWS Secrets Manager, HashiCorp Vault, Kubernetes Sealed Secrets) and fail startup if the default placeholder is detected in `production`.

---

## 6. Common Mistakes Prevented in This Architecture

1. **Returning ORM objects with `password_hash`:** Prevented by explicit `response_model=UserResponse` on every auth route.
2. **Broken Object Level Authorization (BOLA / IDOR):** Every project and task service method verifies `project.owner_id == actor.id` before reading or mutating any record.
3. **Global singleton database engine polluting tests:** Prevented by `create_app(database_url=...)`, giving every `pytest` test function its own isolated temporary SQLite file via `tmp_path`.
4. **Silent foreign-key integrity loss on SQLite:** Prevented by attaching an SQLAlchemy `connect` listener executing `PRAGMA foreign_keys=ON`.

---

## 7. Capstone Extension Exercises

1. **Task Search & Priority Filter:** Add `priority: TaskPriority | None = None` and `q: str | None = None` (case-insensitive substring match on `title`) to `GET /api/v1/projects/{project_id}/tasks`, plus tests in `test_capstone_api.py`.
2. **Cursor Pagination Upgrade:** Convert `GET /api/v1/projects/{project_id}/tasks` from `offset` pagination to opaque keyset cursor pagination (`after_id`).
3. **Project Summary Stats Endpoint:** Add `GET /api/v1/projects/{project_id}/summary` returning counts grouped by task `status` using a single SQL `GROUP BY` query (`select(Task.status, func.count()).group_by(Task.status)`).
4. **Production Secret Guard:** Modify `AppSettings` in `app/config.py` with a `@model_validator(mode="after")` that raises a `ValueError` if `environment == "production"` and `jwt_secret_key` starts with `"dev-only-"`.

---

[Next Chapter: 016 - Exercises, Solutions, and Troubleshooting ->](../016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_English.md)
