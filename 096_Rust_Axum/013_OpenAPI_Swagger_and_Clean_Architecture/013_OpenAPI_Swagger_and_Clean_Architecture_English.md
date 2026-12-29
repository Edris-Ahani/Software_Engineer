# Chapter 013: OpenAPI, Swagger UI, and Clean Architecture

[Persian](013_OpenAPI_Swagger_and_Clean_Architecture_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 012](../012_Testing_Axum_Applications/012_Testing_Axum_Applications_English.md) · [Next: Chapter 014](../014_Performance_Graceful_Shutdown_and_Deployment/014_Performance_Graceful_Shutdown_and_Deployment_English.md)

Small prototypes fit comfortably in a single `main.rs`. Real-world production systems with dozens of endpoints, multiple engineers, frontend/mobile consumers, and evolving database schemas collapse quickly without two pillars: **machine-readable API contracts (OpenAPI 3.1 / Swagger UI)** generated directly from your Rust types, and **Clean / Hexagonal Architecture** enforced by Rust's module and Cargo workspace boundaries.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Generate accurate, always-in-sync **OpenAPI 3.1** specifications and mount interactive **Swagger UI** / Scalar docs directly from Axum 0.8 handlers using **`utoipa`** and **`utoipa-swagger-ui`**.
2. Structure an Axum backend using **Clean / Hexagonal (Ports & Adapters) Architecture** separating `domain`, `application`, `infrastructure`, and `presentation` (`http`).
3. Enforce strict **Dependency Inversion** at compile time using Cargo workspaces (`crates/domain`, `crates/application`, `crates/infrastructure`, `crates/api`) while speeding up incremental compilation.
4. Keep HTTP DTOs (`CreateOrderRequest`, `OrderResponse`) decoupled from domain entities and SQL persistence models.

---

## 1. Code-First OpenAPI 3.1 & Swagger UI with `utoipa`

Hand-written `openapi.yaml` files inevitably drift from the real backend within weeks. With **`utoipa`**, your Rust DTO structs and Axum 0.8 handlers are the **single source of truth**—so changing a field name or response status immediately updates `/api-docs/openapi.json`, Swagger UI, and generated TypeScript/Dart/Swift client SDKs.

### Typical Dependencies

```toml
utoipa = { version = "5", features = ["axum_extras", "uuid", "chrono"] }
utoipa-swagger-ui = { version = "9", features = ["axum"] }
```

### Annotating Schemas, Handlers, and Security Schemes

```rust
use axum::{Json, Router, extract::Path, http::StatusCode, routing::get};
use serde::{Deserialize, Serialize};
use utoipa::{
    Modify, OpenApi, ToSchema,
    openapi::security::{HttpAuthScheme, HttpBuilder, SecurityScheme},
};
use utoipa_swagger_ui::SwaggerUi;

#[derive(Debug, Serialize, Deserialize, ToSchema)]
pub struct TaskResponse {
    /// Unique task identifier
    #[schema(example = "550e8400-e29b-41d4-a716-446655440000")]
    pub id: String,
    #[schema(example = "Ship Axum 0.8 API")]
    pub title: String,
    pub completed: bool,
}

#[derive(Debug, Serialize, ToSchema)]
pub struct ProblemDetails {
    pub r#type: String,
    pub title: String,
    pub status: u16,
    pub detail: String,
}

#[utoipa::path(
    get,
    path = "/api/v1/tasks/{id}",
    tag = "Tasks",
    params(
        ("id" = String, Path, description = "Task UUID")
    ),
    responses(
        (status = 200, description = "Task found", body = TaskResponse),
        (status = 401, description = "Unauthorized", body = ProblemDetails),
        (status = 404, description = "Task not found", body = ProblemDetails)
    ),
    security(
        ("bearer_auth" = [])
    )
)]
pub async fn get_task_doc(Path(id): Path<String>) -> (StatusCode, Json<TaskResponse>) {
    (
        StatusCode::OK,
        Json(TaskResponse {
            id,
            title: "Ship Axum 0.8 API".to_owned(),
            completed: false,
        }),
    )
}

struct BearerAuthAddon;

impl Modify for BearerAuthAddon {
    fn modify(&self, openapi: &mut utoipa::openapi::OpenApi) {
        if let Some(components) = openapi.components.as_mut() {
            components.add_security_scheme(
                "bearer_auth",
                SecurityScheme::Http(
                    HttpBuilder::new()
                        .scheme(HttpAuthScheme::Bearer)
                        .bearer_format("JWT")
                        .build(),
                ),
            );
        }
    }
}

#[derive(OpenApi)]
#[openapi(
    paths(get_task_doc),
    components(schemas(TaskResponse, ProblemDetails)),
    modifiers(&BearerAuthAddon),
    tags((name = "Tasks", description = "Task management endpoints")),
    info(title = "Task Management API", version = "1.0.0")
)]
pub struct ApiDoc;

pub fn router_with_docs() -> Router {
    Router::new()
        .route("/api/v1/tasks/{id}", get(get_task_doc))
        // Mount interactive Swagger UI at /docs and raw JSON at /api-docs/openapi.json
        .merge(SwaggerUi::new("/docs").url("/api-docs/openapi.json", ApiDoc::openapi()))
}
```

