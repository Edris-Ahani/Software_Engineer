# Comprehensive Rust Axum 0.8 Backend Engineering Handbook

[Persian](README_Persian.md) · [Language Selector](README.md) · [Installation & Running Guide](RUNNING_English.md) · [Validation Report](VALIDATION_English.md) · [Prerequisite: Rust Handbook](../090_Rust/README_English.md)

This self-contained, 16-chapter handbook teaches **modern backend engineering with Axum 0.8 in Rust** from absolute fundamentals to production deployment. Every chapter lives in its own zero-padded, three-digit directory (`001_` through `016_`) prioritized in exact learning order, paired with 14 runnable Cargo example binaries (`examples/src/bin/001_*.rs` through `014_*.rs`) and a multi-file Clean Architecture Capstone API (`projects/001_task_api/`).

---

## Prerequisites & How to Study

- **Prerequisites:** Foundational Rust ownership, borrowing, traits, `Result`/`Option`, and `async`/`await` (covered completely in [090_Rust](../090_Rust/README_English.md)), plus basic HTTP knowledge.
- **Axum Version:** All tutorials and compiled code target **Axum 0.8** (including `matchit 0.8` path syntax `/{id}` and `/{*wildcard}`, `Sync` handler bounds, `OptionalFromRequestParts`, and `axum::serve`) on Rust **Edition 2024** (`rustc 1.85+`).
- **Dual-Mode Examples:** Every binary in `examples/src/bin/` runs a fast, non-blocking in-process HTTP self-test via `tower::ServiceExt::oneshot` by default so you can verify everything immediately — and supports `--serve` to launch a live server on `http://127.0.0.1:3000`!

---

## Ordered Learning Path (16 Chapters — Beginner to Production)

| # | Chapter | Key Topics | Runnable Code |
| :---: | :--- | :--- | :--- |
| 001 | [Introduction, Architecture, and Setup](001_Introduction_Architecture_and_Setup/001_Introduction_Architecture_and_Setup_English.md) | Tokio + Hyper + Tower stack, Axum vs Actix/Rocket/Loco, Axum 0.8 changes, `rustup`/Cargo setup | `examples/src/bin/001_hello_axum.rs` |
| 002 | [Routing, Methods, and Nesting](002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_English.md) | `Router`, `/{id}` & `/{*rest}` syntax, `nest`, `merge`, `fallback`, `/api/v1` versioning | `examples/src/bin/002_routing_and_nesting.rs` |
| 003 | [Extractors: Path, Query, Headers, and JSON](003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_English.md) | `FromRequestParts` vs `FromRequest` ordering rule, `Path`, `Query`, `HeaderMap`, `Json`, custom extractors | `examples/src/bin/003_extractors_and_custom.rs` |
| 004 | [Responses, Status Codes, and IntoResponse](004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_English.md) | `IntoResponse`, response tuples, headers, `Html`, `Redirect`, custom responses, `#[debug_handler]` | `examples/src/bin/004_responses_and_into_response.rs` |
| 005 | [State Management and Dependency Injection](005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_English.md) | `State<S>` vs `Extension<T>`, `Arc`, `FromRef` sub-state, `tokio::sync::RwLock`, trait-based DI | `examples/src/bin/005_state_and_from_ref.rs` |
| 006 | [Error Handling and Validation](006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_English.md) | Central `AppError` + `thiserror`, RFC 7807 `application/problem+json`, `AppJson<T>` rejections, domain validation | `examples/src/bin/006_error_handling_and_validation.rs` |
| 007 | [Tower Middleware and Layers](007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_English.md) | Tower `Service`/`Layer` execution order, `from_fn`, `from_fn_with_state`, `ServiceBuilder`, `tower-http` | `examples/src/bin/007_tower_middleware_and_layers.rs` |
| 008 | [Databases: PostgreSQL, SQLx, and SeaORM](008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_English.md) | `SQLx` compile-time checked queries & `PgPool`, `SeaORM` entities & relations, `Diesel`, Repository/UoW pattern | `examples/src/bin/008_repository_pattern_and_transactions.rs` |
| 009 | [Authentication, JWT, RBAC, and Security](009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_English.md) | Argon2id password hashing, JWT/HMAC tokens, `AuthUser` custom extractor, RBAC guards, CORS & OWASP headers | `examples/src/bin/009_auth_extractor_jwt_and_rbac.rs` |
| 010 | [Streaming, SSE, WebSockets, and Uploads](010_Streaming_SSE_WebSockets_and_Uploads/010_Streaming_SSE_WebSockets_and_Uploads_English.md) | `Body::from_stream`, Server-Sent Events (`Sse`), Axum 0.8 `WebSocketUpgrade` (`Utf8Bytes`/`Bytes`), chunked `Multipart` | `examples/src/bin/010_sse_and_streaming.rs` |
| 011 | [Observability: Tracing, Logging, and Metrics](011_Observability_Tracing_Logging_and_Metrics/011_Observability_Tracing_Logging_and_Metrics_English.md) | `tracing` + JSON `tracing-subscriber`, `#[instrument]`, `X-Request-ID`, `/health/live` & `/health/ready`, Prometheus | `examples/src/bin/011_tracing_health_and_metrics.rs` |
| 012 | [Testing Axum Applications](012_Testing_Axum_Applications/012_Testing_Axum_Applications_English.md) | `tower::ServiceExt::oneshot`, ephemeral `127.0.0.1:0` tests, trait mocks, middleware & extractor tests, `#[sqlx::test]` | `examples/src/bin/012_testing_patterns.rs` |
| 013 | [OpenAPI, Swagger, and Clean Architecture](013_OpenAPI_Swagger_and_Clean_Architecture/013_OpenAPI_Swagger_and_Clean_Architecture_English.md) | `utoipa` & Swagger UI, Hexagonal/Clean Architecture layers in Rust, Cargo workspace crate splitting | `examples/src/bin/013_clean_architecture_api.rs` |
| 014 | [Performance, Graceful Shutdown, and Deployment](014_Performance_Graceful_Shutdown_and_Deployment/014_Performance_Graceful_Shutdown_and_Deployment_English.md) | `with_graceful_shutdown`, `spawn_blocking`, avoiding mutex deadlocks, release profile LTO, `cargo-chef` Docker & Coolify | `examples/src/bin/014_graceful_shutdown_and_concurrency.rs` |
| 015 | [Capstone Project: Production Task API](015_Capstone_Project_Production_Task_API/015_Capstone_Project_Production_Task_API_English.md) | Complete multi-file Clean Architecture Axum 0.8 API with auth, RFC 7807, Tower layers, and integration tests | `projects/001_task_api/` ([README](projects/001_task_api/README_English.md)) |
| 016 | [Exercises, Solutions, and Troubleshooting](016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_English.md) | 12 progressive Axum 0.8 exercises, full model solutions, and compiler/runtime troubleshooting matrix | Chapters `001`–`015` + Capstone |

---

## Quick Run & Verification Commands

Run all commands from inside `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo test --workspace
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum
cmd /c cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
cmd /c cargo test --package task-api
```

### Linux / macOS

```bash
cargo test --workspace
cargo run --package axum-handbook-examples --bin 001_hello_axum
cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
cargo test --package task-api
```

See [RUNNING_English.md](RUNNING_English.md) for OS Rust installation, running examples in `--serve` live mode, and PostgreSQL/SQLx/SeaORM setup, and [VALIDATION_English.md](VALIDATION_English.md) for the exact build & test results verified on this machine.
