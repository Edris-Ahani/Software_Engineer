# Validation and Verification Report (`096_Rust_Axum`)

[Persian](VALIDATION_Persian.md) · [Handbook Index](README_English.md) · [Execution Guide](RUNNING_English.md)

This report records the exact commands executed on this machine, their verified outcomes, and checks intentionally not executed locally.

---

## 1. Environment Verified

- **OS:** Windows (`cmd /c` execution)
- **Rust Compiler & Cargo:** `rustc 1.101.0` / `cargo 1.101.0` (Edition `2024`, resolver `3`)
- **Key Workspace Crates Verified:** `axum 0.8.9`, `tower 0.5.3`, `tower-http 0.6.11`, `tokio 1.55.1`, `serde 1.0.230`, `serde_json 1.0.157`, `tracing 0.1.45`, `tracing-subscriber 0.3.24`, `thiserror 2.0.27`, `http-body-util 0.1.5`, `uuid 1.30.0`

---

## 2. Commands Executed and Verified

All commands below were executed from `096_Rust_Axum/`:

| Check | Exact Command Executed | Result |
| :--- | :--- | :--- |
| Full Workspace Type-Check & Lint Check | `cmd /c cargo check --workspace --all-targets` | **PASS** — `0` errors, `0` compiler warnings |
| Full Workspace Automated Test Suite (14 example binary tests + 5 Capstone integration tests) | `cmd /c cargo test --workspace` | **PASS** — `19 passed, 0 failed, 0 ignored` |
| All 14 Runnable Example Binaries (`001_hello_axum` through `014_graceful_shutdown_and_concurrency`) | `cmd /c cargo run --quiet --package axum-handbook-examples --bin <name>` | **PASS** — `14/14` exited with code `0` and verified all in-process `oneshot` / ephemeral TCP HTTP assertions |
| Documentation & Repository Hygiene Audit | Automated audit of all 42 Markdown files and 30 `.rs`/`.toml` files | **PASS** — `0` missing bilingual pairs, `0` missing `<div dir="rtl">` wrappers on Persian files, `0` Persian characters in `.rs`/`.toml` files or fenced code blocks, `0` broken relative links |

---

## 3. Checks Not Executed Locally

- **Persistent `--serve` / `cargo run --package task-api` server loops:** Not kept running as blocking daemons to comply with non-blocking execution rules; all routes, Tower middleware layers, extractors, streaming/SSE, and graceful shutdown (`with_graceful_shutdown`) were verified via `tower::ServiceExt::oneshot` and ephemeral `127.0.0.1:0` TCP servers.
- **Live external PostgreSQL (`SQLx` / `SeaORM` / `Diesel`) and Docker/Coolify deployments:** Production PostgreSQL connection pools, compile-time checked `sqlx::query_as!`, `SeaORM` entities, `utoipa` Swagger UI, and `cargo-chef` multi-stage Dockerfiles are covered thoroughly in Chapters 008, 013, and 014 as production reference blueprints without requiring a live PostgreSQL instance during automated verification.
