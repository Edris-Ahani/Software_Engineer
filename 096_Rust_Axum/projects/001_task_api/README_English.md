# Capstone Project: Production-Structured Task API (`task-api`)

> **Other language:** [Persian](README_Persian.md)

A production-structured **Axum 0.8** REST API demonstrating Clean Architecture module boundaries, HMAC-SHA256 bearer authentication, RBAC + ownership enforcement, RFC 7807 `application/problem+json` error handling, full Tower middleware composition, structured JSON logging, and graceful shutdown.

## Architecture Overview

```text
projects/001_task_api/
├── Cargo.toml
├── src/
│   ├── config.rs        # Environment-backed AppConfig with safe local defaults
│   ├── domain.rs        # Role, TaskStatus, Task entity, DTOs & validation rules
│   ├── error.rs         # Central AppError (RFC 7807) & AppJson<T> extractor
│   ├── auth.rs          # HMAC-SHA256 TokenService, AuthUser & AdminUser extractors
│   ├── repository.rs    # TaskRepository port & InMemoryTaskRepository adapter
│   ├── state.rs         # AppState deriving Axum FromRef for sub-state extraction
│   ├── routes/
│   │   ├── mod.rs
│   │   ├── health.rs    # /health/live and /health/ready probes
│   │   ├── auth.rs      # /api/v1/auth/login and /api/v1/auth/me
│   │   └── tasks.rs     # /api/v1/tasks CRUD, filtering, pagination & /api/v1/admin/stats
│   ├── lib.rs           # build_app(state) + Tower ServiceBuilder middleware stack
│   └── main.rs          # Tracing initialization, TCP listener & graceful shutdown
└── tests/
    └── api_integration.rs
```

### Middleware Stack (`src/lib.rs`)

Requests traverse `tower::ServiceBuilder` in top-to-bottom order:

1. `CatchPanicLayer` — converts unexpected handler panics into safe `500` responses.
2. `SetRequestIdLayer` — generates a UUID `x-request-id` when absent.
3. `TraceLayer` — emits structured request/response spans.
4. `PropagateRequestIdLayer` — echoes `x-request-id` back on every HTTP response.
5. `RequestBodyLimitLayer` — caps request payloads (default `64 KiB`).
6. `TimeoutLayer` — enforces per-request deadlines (`408 Request Timeout`).
7. `CorsLayer` — configures allowed origins, methods, and headers.

## Demo Accounts

These accounts are seeded strictly for local experimentation and automated integration tests (production services must verify salted password hashes such as Argon2id from a persistent database):

| Username | Password | Role | Access Scope |
| :--- | :--- | :--- | :--- |
| `alice` | `alice123` | `user` | Own tasks only |
| `bob` | `bob123` | `user` | Own tasks only |
| `admin` | `admin123` | `admin` | All tasks + `/api/v1/admin/stats` |

## API Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Public | Liveness probe (`200 OK`) |
| `GET` | `/health/ready` | Public | Readiness probe (`200 OK` / `503`) |
| `POST` | `/api/v1/auth/login` | Public | Exchanges credentials for a signed Bearer token |
| `GET` | `/api/v1/auth/me` | Bearer | Returns the authenticated user's identity and role |
| `GET` | `/api/v1/tasks` | Bearer | Lists tasks (`?status=todo\|in_progress\|done&page=1&limit=20`) |
| `POST` | `/api/v1/tasks` | Bearer | Creates a validated task (`201 Created`) |
| `GET` | `/api/v1/tasks/{id}` | Bearer | Fetches a task (owner or admin only; `403` otherwise) |
| `PATCH` | `/api/v1/tasks/{id}` | Bearer | Partially updates a task (owner or admin only) |
| `DELETE` | `/api/v1/tasks/{id}` | Bearer | Deletes a task (`204 No Content`, owner or admin only) |
| `GET` | `/api/v1/admin/stats` | Admin | Aggregate task counts across all users (`403` for non-admins) |

## Configuration Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `TASK_API_BIND_ADDR` | `127.0.0.1:3000` | Socket address to bind |
| `TASK_API_TOKEN_SECRET` | local dev secret | HMAC-SHA256 signing key (must override in production) |
| `TASK_API_TOKEN_TTL_SECS` | `3600` | Token lifetime in seconds |
| `TASK_API_REQUEST_TIMEOUT_SECS` | `15` | Per-request timeout in seconds |
| `TASK_API_MAX_BODY_BYTES` | `65536` | Maximum HTTP request body size in bytes |
| `RUST_LOG` | `task_api=info,tower_http=info` | `tracing-subscriber` log filter |

## Running and Testing

Run all commands from the topic workspace root `096_Rust_Axum/`:

```bash
# Run integration tests for task-api
cargo test --package task-api

# Start the HTTP server on http://127.0.0.1:3000
cargo run --package task-api
```

### Example `curl` Flow

```bash
# 1. Login and capture Bearer token
curl -s -X POST http://127.0.0.1:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}'

# 2. Create a task (replace <TOKEN>)
curl -s -X POST http://127.0.0.1:3000/api/v1/tasks \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Finish Axum handbook","description":"Verify tests","status":"in_progress"}'

# 3. List tasks filtered by status
curl -s "http://127.0.0.1:3000/api/v1/tasks?status=in_progress&page=1&limit=10" \
  -H "Authorization: Bearer <TOKEN>"
```

## Limitations & Production Hardening Notes

- **In-memory storage:** `InMemoryTaskRepository` resets on process restart. Because handlers depend only on `Arc<dyn TaskRepository>`, you can swap in a PostgreSQL adapter (`sqlx` or `sea-orm`) without modifying routes or domain rules.
- **Demo credentials:** Hardcoded demo users exist solely for offline testing; production systems should store password hashes with Argon2id and rotate signing secrets through a secret manager.
