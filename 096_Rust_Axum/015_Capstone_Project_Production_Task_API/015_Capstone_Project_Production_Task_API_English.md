# Chapter 015: Capstone Project — Production Task API (`task-api`)

[Persian](015_Capstone_Project_Production_Task_API_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 014](../014_Performance_Graceful_Shutdown_and_Deployment/014_Performance_Graceful_Shutdown_and_Deployment_English.md) · [Next: Chapter 016](../016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_English.md)

This chapter walks you through the architecture, design decisions, security boundaries, and verification workflow of our multi-file **Capstone Project** located at [projects/001_task_api/README_English.md](../projects/001_task_api/README_English.md). Rather than toy single-file snippets, `task-api` synthesizes **every concept from Chapters 001–014** into a cohesive, testable, production-structured **Axum 0.8** service on Rust Edition 2024.

---

## Learning Objectives

By studying and extending `task-api`, you will master:

1. How Clean Architecture module boundaries (`config`, `domain`, `error`, `auth`, `repository`, `state`, `routes`) fit together cleanly in a real Cargo package.
2. How `AppState` + `#[derive(FromRef)]` feeds specialized sub-states (`TokenService`, `Arc<dyn TaskRepository>`, `AppConfig`) into handlers and custom extractors.
3. How **RBAC** (`AdminUser`) and **Resource Ownership** (owner-or-admin checks) prevent horizontal privilege escalation (IDOR/BOLA).
4. How `build_app(state)` composes a 7-layer Tower `ServiceBuilder` stack shared identically between `src/main.rs` and `tests/api_integration.rs`.
5. How to swap the in-memory repository adapter for a real PostgreSQL (`SQLx` or `SeaORM`) adapter without changing a single HTTP handler.

---

## 1. Project Anatomy & Architectural Map

```text
projects/001_task_api/
├── Cargo.toml
├── README.md / README_English.md / README_Persian.md
├── src/
│   ├── config.rs        # Environment-backed AppConfig with validated defaults
│   ├── domain.rs        # Role, TaskStatus, Task entity, request/response DTOs & validation
│   ├── error.rs         # Central AppError -> RFC 7807 (application/problem+json) & AppJson<T>
│   ├── auth.rs          # HMAC-SHA256 TokenService, AuthUser & AdminUser extractors
│   ├── repository.rs    # TaskRepository port trait & InMemoryTaskRepository adapter
│   ├── state.rs         # AppState deriving axum::extract::FromRef
│   ├── routes/
│   │   ├── mod.rs       # Route module aggregation
│   │   ├── health.rs    # GET /health/live & GET /health/ready
│   │   ├── auth.rs      # POST /api/v1/auth/login & GET /api/v1/auth/me
│   │   └── tasks.rs     # /api/v1/tasks CRUD, filtering, pagination & /api/v1/admin/stats
│   ├── lib.rs           # build_app(state) + 7-layer Tower ServiceBuilder middleware stack
│   └── main.rs          # JSON tracing init, TcpListener bind, axum::serve + graceful shutdown
└── tests/
    └── api_integration.rs  # End-to-end tower::ServiceExt::oneshot integration suite
```

### How Data Flows Through a Request

1. **Ingress Middleware (`src/lib.rs`):** Every request traverses `CatchPanicLayer` -> `SetRequestIdLayer` -> `TraceLayer` -> `PropagateRequestIdLayer` -> `CorsLayer` -> `RequestBodyLimitLayer` -> `TimeoutLayer`.
2. **Routing & Nesting:** Health probes sit under `/health`; versioned business routes sit under `/api/v1` (with `/auth` nested and task routes merged); unmatched paths hit `not_found_fallback`, returning a structured RFC 7807 `404` rather than a blank body.
3. **Extraction & Security (`src/auth.rs` & `src/error.rs`):**
   - `AuthUser` extracts and verifies the HMAC-SHA256 Bearer token using `TokenService` pulled via `FromRef<AppState>`.
   - `AdminUser` layers on top of `AuthUser`, rejecting non-admins with `403 Forbidden`.
   - `AppJson<T>` wraps `axum::Json<T>` so malformed JSON or missing fields produce consistent RFC 7807 `400`/`422` Problem Details responses instead of Axum's plain-text default rejection.
4. **Domain Validation & Ownership (`src/domain.rs` & `src/routes/tasks.rs`):**
   - Task creation/update payloads are trimmed and validated (non-empty title, length limits).
   - Single-task endpoints (`GET`/`PATCH`/`DELETE /api/v1/tasks/{id}`) verify `task.owner == user.username || user.role == Role::Admin`, returning `403 Forbidden` if another regular user attempts access.
5. **Persistence Port (`src/repository.rs`):** All handlers call `Arc<dyn TaskRepository>`, completely decoupled from storage mechanics.

---

## 2. API Contract Summary

