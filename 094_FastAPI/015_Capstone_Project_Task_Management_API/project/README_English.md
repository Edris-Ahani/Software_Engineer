# Task Management API — Capstone Project

[Persian](./README_Persian.md) | [Chapter 015 Guide](../015_Capstone_Project_Task_Management_API_English.md)

A production-structured, Clean Architecture FastAPI backend demonstrating JWT authentication, `bcrypt` password hashing, SQLAlchemy 2.0 ORM, strict per-user authorization, RFC 7807 Problem Details error handling, pure ASGI correlation middleware, and full `pytest` integration coverage.

## Project Structure

```text
project/
├── app/
│   ├── __init__.py
│   ├── config.py          # Typed 12-Factor environment settings
│   ├── database.py        # SQLAlchemy 2.0 engine, Base, session dependency, DB probe
│   ├── models.py          # User, Project, Task ORM models & indexes
│   ├── schemas.py         # Pydantic v2 strict input/output DTOs
│   ├── security.py        # bcrypt hashing, PyJWT tokens, get_current_user
│   ├── exceptions.py      # DomainError hierarchy + RFC 7807 handlers
│   ├── middleware.py      # Pure ASGI X-Request-ID & X-Process-Time-Ms middleware
│   ├── repositories.py    # UserRepository, ProjectRepository, TaskRepository
│   ├── services.py        # AuthService, ProjectService, TaskService
│   ├── routers/
│   │   ├── auth.py        # /api/v1/auth/*
│   │   ├── projects.py    # /api/v1/projects/*
│   │   ├── tasks.py       # /api/v1/projects/{project_id}/tasks/*
│   │   └── health.py      # /health/live, /health/ready
│   └── main.py            # create_app() factory + module-level app
└── tests/
    └── test_capstone_api.py
```

## Quick Start (Windows / PowerShell)

Run the automated test suite from the `project/` directory (or repository root):

```powershell
cmd /c py -3.12 -m pytest 094_FastAPI\015_Capstone_Project_Task_Management_API\project\tests\test_capstone_api.py -v
```

Run the development API server locally (from `project/`):

```powershell
cmd /c "cd /d c:\Users\Edris\MyProjects\Software_Engineer\094_FastAPI\015_Capstone_Project_Task_Management_API\project && py -3.12 -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
```

Interactive OpenAPI Swagger UI will be available at `http://127.0.0.1:8000/docs`.

## Environment Variables

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `TASK_API_NAME` | `Task Management API` | Application display name |
| `TASK_API_ENV` | `development` | One of `development`, `staging`, `production`, `test` |
| `TASK_API_DATABASE_URL` | `sqlite:///./capstone_tasks.db` | SQLAlchemy database connection URL |
| `TASK_API_JWT_SECRET_KEY` | dev placeholder (32+ chars) | HMAC signing key for JWTs (must be overridden in prod) |
| `TASK_API_TOKEN_EXPIRE_MINUTES` | `60` | Access token lifetime in minutes |
