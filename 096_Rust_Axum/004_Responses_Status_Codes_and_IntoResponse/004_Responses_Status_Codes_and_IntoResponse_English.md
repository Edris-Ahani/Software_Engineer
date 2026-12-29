# Chapter 004: Responses, Status Codes, and IntoResponse

[Persian](004_Responses_Status_Codes_and_IntoResponse_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 003: Extractors: Path, Query, Headers, and JSON](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_English.md) · [Next: Chapter 005 — State Management and Dependency Injection →](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Understand how the **`IntoResponse`** and **`IntoResponseParts`** traits turn Rust values into HTTP responses.
2. Compose status codes, custom headers, HTML, redirects, and JSON payloads cleanly using **response tuples**.
3. Return branching responses safely using **`Result<T, E>`**, enums, or `.into_response()` without hitting `impl IntoResponse` type mismatch errors.
4. Implement reusable domain response wrappers (e.g., `ApiResponse<T>`) and diagnose handler compiler errors instantly with **`#[axum::debug_handler]`**.

---

## 1. The `IntoResponse` Trait

Every Axum handler must return a type implementing `axum::response::IntoResponse`:

```rust
pub trait IntoResponse {
    fn into_response(self) -> Response;
}
```

Axum ships with `IntoResponse` implementations for dozens of common types:

| Return Type | Default Status Code | `Content-Type` Header | Notes |
| :--- | :--- | :--- | :--- |
| `()` | `200 OK` | None | Empty body |
| `StatusCode` | Given status | None | Ideal for `204 No Content` / `202 Accepted` |
| `&'static str` / `String` | `200 OK` | `text/plain; charset=utf-8` | Zero-copy for `&'static str` |
| `Vec<u8>` / `Bytes` | `200 OK` | `application/octet-stream` | Binary payloads |
| `Json<T>` (`T: Serialize`) | `200 OK` | `application/json` | Returns `500` if serialization fails |
| `Html<T>` | `200 OK` | `text/html; charset=utf-8` | Server-rendered HTML fragments/pages |
| `Redirect` | `303` / `307` / `308` | None + `Location` header | `Redirect::to(...)`, `Redirect::temporary(...)`, `Redirect::permanent(...)` |
| `Result<T, E>` | Depends on variant | Depends on variant | Both `T` and `E` must implement `IntoResponse` |

---

## 2. Composing Responses with Tuples & `IntoResponseParts`

You rarely want to construct a raw `http::Response::builder()` by hand. Axum lets you compose responses declaratively using tuples:

- `(StatusCode, body)`
- `(HeaderMap, body)` or `([(HeaderName, &str); N], body)`
- `(StatusCode, AppendHeaders([...]), body)`
- `(StatusCode, headers, extensions, body)`

**Rule:** The **last element** of a response tuple must implement `IntoResponse` (providing the body), while all preceding elements implement `IntoResponseParts` (modifying status, headers, or extensions).

```rust
use axum::{
    Json,
    http::{StatusCode, header},
    response::{AppendHeaders, Html, IntoResponse, Redirect},
};
use serde::Serialize;

#[derive(Serialize)]
pub struct CreatedResource {
    pub id: u64,
    pub name: String,
}

// 1. StatusCode + Location header + JSON body
pub async fn create_resource() -> impl IntoResponse {
    let resource = CreatedResource {
        id: 101,
        name: "distributed-lock".to_owned(),
    };

    (
        StatusCode::CREATED,
        AppendHeaders([
            (header::LOCATION, "/api/v1/resources/101"),
            (header::CACHE_CONTROL, "no-store"),
        ]),
        Json(resource),
    )
}

// 2. HTML response with explicit cache headers
pub async fn landing_page() -> impl IntoResponse {
    (
        [(header::CACHE_CONTROL, "public, max-age=300")],
        Html("<h1>Axum 0.8 Service</h1><p>Status: Operational</p>"),
    )
}

// 3. HTTP Redirect (303 See Other)
pub async fn legacy_docs_redirect() -> Redirect {
    Redirect::to("/api/v1/docs")
}
```

> **Why `AppendHeaders` instead of `HeaderMap` for repeated headers?**
> A `HeaderMap` overwrites existing keys when inserted with `.insert(...)`, whereas `AppendHeaders` appends each entry — which is essential when sending multiple `Set-Cookie` headers in a single response!

---

## 3. Returning Different Response Types from One Handler

A classic Rust trap happens when an `if` / `match` returns two different concrete types while the handler signature says `-> impl IntoResponse`:

```rust
// DOES NOT COMPILE: `if` branch returns StatusCode, `else` returns Json<...>
// async fn broken(found: bool) -> impl IntoResponse {
//     if found { Json(json!({"ok": true})) } else { StatusCode::NOT_FOUND }
// }
```

In Rust, `impl Trait` in return position requires a **single concrete type** across all code paths. You have three clean, idiomatic solutions:

### Option A (Best for Business Logic): Return `Result<T, AppError>`

When the branching is "success vs. error", always return `Result<Json<T>, AppError>` (covered deeply in Chapter 006).

### Option B (Best for Domain Variants): Custom Response Enum

```rust
use axum::{
    Json,
    http::StatusCode,
    response::{IntoResponse, Response},
};
use serde::Serialize;

#[derive(Serialize)]
pub struct Report {
    pub id: u64,
    pub rows: usize,
}

pub enum ReportResponse {
    Ready(Report),
    Accepted { job_id: String },
    NotModified,
}

impl IntoResponse for ReportResponse {
    fn into_response(self) -> Response {
        match self {
            Self::Ready(report) => (StatusCode::OK, Json(report)).into_response(),
            Self::Accepted { job_id } => (
                StatusCode::ACCEPTED,
                Json(serde_json::json!({ "status": "processing", "job_id": job_id })),
            )
                .into_response(),
            Self::NotModified => StatusCode::NOT_MODIFIED.into_response(),
        }
    }
}
```

### Option C (Quick Local Escape Hatch): Return `Response`

Call `.into_response()` on each branch and return the unified concrete type `axum::response::Response`.

---

## 4. Building a Reusable API Envelope (`ApiResponse<T>`)

Many production APIs standardize response metadata (status code, envelope format, API version header) through a custom generic wrapper:

```rust
use axum::{
    Json,
    http::{HeaderName, HeaderValue, StatusCode},
    response::{IntoResponse, Response},
};
use serde::Serialize;

#[derive(Serialize)]
struct Envelope<T: Serialize> {
    ok: bool,
    data: T,
}

pub struct ApiResponse<T: Serialize> {
    status: StatusCode,
    data: T,
}

impl<T: Serialize> ApiResponse<T> {
    pub fn ok(data: T) -> Self {
        Self {
            status: StatusCode::OK,
            data,
        }
    }

    pub fn created(data: T) -> Self {
        Self {
            status: StatusCode::CREATED,
            data,
        }
    }
}

impl<T: Serialize> IntoResponse for ApiResponse<T> {
    fn into_response(self) -> Response {
        let mut response = (
            self.status,
            Json(Envelope {
                ok: true,
                data: self.data,
            }),
        )
            .into_response();

        response.headers_mut().insert(
            HeaderName::from_static("x-api-version"),
            HeaderValue::from_static("v1"),
        );

        response
    }
}
```

Handlers become ultra-clean and self-documenting:

```rust
async fn get_health() -> ApiResponse<serde_json::Value> {
    ApiResponse::ok(serde_json::json!({ "healthy": true }))
}
```

---

## 5. Diagnosing Handler Errors with `#[axum::debug_handler]`

Axum handlers rely on complex blanket trait implementations (`Handler<T, S>`). When you make a mistake — such as returning a type that doesn't implement `IntoResponse`, putting `Json<T>` before `State<S>`, or holding a `!Send` value (like `std::rc::Rc` or a `std::sync::MutexGuard`) across an `.await` — the raw `rustc` error can be hard to read.

Enable the `macros` feature on `axum` (`axum = { version = "0.8", features = ["macros"] }`) and annotate your handler with `#[axum::debug_handler]`:

```rust
use axum::{Json, debug_handler, extract::State};

#[debug_handler]
async fn create_item(
    State(_state): State<()>,
    Json(payload): Json<serde_json::Value>,
) -> Json<serde_json::Value> {
    Json(payload)
}
```

Instead of a 40-line trait bound error, `#[debug_handler]` points straight to the exact line and tells you:
- *"Json must be the last argument"*
- *"Future returned by handler is not `Send`: `MutexGuard` is held across await"*
- *"Return type does not implement `IntoResponse`"*

> **Note:** `#[debug_handler]` compiles to **zero runtime overhead** in release builds — it expands only in debug assertions/checks.

---

## 6. Runnable Example

The companion example demonstrates response tuples, `AppendHeaders`, `Html`, `Redirect`, a custom `ApiResponse<T>` envelope, and a multi-variant `IntoResponse` enum verified with `oneshot` assertions.

- **Source File:** [004_responses_and_into_response.rs](../examples/src/bin/004_responses_and_into_response.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 004_responses_and_into_response
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 004_responses_and_into_response
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 004_responses_and_into_response -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 004_responses_and_into_response -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 004: Responses, Status Codes & IntoResponse ===
GET  /envelope          -> 200 OK | x-api-version: v1
POST /resources         -> 201 Created | location: /api/v1/resources/101
GET  /page              -> 200 OK | content-type: text/html; charset=utf-8
GET  /old-path          -> 303 See Other | location: /envelope
GET  /reports/ready     -> 200 OK
GET  /reports/pending   -> 202 Accepted
All Chapter 004 self-tests passed!
```

---

## 7. Common Mistakes & Pitfalls

1. **Wrong tuple order `(Json(body), StatusCode::CREATED)`:**
   - **Symptom:** Fails to compile because `StatusCode` is not a body-carrying `IntoResponse` wrapper in that position — `StatusCode` must come *before* the body (`(StatusCode::CREATED, Json(body))`).
   - **Fix:** Always put status codes first, headers second, and the body last.
2. **Returning `impl IntoResponse` with heterogeneous branches:**
   - **Symptom:** `if` and `else` have incompatible types.
   - **Fix:** Return `Result<T, E>`, a custom response `enum`, or `axum::response::Response`.
3. **Accidentally leaking internal errors with `format!("{err:?}")` in responses:**
   - **Symptom:** Exposes SQL queries, table names, or file paths to external attackers.
   - **Fix:** Log full diagnostic details server-side via `tracing::error!` and return sanitized error codes/messages to clients.
4. **Overwriting multiple `Set-Cookie` headers using `HeaderMap::insert`:**
   - **Symptom:** Only the last cookie reaches the browser.
   - **Fix:** Use `AppendHeaders` or `HeaderMap::append`.

---

## 8. Practice Exercises

1. **Content Negotiation (`Accept` Header):** Write a handler `GET /status` that reads the `Accept` header: return `Html("<h1>OK</h1>")` when it contains `text/html`, and `Json(json!({"status": "ok"}))` otherwise, using a custom `NegotiatedResponse` enum implementing `IntoResponse`.
2. **Paginated Envelope:** Extend `ApiResponse<T>` with a `PaginatedResponse<T>` struct that includes `page`, `limit`, `total`, and automatically attaches an `X-Total-Count` HTTP header via `IntoResponse`.
3. **204 No Content & ETag:** Implement a `GET /config` handler that checks `If-None-Match` against a hardcoded ETag (`"v1-abc"`). Return `304 Not Modified` with an empty body if it matches, or `200 OK` with `ETag: "v1-abc"` and JSON otherwise.

---

[← Chapter 003](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 005 — State Management and Dependency Injection →](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_English.md)