> **Production Tip:** In public-facing production deployments, guard `/docs` behind an environment flag (`ENABLE_SWAGGER_UI=false` in prod, `true` in dev/staging) or internal VPN/Basic Auth, and add a CI step that exports `ApiDoc::openapi().to_pretty_json()` to verify no accidental breaking API changes were introduced!

---

## 2. Clean / Hexagonal Architecture (Ports & Adapters) in Rust

Clean Architecture organizes dependencies strictly **inward** toward your business rules. Your core domain never knows whether requests arrive via Axum HTTP, gRPC (`tonic`), or a CLI worker, and never knows whether records are stored in PostgreSQL, SQLite, or an in-memory `HashMap`.

```text
                +-----------------------------------------------+
                |    Presentation / Delivery (Axum 0.8 HTTP)    |
                |  Routes, Handlers, Extractors, HTTP DTOs,     |
                |  RFC 7807 AppError -> IntoResponse, OpenAPI   |
                +-----------------------+-----------------------+
                                        | calls
                                        v
                +-----------------------------------------------+
                |       Application Layer (Use Cases)           |
                |  TaskService, AuthService, DTO validation,    |
                |  Transaction orchestration, Authorization     |
                +-----------------------+-----------------------+
                                        | depends on traits (Ports)
                                        v
                +-----------------------------------------------+
                |         Domain Layer (Pure Rust Core)         |
                |  Entities (Task), Value Objects (TaskTitle),  |
                |  DomainError, Repository Port Traits          |
                |  (ZERO axum, ZERO sqlx, ZERO serde_json!)     |
                +-----------------------^-----------------------+
                                        | implements Ports
                +-----------------------+-----------------------+
                |      Infrastructure Layer (Adapters)          |
                |  PgTaskRepository (SQLx), InMemoryTaskRepo,   |
                |  JwtTokenProvider, Argon2Hasher, S3Storage    |
                +-----------------------------------------------+
```

### The Four Layers Explained

1. **`domain/` (Pure Business Rules):**
   - Contains entities (`Task`), validated value objects (`Email`, `TaskTitle`), domain errors (`DomainError::EmptyTitle`, `DomainError::NotFound`), and **Port traits** (`TaskRepository`).
   - Has **zero framework dependencies**—compiles in milliseconds and tests with plain `#[test]`.
2. **`application/` (Use Cases):**
   - Orchestrates workflows (e.g., `TaskService::create_task`, `complete_task`) depending only on `Arc<dyn TaskRepository>` (or generic `R: TaskRepository`) and domain types.
   - Enforces business invariants (e.g., only the owner or an Admin can archive a task).
3. **`infrastructure/` (Adapters):**
   - Implements domain traits using concrete technologies: `PostgresTaskRepository` (`sqlx::PgPool`), `InMemoryTaskRepository` (for fast tests), `Argon2PasswordHasher`, `JwtService`.
4. **`presentation/` or `http/` (Axum Delivery Layer):**
   - Maps HTTP requests (`Path`, `Query`, `Json`, `AuthUser`) into application inputs, invokes the service, and maps `DomainError` / `ApplicationError` into RFC 7807 HTTP responses via `IntoResponse`.

### Why Separate DTOs from Domain Entities?

Never derive `sqlx::FromRow`, `serde::Deserialize`, and `utoipa::ToSchema` all on the exact same struct in a large codebase:
- A database column rename shouldn't break your public JSON API.
- A client JSON payload shouldn't accidentally allow overwriting sensitive columns like `role` or `is_admin` (Mass Assignment vulnerability).
- Converting `CreateTaskRequest -> CreateTaskCommand -> Task -> TaskResponse` via explicit `From` / `TryFrom` implementations keeps boundaries crystal clear.