| Method | Path | Auth | Success Status | Behavior |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Public | `200 OK` | Liveness probe (no external I/O) |
| `GET` | `/health/ready` | Public | `200 OK` / `503` | Readiness probe (flips to `503` when draining) |
| `POST` | `/api/v1/auth/login` | Public | `200 OK` | Authenticates demo credentials and issues signed Bearer token |
| `GET` | `/api/v1/auth/me` | Bearer | `200 OK` | Returns authenticated username & role |
| `GET` | `/api/v1/tasks` | Bearer | `200 OK` | Lists caller's tasks (or all for admin) with `?status=...&page=...&limit=...` |
| `POST` | `/api/v1/tasks` | Bearer | `201 Created` | Validates and creates a new task owned by caller |
| `GET` | `/api/v1/tasks/{id}` | Bearer | `200 OK` | Fetches task if owner or admin (`403` otherwise, `404` if missing) |
| `PATCH` | `/api/v1/tasks/{id}` | Bearer | `200 OK` | Partially updates title, description, or status |
| `DELETE` | `/api/v1/tasks/{id}` | Bearer | `204 No Content` | Deletes task if owner or admin |
| `GET` | `/api/v1/admin/stats` | Admin | `200 OK` | Global counts across all users (`403` for non-admin) |

Seeded local accounts for testing (`alice`/`alice123`, `bob`/`bob123`, `admin`/`admin123`) are documented in [projects/001_task_api/README_English.md](../projects/001_task_api/README_English.md).

---

## 3. Running & Testing the Capstone Project

Full project documentation: [projects/001_task_api/README_English.md](../projects/001_task_api/README_English.md).

Run all commands from the topic root `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo test --package task-api
cmd /c cargo run --package task-api
```

### Linux / macOS

```bash
cargo test --package task-api
cargo run --package task-api
```

### Manual Verification Flow (`curl`)

Once the server is running on `http://127.0.0.1:3000`:

```bash
# 1. Health check (verify X-Request-ID header is returned)
curl -i http://127.0.0.1:3000/health/ready

# 2. Authenticate as alice
curl -s -X POST http://127.0.0.1:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}'

# 3. Create a task (substitute <ALICE_TOKEN>)
curl -s -X POST http://127.0.0.1:3000/api/v1/tasks \
  -H "Authorization: Bearer <ALICE_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Review Axum 0.8 Capstone","description":"Check middleware and RFC 7807","status":"in_progress"}'

# 4. Verify RBAC blocks alice from /api/v1/admin/stats (expect 403 problem+json)
curl -i http://127.0.0.1:3000/api/v1/admin/stats \
  -H "Authorization: Bearer <ALICE_TOKEN>"
```

---

## 4. Production Evolution Roadmap (Swapping to PostgreSQL)

Because `routes/tasks.rs` talks only to `Arc<dyn TaskRepository>`, migrating `task-api` to production PostgreSQL takes four clean steps without modifying any HTTP route:

1. Add `sqlx = { version = "0.8", features = ["runtime-tokio", "tls-rustls", "postgres", "uuid", "chrono", "migrate"] }` and `argon2` to `projects/001_task_api/Cargo.toml`.
2. Create `migrations/0001_init.sql` defining `users` and `tasks` tables with `owner_id` foreign keys and indexes on `(owner_id, status, created_at DESC)`.
3. Implement `PostgresTaskRepository` (`impl TaskRepository for PostgresTaskRepository`) inside `src/repository.rs` (or `src/infrastructure/pg_repository.rs`), using parameterized queries and mapping `sqlx::Error` variants to `AppError`.
4. Replace `InMemoryTaskRepository` in `src/main.rs` with `PostgresTaskRepository::new(pool)` while keeping `InMemoryTaskRepository` for ultra-fast unit/contract tests and adding `#[sqlx::test]` tests for SQL verification!

---

## Common Mistakes & Pitfalls

1. **Forgetting to swap `CorsLayer::allow_origin(Any)` before deploying to production:** The Capstone uses permissive local origins for effortless testing; in production, parse an explicit allowlist from `TASK_API_ALLOWED_ORIGINS`.
2. **Keeping the default local `TASK_API_TOKEN_SECRET`:** Production startup (`AppConfig::from_env`) should **refuse to start (fail fast)** when `APP_ENV=production` and `TASK_API_TOKEN_SECRET` is missing or shorter than 32 bytes.
3. **Mutating `AppState` directly in tests across threads:** Always construct a fresh `AppState` per `#[tokio::test]` in `tests/api_integration.rs` so test cases remain 100% deterministic.

---

## Capstone Extension Challenges

1. **Add Search & Sorting:** Extend `GET /api/v1/tasks` with `?q=<keyword>&sort=created_asc|created_desc` and write integration tests in `tests/api_integration.rs`.
2. **Add Soft Delete & Restore (Admin Only):** Add `deleted_at: Option<u64>` to `Task`, make `DELETE /api/v1/tasks/{id}` soft-delete, and expose `POST /api/v1/admin/tasks/{id}/restore` protected by `AdminUser`.
3. **Add Prometheus `/metrics` & OpenAPI `/api-docs/openapi.json`:** Wire request-count metrics and an OpenAPI document endpoint into `build_app(state)` and verify both with `tower::ServiceExt::oneshot`.
