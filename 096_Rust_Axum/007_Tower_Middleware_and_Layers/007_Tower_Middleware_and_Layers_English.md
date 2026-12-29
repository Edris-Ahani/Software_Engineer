# Chapter 007: Tower Middleware and Layers

[Persian](007_Tower_Middleware_and_Layers_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 006: Error Handling and Validation](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_English.md) · [Next: Chapter 008 — Databases: PostgreSQL, SQLx, and SeaORM →](../008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Understand Tower's **`Service<Request>`** and **`Layer<S>`** abstractions and how Axum builds its entire middleware pipeline on top of them.
2. Reason accurately about **middleware execution order** (`.layer()` bottom-to-top vs. `ServiceBuilder` top-to-bottom) and the difference between **`.layer()`** and **`.route_layer()`**.
3. Write concise, stateful Axum middleware with **`axum::middleware::from_fn`** and **`axum::middleware::from_fn_with_state`**.
4. Assemble a production-grade **`tower-http`** middleware stack (Tracing, Request ID, CORS, Timeouts, Compression, Panic Recovery, and Body Limits).

---

## 1. Tower's Mental Model: `Service` and `Layer`

Axum does **not** define a proprietary middleware trait. Instead, an Axum `Router` implements `tower::Service<http::Request<Body>>`, and every middleware is a `tower::Layer<S>` that wraps an inner `Service` to produce a new `Service`:

```text
Incoming HTTP Request
        │
        ▼
┌─────────────────── Outer Layer (e.g. TraceLayer / RequestId) ───────────────────┐
│                                                                                 │
│  ┌──────────────── Middle Layer (e.g. Timeout / CORS / Compression) ─────────┐  │
│  │                                                                           │  │
│  │   ┌──────────── Inner Route Layer (e.g. Auth Guard / Rate Limit) ─────┐   │  │
│  │   │                                                                   │   │  │
│  │   │                     Axum Router & Handler                         │   │  │
│  │   │                                                                   │   │  │
│  │   └───────────────────────────────┬───────────────────────────────────┘   │  │
│  │                                   │ Response                              │  │
│  └───────────────────────────────────┼───────────────────────────────────────┘  │
│                                      │                                          │
└──────────────────────────────────────┼──────────────────────────────────────────┘
                                       ▼
                           Outgoing HTTP Response
```

Because middleware follows this **onion model**, every layer gets two hooks:
1. **Before `next.run(request).await`:** inspect/mutate headers, insert per-request extensions, enforce timeouts/auth, or short-circuit early with an error response.
2. **After `next.run(request).await`:** measure elapsed duration, inject response headers (`X-Response-Time-Ms`, security headers), compress the response body, or emit structured access logs.

---

## 2. Mastering Layer Execution Order (The #1 Pitfall!)

### 2.1 Chaining `.layer(...)` Runs Bottom-to-Top

Each `.layer(...)` wraps everything *above* it. Therefore, **the LAST `.layer(...)` runs FIRST on incoming requests**:

```rust
// Execution order for REQUEST:  layer_3 -> layer_2 -> layer_1 -> handler
// Execution order for RESPONSE: handler -> layer_1 -> layer_2 -> layer_3
let app = Router::new()
    .route("/", get(handler))
    .layer(layer_1)
    .layer(layer_2)
    .layer(layer_3);
```

### 2.2 `tower::ServiceBuilder` Runs Top-to-Bottom (Recommended!)

To avoid mental inversion bugs, compose multiple layers inside `tower::ServiceBuilder` — it applies layers in intuitive **top-to-bottom reading order**:

```rust
use std::time::Duration;
use axum::{Router, http::StatusCode, routing::get};
use tower::ServiceBuilder;
use tower_http::{
    catch_panic::CatchPanicLayer,
    compression::CompressionLayer,
    timeout::TimeoutLayer,
    trace::TraceLayer,
};

pub fn build_layered_app() -> Router {
    Router::new()
        .route("/ping", get(|| async { "pong" }))
        .layer(
            ServiceBuilder::new()
                // 1st on request (outermost), last on response:
                .layer(CatchPanicLayer::new())
                // 2nd: log full lifecycle including timeouts & panics
                .layer(TraceLayer::new_for_http())
                // 3rd: compress outgoing responses
                .layer(CompressionLayer::new())
                // 4th (innermost): cancel slow handlers after 10 seconds
                .layer(TimeoutLayer::with_status_code(
                    StatusCode::REQUEST_TIMEOUT,
                    Duration::from_secs(10),
                )),
        )
}
```

### 2.3 `.layer()` vs. `.route_layer()`

| Method | Runs on Matched Routes | Runs on `404` / `fallback` | Typical Use Case |
| :--- | :---: | :---: | :--- |
| **`.layer(...)`** | Yes | **Yes** | Request IDs, Tracing, CORS, Panic Recovery, Global Timeouts |
| **`.route_layer(...)`** | Yes | **No** | Auth guards, RBAC checks, route-specific rate limits (avoids returning `401` for non-existent `/favicon.ico` or `404` paths) |

> **Important:** Both `.layer(...)` and `.route_layer(...)` only wrap routes that were registered **before** the call. Routes added *after* `.route_layer(...)` are unaffected — which makes scoping auth middleware to protected route groups clean and explicit!

---

## 3. Writing Custom Middleware with `from_fn` and `from_fn_with_state`

For 95% of application-specific middleware, you do **not** need to hand-write a verbose `tower::Service` struct with `Pin<Box<dyn Future>>`. Use `axum::middleware::from_fn` or `from_fn_with_state`:

### 3.1 Request Timing & Correlation Middleware (`from_fn`)

```rust
use std::time::Instant;
use axum::{
    extract::Request,
    http::{HeaderName, HeaderValue},
    middleware::Next,
    response::Response,
};

pub async fn timing_middleware(request: Request, next: Next) -> Response {
    let start = Instant::now();

    // Forward request down the middleware stack and into the handler
    let mut response = next.run(request).await;

    let elapsed_ms = start.elapsed().as_millis();
    if let Ok(value) = HeaderValue::from_str(&elapsed_ms.to_string()) {
        response
            .headers_mut()
            .insert(HeaderName::from_static("x-response-time-ms"), value);
    }

    response
}
```

### 3.2 Stateful API-Key Guard Middleware (`from_fn_with_state`)

Middleware functions can run **any Axum extractors** (like `State<S>` and `HeaderMap`) before `request: Request, next: Next`, and can short-circuit by returning an error response without calling `next.run(...)`:

```rust
use std::sync::Arc;
use axum::{
    Json, Router,
    extract::{Request, State},
    http::{HeaderMap, StatusCode},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::get,
};
use serde_json::json;

#[derive(Clone)]
pub struct SecurityState {
    pub api_key: Arc<str>,
}

#[derive(Clone, Debug)]
pub struct RequestActor {
    pub role: &'static str,
}

pub async fn api_key_guard(
    State(state): State<SecurityState>,
    headers: HeaderMap,
    mut request: Request,
    next: Next,
) -> Response {
    let provided = headers.get("x-api-key").and_then(|v| v.to_str().ok());

    if provided != Some(state.api_key.as_ref()) {
        return (
            StatusCode::UNAUTHORIZED,
            Json(json!({
                "error": "unauthorized",
                "message": "Missing or invalid X-API-Key header"
            })),
        )
            .into_response();
    }

    // Attach request-scoped context for downstream handlers via Extensions
    request
        .extensions_mut()
        .insert(RequestActor { role: "service" });

    next.run(request).await
}

pub fn protected_router(state: SecurityState) -> Router {
    let protected = Router::new()
        .route("/secret", get(|| async { "top secret payload" }))
        .route_layer(middleware::from_fn_with_state(state.clone(), api_key_guard));

    Router::new()
        .route("/public", get(|| async { "open endpoint" }))
        .merge(protected)
        .layer(middleware::from_fn(timing_middleware))
        .with_state(state)
}
```

---

## 4. Essential `tower-http` Layers for Production APIs

The official `tower-http` crate (version `0.6` for Axum 0.8 / `http 1.x`) ships battle-tested layers:

| Layer | Purpose | Key Production Note |
| :--- | :--- | :--- |
| `CatchPanicLayer` | Converts handler panics into HTTP `500` instead of dropping TCP sockets | Place outermost so `TraceLayer` can still log it if placed outside |
| `SetRequestIdLayer` + `PropagateRequestIdLayer` | Generates `X-Request-ID` (UUID) and copies it to the HTTP response | Place *before* `TraceLayer` so logs include the request ID |
| `TraceLayer::new_for_http()` | Emits structured `tracing` spans for requests, latency, and failures | Customize `make_span_with` to attach `request_id` and `matched_path` |
| `CorsLayer` | Enforces browser Cross-Origin Resource Sharing policies | Never combine `allow_origin(Any)` with `allow_credentials(true)` |
| `TimeoutLayer` | Cancels stuck async handlers after a bounded SLA duration | Returns `408 Request Timeout` (or custom status); cancels the handler Future |
| `CompressionLayer` | Transparent `gzip` / `br` / `zstd` response compression | Negotiates automatically via `Accept-Encoding` |
| `RequestBodyLimitLayer` / `DefaultBodyLimit` | Prevents memory exhaustion from huge payloads | Apply globally and relax only on streaming upload routes |
| `SensitiveHeadersLayer` | Redacts `Authorization` / `Cookie` from debug logs | Essential for PCI/SOC2/GDPR log hygiene |

---

## 5. When Should You Write a Raw `tower::Layer` + `tower::Service`?

Use **`axum::middleware::from_fn`** for 95% of your app middleware. Drop down to implementing `tower::Layer<S>` and `tower::Service<Request>` directly only when:
- You are publishing a **framework-agnostic library crate** that must work across Axum, Tonic (gRPC), and Hyper without depending on `axum`.
- You need **backpressure control** via `Service::poll_ready` (e.g., distributed token-bucket rate limiters or concurrency semaphores that shed load before buffering the request).

---

## 6. Runnable Example

The companion example demonstrates `ServiceBuilder` layer ordering, `from_fn` response-timing middleware (`X-Response-Time-Ms`), `from_fn_with_state` API-key protection via `.route_layer(...)`, request-scoped `Extensions` injection, and middleware order tracing.

- **Source File:** [007_tower_middleware_and_layers.rs](../examples/src/bin/007_tower_middleware_and_layers.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 007: Tower Middleware & Layers ===
GET /public               -> 200 OK | x-response-time-ms present
GET /secret (no key)      -> 401 Unauthorized | x-response-time-ms present
GET /secret (valid key)   -> 200 OK | actor injected via Extension
GET /does-not-exist       -> 404 Not Found (route_layer did NOT turn 404 into 401)
All Chapter 007 self-tests passed!
```

---

## 7. Common Mistakes & Pitfalls

1. **Inverted layer ordering with `.layer(a).layer(b)`:**
   - **Symptom:** `TraceLayer` does not see `X-Request-ID`, or `CorsLayer` fails to attach headers on `401` auth rejections because `CorsLayer` was placed *inside* auth!
   - **Fix:** Always use `ServiceBuilder` (top-to-bottom order) and put `CorsLayer` *outside* authentication layers so browsers can read `401`/`403` error responses.
2. **Using `.layer(auth)` on the whole router instead of `.route_layer(auth)` on a protected sub-router:**
   - **Symptom:** Requests to `/health` or unknown `404` URLs unexpectedly fail with `401 Unauthorized`.
   - **Fix:** Keep public routes separate and apply auth with `.route_layer(...)` only to protected sub-routers.
3. **Mutating or consuming the request body inside middleware and forgetting to reconstruct it:**
   - **Symptom:** Downstream `Json<T>` handler receives an empty body!
   - **Fix:** If middleware must inspect the body (e.g., HMAC verification), either convert it into a custom `FromRequest` extractor (preferable!) or split the request into `(parts, body)`, buffer the bytes with a size limit, inspect them, and rebuild `Request::from_parts(parts, Body::from(bytes))`.
4. **Using `tower::timeout::TimeoutLayer` directly without `HandleErrorLayer`:**
   - **Symptom:** Compiler error because `tower::timeout::TimeoutLayer` produces a `BoxError` instead of `Infallible` (which Axum routers require).
   - **Fix:** Prefer **`tower_http::timeout::TimeoutLayer::with_status_code(...)`**, which returns an HTTP `Response` directly with `Error = Infallible`!

---

## 8. Practice Exercises

1. **Execution Order Probe:** Create two middlewares `layer_a` and `layer_b` that append `"A"` and `"B"` to a custom response header `X-Order` before and after `next.run(req).await`. Attach them via `ServiceBuilder::new().layer(a).layer(b)` and assert the exact header sequence in a test.
2. **Per-IP Token-Bucket / Concurrency Guard:** Add a middleware using `Arc<tokio::sync::Semaphore>` with 2 permits that calls `try_acquire_owned()` and immediately returns `429 Too Many Requests` with `Retry-After: 1` when saturated.
3. **Security Headers Layer:** Write a `from_fn` middleware that injects `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer` onto every outgoing response.

---

[← Chapter 006](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 008 — Databases: PostgreSQL, SQLx, and SeaORM →](../008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_English.md)
