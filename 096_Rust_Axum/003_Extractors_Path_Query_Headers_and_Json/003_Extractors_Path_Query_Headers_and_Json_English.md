# Chapter 003: Extractors: Path, Query, Headers, and JSON

[Persian](003_Extractors_Path_Query_Headers_and_Json_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 002: Routing, Methods, and Nesting](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_English.md) · [Next: Chapter 004 — Responses, Status Codes, and IntoResponse →](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Distinguish **`FromRequestParts`** from **`FromRequest`** and apply Axum's strict extractor ordering rule without compiler errors.
2. Extract strongly typed inputs with **`Path<T>`**, **`Query<T>`**, **`HeaderMap`**, **`Json<T>`**, **`Form<T>`**, and **`Bytes`**.
3. Handle optional and fallible inputs safely with **Axum 0.8's `OptionalFromRequestParts` / `OptionalFromRequest`** (`Option<T>`) and `Result<T, E>`.
4. Implement custom extractors using **native Axum 0.8 `async fn` traits** (zero `#[async_trait]` boilerplate).

---

## 1. The Two Extractor Traits: `FromRequestParts` vs. `FromRequest`

An **extractor** is any type passed as an argument to an Axum handler that parses data from the incoming `http::Request`. Every extractor implements one of two traits:

```text
http::Request<Body>
 ├── Parts (non-consuming, shared across all extractors)
 │    ├── Method, Uri, Version
 │    ├── HeaderMap
 │    └── Extensions (matched path params, middleware data)
 │    ==> Extracted via `FromRequestParts<S>` (0..N per handler)
 │
 └── Body (streaming byte payload, consumed ONCE)
      ==> Extracted via `FromRequest<S>` (0 or 1 per handler — MUST BE LAST)
```

### The Golden Ordering Rule

- You can use **as many `FromRequestParts` extractors as you want** in any order (up to 16 arguments per handler). Examples: `Path<T>`, `Query<T>`, `HeaderMap`, `Method`, `Uri`, `State<S>`, `Extension<T>`.
- You can use **at most ONE `FromRequest` (body-consuming) extractor**, and it **MUST be the final parameter** of the handler function. Examples: `Json<T>`, `Form<T>`, `String`, `Bytes`, `Multipart`, `Request`.
- If you violate this rule, Axum rejects the handler at **compile time** — preventing runtime double-read bugs on streaming HTTP bodies.

---

## 2. Core Built-in Extractors

### 2.1 `Path<T>` — Dynamic URL Parameters

`Path<T>` deserializes parameters defined with `/{param}` in your route pattern via `serde::Deserialize`:

```rust
use axum::{Json, Router, extract::Path, routing::get};
use serde::Deserialize;
use serde_json::{Value, json};

#[derive(Deserialize)]
struct OrderPath {
    tenant_id: String,
    order_id: u64,
}

// Single parameter
async fn get_user(Path(user_id): Path<u64>) -> Json<Value> {
    Json(json!({ "user_id": user_id }))
}

// Multiple parameters via named struct (recommended for readability & safety)
async fn get_tenant_order(Path(params): Path<OrderPath>) -> Json<Value> {
    Json(json!({
        "tenant_id": params.tenant_id,
        "order_id": params.order_id,
    }))
}

pub fn path_router() -> Router {
    Router::new()
        .route("/users/{id}", get(get_user))
        .route("/tenants/{tenant_id}/orders/{order_id}", get(get_tenant_order))
}
```

> **Senior Tip:** Prefer a named `#[derive(Deserialize)] struct` over a tuple `Path<(String, u64)>` whenever a route has 2+ parameters. Tuples rely on positional order and silently break if someone reorders segments in the route string; structs bind by field name.

### 2.2 `Query<T>` — Query String Parameters

`Query<T>` parses `?page=2&limit=25&sort=created_at` using `serde_urlencoded`:

```rust
use axum::{Json, extract::Query};
use serde::{Deserialize, Serialize};

fn default_page() -> u32 {
    1
}

fn default_limit() -> u32 {
    20
}

#[derive(Debug, Deserialize, Serialize)]
pub struct Pagination {
    #[serde(default = "default_page")]
    pub page: u32,
    #[serde(default = "default_limit")]
    pub limit: u32,
    pub search: Option<String>,
}

pub async fn list_articles(Query(pagination): Query<Pagination>) -> Json<Pagination> {
    Json(pagination)
}
```

> **Limitation of `serde_urlencoded`:** Repeated keys like `?tag=rust&tag=axum` into a `Vec<String>` are not supported by `serde_urlencoded` out of the box. For complex nested or repeated query arrays, use `axum_extra::extract::Query` (backed by `serde_html_form`).

### 2.3 `HeaderMap` and Typed Headers

`HeaderMap` gives zero-copy access to all HTTP headers:

```rust
use axum::{
    Json,
    http::{HeaderMap, header},
};
use serde_json::{Value, json};

pub async fn inspect_headers(headers: HeaderMap) -> Json<Value> {
    let user_agent = headers
        .get(header::USER_AGENT)
        .and_then(|v| v.to_str().ok())
        .unwrap_or("unknown");

    let request_id = headers
        .get("x-request-id")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("none");

    Json(json!({
        "user_agent": user_agent,
        "request_id": request_id,
    }))
}
```

### 2.4 `Json<T>` — Request Body Deserialization

`Json<T>` verifies that the `Content-Type` header is `application/json` (or `+json`), buffers the body up to the configured limit (**default: 2 MiB** in Axum), and deserializes into `T: DeserializeOwned`:

```rust
use axum::{
    Json,
    extract::{Path, Query},
    http::{HeaderMap, StatusCode},
};
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
pub struct UpdateProfileQuery {
    #[serde(default)]
    pub dry_run: bool,
}

#[derive(Deserialize)]
pub struct UpdateProfilePayload {
    pub display_name: String,
    pub bio: Option<String>,
}

#[derive(Serialize)]
pub struct UpdateProfileResponse {
    pub user_id: u64,
    pub display_name: String,
    pub dry_run: bool,
    pub trace_id: String,
}

/// Notice the ordering: Path, Query, HeaderMap (all FromRequestParts)
/// come FIRST; Json (FromRequest) MUST be LAST.
pub async fn update_profile(
    Path(user_id): Path<u64>,
    Query(query): Query<UpdateProfileQuery>,
    headers: HeaderMap,
    Json(payload): Json<UpdateProfilePayload>,
) -> (StatusCode, Json<UpdateProfileResponse>) {
    let trace_id = headers
        .get("x-request-id")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("generated-id")
        .to_owned();

    (
        StatusCode::OK,
        Json(UpdateProfileResponse {
            user_id,
            display_name: payload.display_name,
            dry_run: query.dry_run,
            trace_id,
        }),
    )
}
```

---

## 3. Optional and Fallible Extraction in Axum 0.8

A major ergonomic upgrade in **Axum 0.8** is the introduction of `OptionalFromRequestParts` and `OptionalFromRequest`:

- **Before Axum 0.8:** Wrapping an extractor in `Option<T>` swallowed *every* rejection — meaning malformed JSON or an expired auth token silently became `None`!
- **In Axum 0.8:** `Option<T>` only succeeds with `None` when the input is genuinely *absent* (for example, no request body or missing optional header). If the client sends invalid JSON, Axum still returns `400`/`422` immediately!
- **Explicit error handling with `Result<T, T::Rejection>`:** If a handler wants to inspect the exact rejection error itself instead of short-circuiting, wrap the extractor in `Result<Json<Payload>, JsonRejection>`.

```rust
use axum::{
    Json,
    extract::rejection::JsonRejection,
    http::StatusCode,
    response::IntoResponse,
};
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
pub struct DraftPayload {
    pub title: String,
}

pub async fn create_draft(
    payload: Result<Json<DraftPayload>, JsonRejection>,
) -> impl IntoResponse {
    match payload {
        Ok(Json(draft)) => (
            StatusCode::CREATED,
            Json(json!({ "created_title": draft.title })),
        ),
        Err(rejection) => (
            rejection.status(),
            Json(json!({
                "error": "invalid_json_payload",
                "detail": rejection.body_text(),
            })),
        ),
    }
}
```

---

## 4. Writing Custom Extractors (Axum 0.8 Native Async Traits)

Custom extractors are one of Axum's greatest superpowers. They eliminate repetitive boilerplate (parsing tenant headers, extracting correlation IDs, verifying JWTs, enforcing validation) directly in handler signatures.

In **Axum 0.8**, `FromRequestParts` and `FromRequest` use native `async fn` in traits — **do NOT use `#[async_trait]`**.

### Example: Custom `TenantContext` (`FromRequestParts`)

```rust
use axum::{
    Json,
    extract::FromRequestParts,
    http::{StatusCode, request::Parts},
    response::{IntoResponse, Response},
};
use serde_json::json;

#[derive(Debug, Clone)]
pub struct TenantContext {
    pub tenant_id: String,
    pub request_id: String,
}

pub struct TenantRejection {
    message: &'static str,
}

impl IntoResponse for TenantRejection {
    fn into_response(self) -> Response {
        (
            StatusCode::BAD_REQUEST,
            Json(json!({
                "error": "missing_tenant_header",
                "message": self.message
            })),
        )
            .into_response()
    }
}

impl<S> FromRequestParts<S> for TenantContext
where
    S: Send + Sync,
{
    type Rejection = TenantRejection;

    async fn from_request_parts(
        parts: &mut Parts,
        _state: &S,
    ) -> Result<Self, Self::Rejection> {
        let tenant_id = parts
            .headers
            .get("x-tenant-id")
            .and_then(|v| v.to_str().ok())
            .map(str::trim)
            .filter(|v| !v.is_empty())
            .ok_or(TenantRejection {
                message: "Header 'X-Tenant-Id' is required and must be non-empty UTF-8",
            })?
            .to_owned();

        let request_id = parts
            .headers
            .get("x-request-id")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("unspecified")
            .to_owned();

        Ok(Self {
            tenant_id,
            request_id,
        })
    }
}
```

Now any handler can simply declare `tenant: TenantContext` in its parameter list, and Axum automatically enforces header presence, runs validation before the handler executes, and returns a clean `400 Bad Request` JSON error if missing!

---

## 5. Controlling Request Body Limits

By default, Axum limits `Json`, `String`, `Bytes`, and `Form` extractors to **2 MiB** (`DefaultBodyLimit`) to protect your server from Out-Of-Memory (OOM) denial-of-service attacks. You can tighten or relax this limit per route:

```rust
use axum::{Router, extract::DefaultBodyLimit, routing::post};

pub fn upload_limited_router() -> Router {
    Router::new()
        // Restrict JSON endpoint to 64 KiB
        .route("/api/v1/comments", post(|| async { "ok" }))
        .layer(DefaultBodyLimit::max(64 * 1024))
}
```

---

## 6. Runnable Example

The companion example demonstrates `Path<T>`, `Query<T>`, `HeaderMap`, `Json<T>`, `Result<Json<T>, JsonRejection>`, and a native Axum 0.8 custom `FromRequestParts` extractor (`TenantContext`).

- **Source File:** [003_extractors_and_custom.rs](../examples/src/bin/003_extractors_and_custom.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 003_extractors_and_custom
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 003_extractors_and_custom
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 003_extractors_and_custom -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 003_extractors_and_custom -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 003: Extractors & Custom FromRequestParts ===
GET  /users/42?page=2&limit=10          -> 200 OK
POST /tenants/acme/orders (valid)       -> 201 Created
POST /tenants/acme/orders (no header)   -> 400 Bad Request
POST /tenants/acme/orders (bad json)    -> 400 Bad Request
All Chapter 003 self-tests passed!
```

---

## 7. Common Mistakes & Pitfalls

1. **Placing `Json<T>` before `Path<T>` or `State<S>`:**
   - **Symptom:** Cryptic compiler error: `the trait bound fn(...): Handler<_, _> is not satisfied`.
   - **Fix:** Always place body-consuming extractors (`Json`, `Form`, `String`, `Bytes`) as the **last parameter**, and add `#[axum::debug_handler]` during development for clear diagnostics.
2. **Using two body-consuming extractors in the same handler (`body: String, Json(data): Json<MyType>`):**
   - **Symptom:** Fails to compile because the HTTP body stream can only be consumed once.
   - **Fix:** Extract `Bytes` (or write a single custom `FromRequest` extractor that reads `Bytes` once, verifies a webhook HMAC signature, and then runs `serde_json::from_slice`).
3. **Forgetting `Content-Type: application/json` in client requests:**
   - **Symptom:** Axum responds with `415 Unsupported Media Type` before JSON parsing even starts.
   - **Fix:** Always send `-H "Content-Type: application/json"` in `curl`/tests.
4. **Adding `#[async_trait]` to `FromRequestParts` in Axum 0.8:**
   - **Symptom:** Trait signature mismatch compiler errors.
   - **Fix:** Remove `#[async_trait]` and write a plain `async fn from_request_parts(...)`.

---

## 8. Practice Exercises

1. **API Key Custom Extractor:** Implement a custom `FromRequestParts` extractor `ApiKey(String)` that checks the `X-API-Key` header, rejects missing keys with `401 Unauthorized`, and rejects keys shorter than 16 characters with `403 Forbidden`.
2. **Strict Pagination Clamping:** Create a custom `ValidatedPagination` extractor implementing `FromRequestParts` that parses `Query<Pagination>` internally and automatically rejects `limit == 0` or `limit > 100` with `422 Unprocessable Entity`.
3. **HMAC-Verified JSON Body:** Write a custom `FromRequest` extractor that reads `X-Signature` from headers and the raw request `Bytes` once, validates the signature against a shared secret, and only then deserializes `T: DeserializeOwned`.

---

[← Chapter 002](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 004 — Responses, Status Codes, and IntoResponse →](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_English.md)