---

## 3. Scaling to a Multi-Crate Cargo Workspace

In a single crate, any file can accidentally `use sqlx::PgPool` inside `src/domain/task.rs`. Splitting a growing service into a **Cargo Workspace** makes architectural rules **compiler-enforced** AND dramatically cuts incremental compile times (editing an Axum handler only recompiles `api`, not `domain` or `infra`!):

```text
my-service/
├── Cargo.toml                 # [workspace] members = ["crates/*"]
└── crates/
    ├── domain/                # Pure Rust: uuid, thiserror (NO axum, NO sqlx)
    ├── application/           # Depends ONLY on `domain`
    ├── infrastructure/        # Depends on `domain`, `sqlx`, `redis`, `argon2`
    └── api/                   # Composition root: depends on `application`, `infrastructure`, `axum`, `tower-http`, `utoipa`
```

### When to Use Single-Crate Modules vs. Multi-Crate Workspace

- **Small–Medium Services (1–3 developers, < 25 endpoints):** A single crate with strict module folders (`src/domain/`, `src/application/`, `src/infrastructure/`, `src/http/`)—exactly like our Capstone in Chapter 015—keeps boilerplate low while preserving full Clean Architecture separation.
- **Large Services / Monorepos (4+ developers, multiple binaries like `api` + `worker` + `cli`):** Split into workspace crates so `api` and `worker` share `domain`, `application`, and `infrastructure` cleanly with enforced dependency edges.

---

## Runnable Example

Inspect and run the chapter's executable example: [013_clean_architecture_api.rs](../examples/src/bin/013_clean_architecture_api.rs).

This example demonstrates:
- Strict 4-layer separation (`domain`, `application`, `infrastructure`, `presentation`) inside one runnable binary.
- Value-object validation (`OrderTitle`), port trait (`OrderRepository`), and use-case service (`OrderService`).
- An auto-served OpenAPI 3.1 JSON specification endpoint (`/api-docs/openapi.json`) alongside REST endpoints.

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 013_clean_architecture_api
cmd /c cargo run --package axum-handbook-examples --bin 013_clean_architecture_api -- --serve
```

### Linux / macOS

```bash
cargo run --package axum-handbook-examples --bin 013_clean_architecture_api
cargo run --package axum-handbook-examples --bin 013_clean_architecture_api -- --serve
```

---

## Common Mistakes & Pitfalls

1. **Importing `axum::http::StatusCode` or `sqlx::Error` inside `domain/`:** This leaks HTTP and SQL concerns into your core business logic, defeating Clean Architecture. Define semantic `DomainError` variants (`NotFound`, `ValidationFailed`, `Conflict`) and map them to `StatusCode` only in the `http` layer.
2. **Over-abstracting trivial CRUD with 5 layers of useless pass-through traits:** Apply Ports & Adapters where boundaries matter (databases, external APIs, clocks, email/payment gateways), not around pure helper functions.
3. **Forgetting to register a new handler or schema in `#[derive(OpenApi)]`:** With `utoipa`, missing entries in `paths(...)` or `components(schemas(...))` cause broken `$ref` links in Swagger UI. Add an automated unit test calling `ApiDoc::openapi().to_json()` and asserting expected paths exist—or use `utoipa-axum`'s `OpenApiRouter` to couple route registration and OpenAPI generation!
4. **Exposing SQL `password_hash` or internal fields directly in API responses:** Always project domain entities into explicit `*Response` DTOs rather than returning DB row structs directly from Axum handlers.

---

## Mini Practice Exercises

1. **Value Object Enforcement:** Create a `PositiveAmount(u64)` domain value object whose constructor `PositiveAmount::try_new(cents: u64)` rejects `0` with `DomainError::InvalidAmount`, making invalid monetary amounts unrepresentable in the application layer.
2. **OpenAPI CI Drift Test:** Write a `#[tokio::test]` that calls `GET /api-docs/openapi.json` via `oneshot`, parses the returned JSON, and asserts that `"openapi"` starts with `"3."` and every documented path begins with `"/api/v1/"`.
3. **Swap Adapters Without Touching Handlers:** Add a second `TaskRepository` implementation (`LoggingTaskRepo<R>` decorator that wraps any inner repository and logs every call duration via `tracing::info!`) and wire it into `build_app()` without changing a single line of any Axum handler.
