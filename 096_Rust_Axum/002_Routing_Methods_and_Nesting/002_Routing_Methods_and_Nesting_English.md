# Chapter 002: Routing, Methods, and Nesting

[Persian](002_Routing_Methods_and_Nesting_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 001: Introduction, Architecture, and Setup](../001_Introduction_Architecture_and_Setup/001_Introduction_Architecture_and_Setup_English.md) · [Next: Chapter 003 — Extractors: Path, Query, Headers, and JSON →](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Register routes using **Axum 0.8 (`matchit 0.8`)** path syntax: static segments, single parameters (`/{id}`), and catch-all wildcards (`/{*rest}`).
2. Chain multiple HTTP methods cleanly on the same path using `MethodRouter` (`get`, `post`, `put`, `patch`, `delete`, `head`, `options`).
3. Structure large APIs cleanly using **`Router::nest`**, **`Router::merge`**, and **`/api/v1` versioning** without route collisions.
4. Implement custom **`fallback`** and **`method_not_allowed_fallback`** handlers for consistent JSON `404` and `405` responses.

---

## 1. How Axum's `Router` Works Under the Hood

Axum compiles registered path patterns into a **`matchit 0.8` compressed radix tree (prefix tree)**. Because lookups traverse only the characters of the incoming URI path:

- Route resolution runs in **$O(k)$ time** where $k$ is the length of the request URI — **independent of whether your API has 5 routes or 5,000 routes**.
- Static paths always take priority over dynamic parameters, and dynamic parameters take priority over catch-all wildcards.
- Conflicting routes (e.g., registering `/users/{id}` and `/users/{user_id}` on the same router) are detected immediately when building the router and panic at startup so ambiguous routing bugs never ship silently.

---

## 2. Axum 0.8 Path Syntax (`matchit 0.8`)

Axum 0.8 adopted `matchit 0.8`, replacing the old `:param` and `*wildcard` syntax from Axum 0.7 with brace syntax:

| Pattern Type | Axum 0.8 Syntax | Matches | Does NOT Match |
| :--- | :--- | :--- | :--- |
| **Static** | `/health` | `/health` | `/health/`, `/health/live` |
| **Single Segment Parameter** | `/users/{id}` | `/users/42`, `/users/alice` | `/users/`, `/users/42/posts` |
| **Multiple Parameters** | `/orgs/{org_id}/repos/{repo}` | `/orgs/acme/repos/api` | `/orgs/acme` |
| **Inline Prefix/Suffix** | `/files/{name}.json` | `/files/report.json` | `/files/report.xml` |
| **Catch-All Wildcard** | `/assets/{*path}` | `/assets/css/app.css`, `/assets/a/b/c` | `/assets/` (empty tail) |
| **Escaped Braces** | `/templates/{{raw}}` | `/templates/{raw}` | `/templates/anything` |

> **Trailing Slashes:** In Axum, `/users` and `/users/` are distinct paths by default. Be consistent across your API (REST conventions prefer **no trailing slash**), or normalize trailing slashes explicitly with `tower_http::normalize_path::NormalizePathLayer` if legacy clients require it.

---

## 3. Chaining HTTP Methods with `MethodRouter`

Each `.route(path, method_router)` call binds a path to a `MethodRouter`. You can chain multiple HTTP verbs onto the exact same path cleanly:

```rust
use axum::{
    Json, Router,
    extract::Path,
    http::StatusCode,
    routing::{get, post},
};
use serde_json::{Value, json};

pub fn items_router() -> Router {
    Router::new()
        .route("/items", get(list_items).post(create_item))
        .route(
            "/items/{id}",
            get(get_item)
                .put(replace_item)
                .patch(update_item)
                .delete(delete_item),
        )
}

async fn list_items() -> Json<Value> {
    Json(json!({ "items": ["keyboard", "monitor"] }))
}

async fn create_item() -> (StatusCode, Json<Value>) {
    (StatusCode::CREATED, Json(json!({ "created": true })))
}

async fn get_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "id": id, "action": "get" }))
}

async fn replace_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "id": id, "action": "put" }))
}

async fn update_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "id": id, "action": "patch" }))
}

async fn delete_item(Path(id): Path<u64>) -> StatusCode {
    let _ = id;
    StatusCode::NO_CONTENT
}
```

### Automatic `HEAD` and `405 Method Not Allowed`

- Whenever you register a `get(...)` handler, Axum **automatically handles `HEAD` requests** for that route by executing the `GET` handler and stripping the response body.
- When a path matches but the HTTP method does not (e.g., `DELETE /items`), Axum automatically responds with **`405 Method Not Allowed`** and sets the proper `Allow` response header.

---

## 4. Modular Routing: `nest` vs. `merge`

Real-world APIs quickly outgrow a single giant `Router::new()` chain. Axum provides two primary composition primitives:

### 4.1 `Router::nest(prefix, sub_router)`

Mounts an entire sub-router under a shared URL prefix. Axum **strips the prefix** before forwarding the request to the nested router.

```rust
use axum::{Router, routing::get};

fn users_routes() -> Router {
    Router::new()
        .route("/", get(|| async { "list users" }))
        .route("/{id}", get(|| async { "get user" }))
}

fn orders_routes() -> Router {
    Router::new()
        .route("/", get(|| async { "list orders" }))
        .route("/{id}", get(|| async { "get order" }))
}

pub fn api_v1_router() -> Router {
    Router::new()
        .nest("/users", users_routes())
        .nest("/orders", orders_routes())
}

pub fn app_router() -> Router {
    Router::new()
        .route("/health", get(|| async { "ok" }))
        .nest("/api/v1", api_v1_router())
}
```

Resulting effective URLs:
- `GET /health`
- `GET /api/v1/users` (and `/api/v1/users/` matches the nested `/` route)
- `GET /api/v1/users/{id}`
- `GET /api/v1/orders`
- `GET /api/v1/orders/{id}`

> **Axum 0.8 Important Detail:** Calling `.nest("/", sub_router)` **panics** in Axum 0.8! If you want to combine routes at the same root level without adding a prefix, use **`merge`**.

### 4.2 `Router::merge(other_router)`

Flattens two routers into one by copying all routes from `other_router` into the current router at the same path level.

```rust
use axum::{Router, routing::get};

fn health_routes() -> Router {
    Router::new()
        .route("/health/live", get(|| async { "alive" }))
        .route("/health/ready", get(|| async { "ready" }))
}

fn metrics_routes() -> Router {
    Router::new().route("/metrics", get(|| async { "requests_total 42\n" }))
}

pub fn ops_router() -> Router {
    Router::new()
        .merge(health_routes())
        .merge(metrics_routes())
}
```

### When to Choose `nest` vs. `merge`

| Criterion | Use `nest` | Use `merge` |
| :--- | :--- | :--- |
| **Shared URL prefix** (e.g., `/api/v1`, `/admin`) | Best choice (avoids repeating prefix) | Must repeat prefix in every route |
| **Scoped middleware** (e.g., admin auth layer only on `/admin/*`) | Applies cleanly to nested sub-router | Also works if applied before merging |
| **Combining sibling feature modules at root** | Panics for `"/"` in Axum 0.8 | Exact purpose of `merge` |
| **Different state types (`Router<S>`)** | Both require matching state `S` (or `.with_state(...)` first) | Both require matching state `S` |

---

## 5. Catch-All Wildcards and Static-Like Path Capture

Use `/{*rest}` when you need to capture multi-segment subpaths (for example, proxy forwarding, documentation trees, or virtual file servers):

```rust
use axum::{Json, Router, extract::Path, routing::get};
use serde_json::{Value, json};

pub fn docs_router() -> Router {
    Router::new().route("/docs/{*filepath}", get(serve_doc_path))
}

async fn serve_doc_path(Path(filepath): Path<String>) -> Json<Value> {
    // Request: GET /docs/guides/v1/routing.md
    // `filepath` = "guides/v1/routing.md" (no leading slash)
    Json(json!({ "requested_path": filepath }))
}
```

> **Security Note:** Never concatenate a captured `/{*filepath}` directly onto a filesystem path without canonicalizing and verifying it stays inside your base directory (preventing `../../etc/passwd` path traversal). For serving static files in production, prefer `tower_http::services::ServeDir`.

---

## 6. Custom `fallback` and `method_not_allowed_fallback`

By default, Axum returns an empty body for `404 Not Found` and `405 Method Not Allowed`. Production JSON APIs should return structured error payloads instead:

```rust
use axum::{
    Json, Router,
    http::{Method, StatusCode, Uri},
    response::IntoResponse,
    routing::get,
};
use serde_json::json;

async fn api_not_found(method: Method, uri: Uri) -> impl IntoResponse {
    (
        StatusCode::NOT_FOUND,
        Json(json!({
            "error": "not_found",
            "message": format!("No route matched {} {}", method, uri.path())
        })),
    )
}

async fn api_method_not_allowed() -> impl IntoResponse {
    (
        StatusCode::METHOD_NOT_ALLOWED,
        Json(json!({
            "error": "method_not_allowed",
            "message": "HTTP method is not allowed for this endpoint"
        })),
    )
}

pub fn build_api_with_fallbacks() -> Router {
    Router::new()
        .route("/api/v1/ping", get(|| async { "pong" }))
        .method_not_allowed_fallback(api_method_not_allowed)
        .fallback(api_not_found)
}
```

Note that nested routers can even define their own `.fallback(...)` so unmatched `/api/v1/...` requests return JSON `404` while unmatched web routes return an HTML `404` page.

---

## 7. Runnable Example

The companion example builds a versioned `/api/v1` router using `nest`, `merge`, `/{id}` parameters, `/{*rest}` catch-all wildcards, method chaining, and custom JSON `404`/`405` fallbacks.

- **Source File:** [002_routing_and_nesting.rs](../examples/src/bin/002_routing_and_nesting.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 002_routing_and_nesting
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 002_routing_and_nesting
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 002_routing_and_nesting -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 002_routing_and_nesting -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 002: Routing, Methods, and Nesting ===
GET    /health                   -> 200 OK
GET    /api/v1/users             -> 200 OK
GET    /api/v1/users/42          -> 200 OK
POST   /api/v1/users             -> 201 Created
GET    /api/v1/files/a/b/c.txt   -> 200 OK
DELETE /health                   -> 405 Method Not Allowed
GET    /api/v1/unknown           -> 404 Not Found
All Chapter 002 self-tests passed!
```

---

## 8. Common Mistakes & Pitfalls

1. **Calling `.route("/users", get(a)).route("/users", post(b))` twice:**
   - **Symptom:** Runtime panic: `Overlapping method route`.
   - **Fix:** Chain HTTP methods on a single `.route("/users", get(a).post(b))` call.
2. **Nesting at `"/"` (`Router::new().nest("/", sub)`):**
   - **Symptom:** Runtime panic in Axum 0.8 (`Nesting at the root is no longer supported`).
   - **Fix:** Use `.merge(sub)` instead.
3. **Expecting `/{*rest}` to match an empty suffix:**
   - **Symptom:** `GET /files/` returns `404` when only `/files/{*rest}` is registered.
   - **Fix:** Register an explicit `/files` (or `/files/`) route alongside `/files/{*rest}` if the index path should also succeed.
4. **Registering conflicting parameter names under the same prefix:**
   - **Symptom:** Defining `/users/{id}/profile` and `/users/{user_id}/settings` panics at router construction because `matchit` enforces consistent parameter names at the same tree node.
   - **Fix:** Standardize parameter naming across sibling paths (e.g., always `{user_id}`).

---

## 9. Practice Exercises

1. **API v1 & v2 Coexistence:** Build a router that nests `v1_router()` under `/api/v1` and `v2_router()` under `/api/v2`, both exposing `GET /products` and `GET /products/{id}` with different JSON payload shapes (`version: 1` vs `version: 2`).
2. **Scoped Admin Fallback:** Nest an `/admin` sub-router with its own `.fallback(...)` returning `404` with `{"scope": "admin"}` while the root router's fallback returns `{"scope": "public"}`. Verify both with `oneshot` tests.
3. **Method Inspection:** Add a `/resources/{id}` route supporting `GET`, `PUT`, and `DELETE`, then send `HEAD /resources/1` and `PATCH /resources/1` in a test to observe automatic `HEAD` handling (`200 OK` with empty body) and `405 Method Not Allowed`.

---

[← Chapter 001](../001_Introduction_Architecture_and_Setup/001_Introduction_Architecture_and_Setup_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 003 — Extractors: Path, Query, Headers, and JSON →](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_English.md)
