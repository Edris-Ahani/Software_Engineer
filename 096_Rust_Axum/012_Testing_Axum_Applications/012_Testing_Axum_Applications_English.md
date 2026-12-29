# Chapter 012: Testing Axum Applications

[Persian](012_Testing_Axum_Applications_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 011](../011_Observability_Tracing_Logging_and_Metrics/011_Observability_Tracing_Logging_and_Metrics_English.md) · [Next: Chapter 013](../013_OpenAPI_Swagger_and_Clean_Architecture/013_OpenAPI_Swagger_and_Clean_Architecture_English.md)

One of Axum's greatest architectural advantages is that an Axum `Router` is simply a standard Tower `Service<Request<Body>, Response = Response<Body>>`. That means you can execute **full HTTP route, extractor, middleware, and error-handling tests completely in memory—with zero TCP ports, zero port conflicts, and sub-millisecond latency**—and seamlessly upgrade to ephemeral socket tests (`127.0.0.1:0`) when you need to test real HTTP/1.1, WebSockets, or `ConnectInfo`.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Structure your application with a pure **`build_app(state: AppState) -> Router`** factory function so `main.rs` and every test suite share the exact same routing and middleware stack.
2. Write blazing-fast, portless integration tests using **`tower::ServiceExt::oneshot`** and `http_body_util::BodyExt`.
3. Write full end-to-end TCP/HTTP/WebSocket tests using **`tokio::net::TcpListener::bind("127.0.0.1:0")`** for parallel-safe ephemeral ports.
4. Mock repositories cleanly via dependency-injected traits (`Arc<dyn TaskRepository>`) without heavyweight mocking frameworks.
5. Run real PostgreSQL integration tests in isolation using **`#[sqlx::test]`**.

---

## 1. The Golden Rule of Testable Axum Apps: `build_app()`

Never build your `Router` inline inside `main()`. Extract router construction into a public library function (`src/app.rs` or `src/lib.rs`) that accepts `AppState`:

```rust
use axum::{Router, routing::get};

pub fn build_app(state: AppState) -> Router {
    Router::new()
        .route("/api/v1/tasks/{id}", get(get_task))
        .with_state(state)
    // Attach the exact same Tower middleware layers used in production!
}
```

Because `main.rs` only loads configuration, connects pools, calls `build_app(state)`, and runs `axum::serve`, your integration tests exercise 100% of your real routing, extractors, JSON deserialization, RFC 7807 error formatting, and Tower middleware!

---

## 2. Portless In-Memory Tests with `tower::ServiceExt::oneshot`

For 90% of API tests (CRUD, auth rejections, validation errors, CORS headers, request IDs), `tower::ServiceExt::oneshot` is unbeatable: it invokes the `Router` directly in memory without opening a socket.

```rust
use axum::{
    body::Body,
    http::{Method, Request, StatusCode, header},
};
use http_body_util::BodyExt; // for `.collect()`
use serde_json::{Value, json};
use tower::ServiceExt; // for `.oneshot()`

async fn read_json(body: Body) -> Value {
    let bytes = body.collect().await.expect("body collection").to_bytes();
    serde_json::from_slice(&bytes).expect("valid JSON response")
}

#[tokio::test]
async fn create_and_fetch_task_in_memory() {
    let app = build_app(AppState::in_memory_for_tests());

    // IMPORTANT: `.oneshot()` consumes the Router, so clone it for multiple requests!
    let create_req = Request::builder()
        .method(Method::POST)
        .uri("/api/v1/tasks")
        .header(header::CONTENT_TYPE, "application/json")
        .body(Body::from(json!({ "title": "Write tests" }).to_string()))
        .unwrap();

    let create_res = app.clone().oneshot(create_req).await.unwrap();
    assert_eq!(create_res.status(), StatusCode::CREATED);

    let created = read_json(create_res.into_body()).await;
    let id = created["id"].as_str().expect("id field");

    // Second request reuses the SAME underlying AppState (Arc-backed)
    let get_req = Request::builder()
        .method(Method::GET)
        .uri(format!("/api/v1/tasks/{id}"))
        .body(Body::empty())
        .unwrap();

    let get_res = app.oneshot(get_req).await.unwrap();
    assert_eq!(get_res.status(), StatusCode::OK);
    let fetched = read_json(get_res.into_body()).await;
    assert_eq!(fetched["title"], "Write tests");
}
```

### Why `app.clone().oneshot(...)` Works Without Copying Data

`Router` is cheaply cloneable (`Arc`-backed internally) and your `AppState` wraps repositories/pools in `Arc`. Therefore `app.clone().oneshot(...)` shares the **exact same state** across sequential or concurrent requests in the same test while keeping every `#[tokio::test]` isolated from other tests!

---

## 3. Ephemeral Socket Tests (`127.0.0.1:0`) for Full Network Stack

Use a real TCP listener bound to port `0` (the OS picks a guaranteed free ephemeral port, so `cargo test` runs dozens of tests in parallel without `AddrInUse` collisions) whenever you need to test:
- WebSocket upgrades (`tokio-tungstenite`)
- SSE streaming chunks over real HTTP
- `ConnectInfo<SocketAddr>` extraction (`app.into_make_service_with_connect_info::<SocketAddr>()`)
- Real HTTP client behavior (`reqwest`)

```rust
use std::net::SocketAddr;
use tokio::net::TcpListener;

pub async fn spawn_test_server(app: axum::Router) -> SocketAddr {
    let listener = TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind ephemeral port");
    let addr = listener.local_addr().expect("local_addr");

    tokio::spawn(async move {
        axum::serve(
            listener,
            app.into_make_service_with_connect_info::<SocketAddr>(),
        )
        .await
        .expect("test server failed");
    });

    addr
}
```

> **Note:** In unit/integration tests, when the `#[tokio::test]` runtime drops at the end of the test function, the background spawned server task is automatically torn down. For cleaner teardown in graceful-shutdown tests, pass a `tokio::sync::oneshot::Sender<()>` to `.with_graceful_shutdown(...)`.

---

## 4. Trait-Based Mocking & Testing Extractors / Middleware

Instead of coupling handlers directly to `PgPool`, inject a repository trait (`Arc<dyn TaskRepository>`). In tests, supply either a fast `InMemoryTaskRepo` (preferred for state-based tests) or a `FailingTaskRepo` that deterministically returns `RepoError::Unavailable` so you can verify that your API returns `503 Service Unavailable` or RFC 7807 `500` without leaking SQL internals!

### Testing a Custom Extractor in Isolation

You can test `FromRequestParts` directly without even mounting a `Router`—or mount a 3-line dummy route:

```rust
#[tokio::test]
async fn admin_extractor_rejects_viewer_with_403() {
    let state = AppState::for_tests();
    let viewer_token = state.jwt.issue("user-42", Role::Viewer).unwrap();

    let app = axum::Router::new()
        .route("/admin-only", axum::routing::get(|_: AdminUser| async { "ok" }))
        .with_state(state);

    let req = Request::builder()
        .uri("/admin-only")
        .header(header::AUTHORIZATION, format!("Bearer {viewer_token}"))
        .body(Body::empty())
        .unwrap();

    let res = app.oneshot(req).await.unwrap();
    assert_eq!(res.status(), StatusCode::FORBIDDEN);
}
```

---

## 5. Real PostgreSQL Integration Tests with `#[sqlx::test]`

In-memory fakes verify business logic and HTTP contracts, but they never catch broken SQL syntax, missing unique indexes, `ON DELETE CASCADE` rules, or Postgres constraint violations. **`#[sqlx::test]`** solves database test isolation elegantly:

```rust
#[sqlx::test(migrations = "./migrations")]
async fn unique_email_constraint_maps_to_409_conflict(pool: sqlx::PgPool) {
    // SQLx automatically creates a fresh temporary database, runs all migrations,
    // injects the pool, and drops the database when the test passes!
    let app = build_app(AppState::from_pool(pool));

    let payload = json!({ "email": "alice@example.com", "password": "StrongPassword123!" });

    let first = app
        .clone()
        .oneshot(post_json("/api/v1/users", &payload))
        .await
        .unwrap();
    assert_eq!(first.status(), StatusCode::CREATED);

    let duplicate = app
        .oneshot(post_json("/api/v1/users", &payload))
        .await
        .unwrap();
    assert_eq!(duplicate.status(), StatusCode::CONFLICT);
}
```

### Recommended Testing Pyramid for Axum Services

| Layer | Tooling | Speed | What It Proves |
| :--- | :--- | :--- | :--- |
| **Domain Unit Tests** | `#[test]` | Microseconds | Pure validation, pricing, state transitions, error mapping |
| **HTTP Contract Tests** | `#[tokio::test]` + `ServiceExt::oneshot` + `InMemoryRepo` | < 2 ms | Routing, extractors, auth/RBAC, RFC 7807 errors, middleware headers |
| **DB Integration Tests** | `#[sqlx::test]` | 50–200 ms | Real SQL queries, migrations, transactions, Postgres constraints |
| **E2E Socket / Streaming** | `TcpListener::bind("127.0.0.1:0")` | 5–50 ms | WebSockets, SSE chunk delivery, graceful shutdown, `ConnectInfo` |

---

## Runnable Example

Inspect and run the chapter's executable example: [012_testing_patterns.rs](../examples/src/bin/012_testing_patterns.rs).

This example demonstrates:
- `build_app()` architecture with trait-based dependency injection (`InMemoryRepo` and fault-injecting `FailingRepo`).
- `tower::ServiceExt::oneshot` contract tests (201, 200, 404, 422, 500 error mapping).
- Real ephemeral `TcpListener::bind("127.0.0.1:0")` HTTP test.

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 012_testing_patterns
cmd /c cargo test --workspace
```

### Linux / macOS

```bash
cargo run --package axum-handbook-examples --bin 012_testing_patterns
cargo test --workspace
```

---

## Common Mistakes & Pitfalls

1. **Hardcoding port `3000` in integration tests:** `cargo test` runs tests concurrently in multiple threads; hardcoding a fixed port causes flaky `Address already in use` failures. Always use `oneshot` or bind `127.0.0.1:0`.
2. **Forgetting `.clone()` before `.oneshot()`:** `oneshot` consumes `self` by value. Clone the `Router` (`app.clone().oneshot(...)`) whenever a test sends multiple requests.
3. **Testing handlers by calling the Rust function directly instead of routing through `Router`:** Calling `create_task(State(s), Json(p)).await` bypasses path parsing, JSON deserialization rejections, middleware layers, and `IntoResponse` status codes. Always prefer `oneshot` through `build_app()`.
4. **Sharing mutable global state across tests:** Never store test state in a `static OnceLock<...>` shared between tests—construct a fresh `AppState` inside each test so tests remain deterministic and parallelizable.
5. **Skipping negative & fault-injection tests:** Always test invalid JSON, missing auth headers, wrong roles, unknown IDs, and simulated repository errors to ensure your `AppError` never leaks internal stack/SQL strings.

---

## Mini Practice Exercises

1. **Test Helper Builder:** Write a reusable `TestClient` struct wrapping `Router` with `.get(uri)`, `.post_json(uri, &body)`, and `.with_bearer(token)` helper methods that return `(StatusCode, HeaderMap, serde_json::Value)`.
2. **Fault-Injection Test:** Implement a `FailingTaskRepo` that always returns `Err(RepoError::DatabaseDown)` and assert that `GET /api/v1/tasks` returns `503 Service Unavailable` with `Content-Type: application/problem+json` and zero database error details leaked in the body.
3. **Middleware Regression Test:** Write a `oneshot` test proving that when a client sends `X-Request-ID: custom-trace-123`, the response echoes the exact same `X-Request-ID: custom-trace-123`, and when omitted, the server generates a valid UUID v4.
