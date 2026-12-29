# Chapter 016: Comprehensive Exercises, Model Solutions, and Troubleshooting Matrix

[Persian](016_Exercises_Solutions_and_Troubleshooting_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 015](../015_Capstone_Project_Production_Task_API/015_Capstone_Project_Production_Task_API_English.md)

Mastery comes from writing real Axum 0.8 code, hitting real compiler diagnostics, and diagnosing why they happen. This final chapter provides **12 progressive exercises** covering every topic from routing to graceful shutdown, followed by **complete, idiomatic Axum 0.8 (Rust Edition 2024) model solutions**, and a field-tested **Axum 0.8 Compiler & Runtime Troubleshooting Matrix**.

---

## Part 1: 12 Progressive Axum 0.8 Exercises

### Level 1 — Fundamentals (Chapters 001–004)

1. **Exercise 1 (Axum 0.8 Routing & Wildcards):** Build a `Router` with `GET /api/v1/items/{id}` (extracting `u64`), `GET /files/{*path}` (wildcard catch-all), and a JSON `fallback` returning `404 Not Found`.
2. **Exercise 2 (Multi-Extractor Ordering):** Write a `POST /api/v1/projects/{project_id}/issues` handler that extracts `Path<Uuid>`, `Query<Pagination>` (with defaults `page = 1`, `limit = 20`), `HeaderMap` (`x-client-version`), and `Json<CreateIssue>` in the strictly valid Axum extractor order, returning `201 Created` with a custom `X-Issue-Created: true` header.
3. **Exercise 3 (Custom `FromRequestParts` Extractor):** Implement a `ClientLocale(pub String)` extractor (native `async fn`, no `#[async_trait]`) that reads `Accept-Language`, normalizes `"fa-IR,fa;q=0.9"` -> `"fa"`, and defaults to `"en"` when missing.
4. **Exercise 4 (Custom `IntoResponse` Type):** Create an `ApiSuccess<T: Serialize>` wrapper implementing `IntoResponse` that returns `200 OK`, header `X-API-Version: 1`, and JSON envelope `{ "ok": true, "data": ... }`.

### Level 2 — State, Errors, Middleware, and Data (Chapters 005–008)

5. **Exercise 5 (`FromRef` Sub-State Extraction):** Create an `AppState` holding `db_label: String` and `max_items: usize` with `#[derive(Clone, FromRef)]`. Write a handler that extracts only `State<usize>` (never touching `AppState` directly).
6. **Exercise 6 (RFC 7807 `AppError` + `AppJson<T>`):** Implement an `AppError` enum (`Validation(String)`, `NotFound(String)`, `BadJson(String)`) implementing `IntoResponse` with `Content-Type: application/problem+json`, plus a custom `AppJson<T>` `FromRequest` extractor that converts `JsonRejection` into `AppError::BadJson`.
7. **Exercise 7 (Stateful Tower Timing Middleware):** Write a `middleware::from_fn_with_state` function that increments an `Arc<AtomicU64>` request counter, measures handler duration in milliseconds, and attaches `X-Response-Time-Ms` to every response.
8. **Exercise 8 (Repository Trait & Atomic Transfer):** Define a `WalletRepository` trait with `async fn transfer(&self, from: &str, to: &str, amount: u64) -> Result<(), WalletError>` using an in-memory `tokio::sync::RwLock<HashMap<String, u64>>` adapter that validates sufficient balance atomically (all-or-nothing under one write lock).

### Level 3 — Security, Streaming, Testing, and Production (Chapters 009–014)

9. **Exercise 9 (`OptionalFromRequestParts` + RBAC):** Implement `ApiUser` with BOTH `FromRequestParts` and Axum 0.8's `OptionalFromRequestParts` reading `X-Demo-User: <name>:<role>`. Return `Ok(None)` when absent, `Err(401)` when malformed, and write a `ModeratorOnly` extractor returning `403` for regular users.
10. **Exercise 10 (SSE & Axum 0.8 WebSocket `Utf8Bytes`):** Write (a) an SSE handler streaming 3 numbered progress events with `KeepAlive`, and (b) an Axum 0.8 WebSocket echo loop matching `Message::Text(Utf8Bytes)` and replying with `"echo: {text}"`.
11. **Exercise 11 (`tower::ServiceExt::oneshot` Test Suite):** Write an automated `#[tokio::test]` exercising `build_router()` across three sequential requests (create -> fetch -> delete -> verify `404`) using `app.clone().oneshot(...)` and `http_body_util::BodyExt::collect`.
12. **Exercise 12 (Production Graceful Shutdown + Readiness Drain):** Write a `serve_production(listener, app, ready_flag)` function handling both `SIGINT` (`Ctrl+C`) and Unix `SIGTERM`, flipping `ready_flag` to `false` immediately, and cleanly draining active connections via `axum::serve(...).with_graceful_shutdown(...)`.

---

## Part 2: Complete Model Solutions (Axum 0.8 / Edition 2024)

### Solution 1 — Axum 0.8 Routing & Wildcards

```rust
use axum::{
    Json, Router,
    extract::Path,
    http::{StatusCode, Uri},
    routing::get,
};
use serde_json::{Value, json};

async fn get_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "item_id": id }))
}

async fn get_file(Path(path): Path<String>) -> Json<Value> {
    Json(json!({ "requested_file": path }))
}

async fn fallback_404(uri: Uri) -> (StatusCode, Json<Value>) {
    (
        StatusCode::NOT_FOUND,
        Json(json!({ "error": "not_found", "path": uri.path() })),
    )
}

pub fn ex01_router() -> Router {
    Router::new()
        .route("/api/v1/items/{id}", get(get_item))
        .route("/files/{*path}", get(get_file))
        .fallback(fallback_404)
}
```

### Solution 2 — Multi-Extractor Ordering

```rust
use axum::{
    Json,
    extract::{Path, Query},
    http::{HeaderMap, HeaderValue, StatusCode},
    response::IntoResponse,
};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

fn default_page() -> u32 { 1 }
fn default_limit() -> u32 { 20 }

#[derive(Deserialize)]
pub struct Pagination {
    #[serde(default = "default_page")]
    pub page: u32,
    #[serde(default = "default_limit")]
    pub limit: u32,
}

#[derive(Deserialize)]
pub struct CreateIssue {
    pub title: String,
}

#[derive(Serialize)]
pub struct IssueCreated {
    pub project_id: Uuid,
    pub title: String,
    pub client_version: String,
    pub page: u32,
    pub limit: u32,
}

// All `FromRequestParts` extractors first; `Json<T>` (`FromRequest`) MUST be last!
pub async fn create_issue(
    Path(project_id): Path<Uuid>,
    Query(pagination): Query<Pagination>,
    headers: HeaderMap,
    Json(payload): Json<CreateIssue>,
) -> impl IntoResponse {
    let client_version = headers
        .get("x-client-version")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("unknown")
        .to_owned();

    let mut res_headers = HeaderMap::new();
    res_headers.insert("x-issue-created", HeaderValue::from_static("true"));

    (
        StatusCode::CREATED,
        res_headers,
        Json(IssueCreated {
            project_id,
            title: payload.title,
            client_version,
            page: pagination.page,
            limit: pagination.limit,
        }),
    )
}
```

### Solution 3 — Custom `FromRequestParts` Extractor (`ClientLocale`)

```rust
use axum::{
    extract::FromRequestParts,
    http::{header, request::Parts},
};
use std::convert::Infallible;

#[derive(Debug, Clone)]
pub struct ClientLocale(pub String);

impl<S: Send + Sync> FromRequestParts<S> for ClientLocale {
    type Rejection = Infallible;

    async fn from_request_parts(parts: &mut Parts, _state: &S) -> Result<Self, Self::Rejection> {
        let locale = parts
            .headers
            .get(header::ACCEPT_LANGUAGE)
            .and_then(|v| v.to_str().ok())
            .and_then(|raw| raw.split(',').next())
            .and_then(|primary| primary.split(['-', ';']).next())
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .map(str::to_lowercase)
            .unwrap_or_else(|| "en".to_owned());

        Ok(Self(locale))
    }
}
```

### Solution 4 — Custom `IntoResponse` Wrapper (`ApiSuccess<T>`)

```rust
use axum::{
    Json,
    http::{HeaderValue, StatusCode},
    response::{IntoResponse, Response},
};
use serde::Serialize;
use serde_json::json;

pub struct ApiSuccess<T>(pub T);

impl<T: Serialize> IntoResponse for ApiSuccess<T> {
    fn into_response(self) -> Response {
        let mut response = (
            StatusCode::OK,
            Json(json!({ "ok": true, "data": self.0 })),
        )
            .into_response();
        response
            .headers_mut()
            .insert("x-api-version", HeaderValue::from_static("1"));
        response
    }
}
```

### Solution 5 — `FromRef` Sub-State Extraction

```rust
use axum::{
    Json, Router,
    extract::{FromRef, State},
    routing::get,
};
use serde_json::{Value, json};

#[derive(Clone, FromRef)]
pub struct AppState {
    pub db_label: String,
    pub max_items: usize,
}

async fn get_limits(State(max_items): State<usize>) -> Json<Value> {
    Json(json!({ "max_items": max_items }))
}

pub fn ex05_router(state: AppState) -> Router {
    Router::new()
        .route("/api/v1/limits", get(get_limits))
        .with_state(state)
}
```

### Solution 6 — RFC 7807 `AppError` + `AppJson<T>`

```rust
use axum::{
    Json,
    extract::{FromRequest, Request, rejection::JsonRejection},
    http::{HeaderValue, StatusCode, header},
    response::{IntoResponse, Response},
};
use serde::de::DeserializeOwned;
use serde_json::json;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum AppError {
    #[error("{0}")]
    Validation(String),
    #[error("{0}")]
    NotFound(String),
    #[error("{0}")]
    BadJson(String),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, title, detail) = match self {
            Self::Validation(msg) => (StatusCode::UNPROCESSABLE_ENTITY, "Validation Error", msg),
            Self::NotFound(msg) => (StatusCode::NOT_FOUND, "Not Found", msg),
            Self::BadJson(msg) => (StatusCode::BAD_REQUEST, "Malformed JSON", msg),
        };

        let mut res = (
            status,
            Json(json!({
                "type": "about:blank",
                "title": title,
                "status": status.as_u16(),
                "detail": detail,
            })),
        )
            .into_response();
        res.headers_mut().insert(
            header::CONTENT_TYPE,
            HeaderValue::from_static("application/problem+json"),
        );
        res
    }
}

pub struct AppJson<T>(pub T);

impl<S, T> FromRequest<S> for AppJson<T>
where
    S: Send + Sync,
    T: DeserializeOwned,
{
    type Rejection = AppError;

    async fn from_request(req: Request, state: &S) -> Result<Self, Self::Rejection> {
        match Json::<T>::from_request(req, state).await {
            Ok(Json(value)) => Ok(Self(value)),
            Err(rejection) => Err(map_json_rejection(rejection)),
        }
    }
}

fn map_json_rejection(rejection: JsonRejection) -> AppError {
    AppError::BadJson(rejection.body_text())
}
```

### Solution 7 — Stateful Tower Timing Middleware

```rust
use axum::{
    extract::{Request, State},
    http::HeaderValue,
    middleware::Next,
    response::Response,
};
use std::sync::{
    Arc,
    atomic::{AtomicU64, Ordering},
};
use std::time::Instant;

#[derive(Clone, Default)]
pub struct MetricsCounter {
    pub requests: Arc<AtomicU64>,
}

pub async fn timing_middleware(
    State(counter): State<MetricsCounter>,
    req: Request,
    next: Next,
) -> Response {
    counter.requests.fetch_add(1, Ordering::Relaxed);
    let started = Instant::now();
    let mut response = next.run(req).await;

    let elapsed_ms = started.elapsed().as_millis();
    if let Ok(val) = HeaderValue::from_str(&elapsed_ms.to_string()) {
        response.headers_mut().insert("x-response-time-ms", val);
    }
    response
}
```

### Solution 8 — Repository Trait & Atomic Transfer

```rust
use std::collections::HashMap;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use thiserror::Error;
use tokio::sync::RwLock;

#[derive(Debug, Error, PartialEq, Eq)]
pub enum WalletError {
    #[error("account not found: {0}")]
    AccountNotFound(String),
    #[error("insufficient funds")]
    InsufficientFunds,
    #[error("amount must be greater than zero")]
    InvalidAmount,
}

pub trait WalletRepository: Send + Sync {
    fn transfer<'a>(
        &'a self,
        from: &'a str,
        to: &'a str,
        amount: u64,
    ) -> Pin<Box<dyn Future<Output = Result<(), WalletError>> + Send + 'a>>;
}

#[derive(Clone, Default)]
pub struct InMemoryWalletRepo {
    balances: Arc<RwLock<HashMap<String, u64>>>,
}

impl WalletRepository for InMemoryWalletRepo {
    fn transfer<'a>(
        &'a self,
        from: &'a str,
        to: &'a str,
        amount: u64,
    ) -> Pin<Box<dyn Future<Output = Result<(), WalletError>> + Send + 'a>> {
        Box::pin(async move {
            if amount == 0 {
                return Err(WalletError::InvalidAmount);
            }
            let mut map = self.balances.write().await;
            let from_balance = *map
                .get(from)
                .ok_or_else(|| WalletError::AccountNotFound(from.to_owned()))?;
            if !map.contains_key(to) {
                return Err(WalletError::AccountNotFound(to.to_owned()));
            }
            if from_balance < amount {
                return Err(WalletError::InsufficientFunds);
            }
            *map.get_mut(from).expect("verified") -= amount;
            *map.get_mut(to).expect("verified") += amount;
            Ok(())
        })
    }
}
```

### Solution 9 — `OptionalFromRequestParts` + RBAC (`ModeratorOnly`)

```rust
use axum::{
    extract::{FromRequestParts, OptionalFromRequestParts},
    http::{StatusCode, request::Parts},
};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Role {
    User,
    Moderator,
    Admin,
}

#[derive(Debug, Clone)]
pub struct ApiUser {
    pub name: String,
    pub role: Role,
}

fn parse_demo_user(raw: &str) -> Result<ApiUser, (StatusCode, &'static str)> {
    let (name, role_str) = raw
        .split_once(':')
        .ok_or((StatusCode::UNAUTHORIZED, "malformed X-Demo-User header"))?;
    let role = match role_str {
        "user" => Role::User,
        "moderator" => Role::Moderator,
        "admin" => Role::Admin,
        _ => return Err((StatusCode::UNAUTHORIZED, "unknown role")),
    };
    Ok(ApiUser {
        name: name.to_owned(),
        role,
    })
}

impl<S: Send + Sync> FromRequestParts<S> for ApiUser {
    type Rejection = (StatusCode, &'static str);

    async fn from_request_parts(parts: &mut Parts, _state: &S) -> Result<Self, Self::Rejection> {
        let raw = parts
            .headers
            .get("x-demo-user")
            .and_then(|v| v.to_str().ok())
            .ok_or((StatusCode::UNAUTHORIZED, "missing X-Demo-User header"))?;
        parse_demo_user(raw)
    }
}

impl<S: Send + Sync> OptionalFromRequestParts<S> for ApiUser {
    type Rejection = (StatusCode, &'static str);

    async fn from_request_parts(
        parts: &mut Parts,
        _state: &S,
    ) -> Result<Option<Self>, Self::Rejection> {
        let Some(header_val) = parts.headers.get("x-demo-user") else {
            return Ok(None);
        };
        let raw = header_val
            .to_str()
            .map_err(|_| (StatusCode::UNAUTHORIZED, "non-ASCII X-Demo-User header"))?;
        parse_demo_user(raw).map(Some)
    }
}

pub struct ModeratorOnly(pub ApiUser);

impl<S: Send + Sync> FromRequestParts<S> for ModeratorOnly {
    type Rejection = (StatusCode, &'static str);

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let user = ApiUser::from_request_parts(parts, state).await?;
        if matches!(user.role, Role::Moderator | Role::Admin) {
            Ok(Self(user))
        } else {
            Err((StatusCode::FORBIDDEN, "moderator or admin role required"))
        }
    }
}
```

### Solution 10 — SSE Progress Stream & Axum 0.8 WebSocket Echo

```rust
use axum::{
    extract::ws::{Message, Utf8Bytes, WebSocket, WebSocketUpgrade},
    response::{
        IntoResponse,
        sse::{Event, KeepAlive, Sse},
    },
};
use futures_util::stream::{self, Stream};
use std::{convert::Infallible, time::Duration};
use tokio_stream::StreamExt;

pub async fn sse_progress() -> Sse<impl Stream<Item = Result<Event, Infallible>>> {
    let events = stream::iter(1..=3u32).then(|step| async move {
        tokio::time::sleep(Duration::from_millis(10)).await;
        Ok::<Event, Infallible>(
            Event::default()
                .id(step.to_string())
                .event("progress")
                .data(format!("{{\"step\":{step},\"total\":3}}")),
        )
    });

    Sse::new(events).keep_alive(KeepAlive::new().interval(Duration::from_secs(15)))
}

pub async fn ws_echo(ws: WebSocketUpgrade) -> impl IntoResponse {
    ws.on_upgrade(handle_echo_socket)
}

async fn handle_echo_socket(mut socket: WebSocket) {
    while let Some(Ok(msg)) = socket.recv().await {
        match msg {
            Message::Text(text) => {
                let reply = Utf8Bytes::from(format!("echo: {text}"));
                if socket.send(Message::Text(reply)).await.is_err() {
                    break;
                }
            }
            Message::Close(_) => break,
            _ => {}
        }
    }
}
```

### Solution 11 — `tower::ServiceExt::oneshot` Contract Test

```rust
#[cfg(test)]
mod tests {
    use axum::{
        body::Body,
        http::{Method, Request, StatusCode, header},
    };
    use http_body_util::BodyExt;
    use serde_json::{Value, json};
    use tower::ServiceExt;

    #[tokio::test]
    async fn full_crud_lifecycle_via_oneshot() {
        let app = build_router(); // your Router factory

        // 1. Create
        let create_res = app
            .clone()
            .oneshot(
                Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/items")
                    .header(header::CONTENT_TYPE, "application/json")
                    .body(Body::from(json!({ "name": "Axum Book" }).to_string()))
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(create_res.status(), StatusCode::CREATED);
        let body = create_res.into_body().collect().await.unwrap().to_bytes();
        let created: Value = serde_json::from_slice(&body).unwrap();
        let id = created["id"].as_str().unwrap();

        // 2. Fetch
        let get_res = app
            .clone()
            .oneshot(
                Request::builder()
                    .method(Method::GET)
                    .uri(format!("/api/v1/items/{id}"))
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(get_res.status(), StatusCode::OK);

        // 3. Delete
        let del_res = app
            .clone()
            .oneshot(
                Request::builder()
                    .method(Method::DELETE)
                    .uri(format!("/api/v1/items/{id}"))
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(del_res.status(), StatusCode::NO_CONTENT);

        // 4. Verify 404 after deletion
        let missing_res = app
            .oneshot(
                Request::builder()
                    .method(Method::GET)
                    .uri(format!("/api/v1/items/{id}"))
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(missing_res.status(), StatusCode::NOT_FOUND);
    }
}
```

### Solution 12 — Cross-Platform Graceful Shutdown + Readiness Drain

```rust
use axum::Router;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use tokio::net::TcpListener;
use tokio::signal;

pub async fn serve_production(
    listener: TcpListener,
    app: Router,
    ready_flag: Arc<AtomicBool>,
) -> std::io::Result<()> {
    axum::serve(listener, app)
        .with_graceful_shutdown(async move {
            let ctrl_c = async {
                signal::ctrl_c().await.expect("ctrl_c handler");
            };

            #[cfg(unix)]
            let terminate = async {
                signal::unix::signal(signal::unix::SignalKind::terminate())
                    .expect("SIGTERM handler")
                    .recv()
                    .await;
            };

            #[cfg(not(unix))]
            let terminate = std::future::pending::<()>();

            tokio::select! {
                _ = ctrl_c => {},
                _ = terminate => {},
            }

            // Flip readiness immediately so load balancers stop routing new traffic
            ready_flag.store(false, Ordering::Release);
            tracing::info!("shutdown signal received; draining active HTTP connections");
        })
        .await
}
```

---

## Part 3: Axum 0.8 Compiler & Runtime Troubleshooting Matrix

| Symptom / Exact Error | Root Cause | Immediate Fix |
| :--- | :--- | :--- |
| **`panic: Path segments must not start with ':'`** (or `'*'`) | Using Axum 0.7 path syntax (`/:id`, `/*rest`) in Axum 0.8 (`matchit 0.8`) | Rewrite routes to `/{id}` and `/{*rest}` |
| **`the trait bound fn(...): Handler<_, _> is not satisfied`** | Most common Axum error! Causes: (1) `Json<T>` or `String` extractor is NOT the last parameter; (2) return type doesn't impl `IntoResponse`; (3) future is not `Send` (e.g., `Rc`, `std::sync::MutexGuard` held across `.await`); (4) `State<S>` doesn't match `Router<S>` | Temporarily add `#[axum::debug_handler]` above the handler to get a pinpoint compiler message! |
| **`Router<AppState>` cannot be passed to `axum::serve`** | You built a `Router<AppState>` but forgot to provide the concrete state before serving | Call `.with_state(state)` to convert `Router<AppState>` into `Router<()>` (i.e. `Router`) |
| **`mismatched types: expected Utf8Bytes, found String`** in WebSocket code | Axum 0.8 changed `ws::Message::Text` to `Utf8Bytes` and `Message::Binary` to `Bytes` | Wrap with `Utf8Bytes::from(str_or_string)` and `Bytes::from(vec_or_slice)` |
| **`#[async_trait]` mismatch on `FromRequest` / `FromRequestParts`** | Axum 0.8 removed `#[async_trait]` in favor of native `async fn` in traits | Remove `#[async_trait]` from `impl FromRequestParts` / `impl FromRequest` |
| **`panic: Cannot combine Access-Control-Allow-Credentials: true with Access-Control-Allow-Origin: *`** | Used `CorsLayer::permissive()` or `.allow_origin(Any)` alongside `.allow_credentials(true)` | Supply explicit allowed origins via `.allow_origin([HeaderValue::from_static("https://...")])` |
| **`use of moved value: app` in tests** | `tower::ServiceExt::oneshot(req)` consumes `Router` by value | Use `app.clone().oneshot(req)` for every request except the last |
| **`X-Request-ID` is `None` inside `TraceLayer::make_span_with`** | `TraceLayer` was placed outside (above) `SetRequestIdLayer` in `ServiceBuilder` | Order layers top-to-bottom in `ServiceBuilder`: `SetRequestIdLayer` -> `TraceLayer` -> `PropagateRequestIdLayer` |
| **SSE or WebSocket disconnects every 15–30 seconds** | Global `TimeoutLayer` applied to the entire `Router`, or Nginx proxy buffering / short `proxy_read_timeout` | Exclude streaming routes from `TimeoutLayer`, send SSE `KeepAlive`, and set `proxy_buffering off;` + longer `proxy_read_timeout` |
| **Server unreachable inside Docker / Coolify** | Server bound to `127.0.0.1:8080` instead of `0.0.0.0:8080` | Bind `0.0.0.0:8080` via env var (`BIND_ADDR=0.0.0.0:8080`) |
| **Requests stall under load while CPU is low** | Blocking I/O (`std::fs`, sync DB driver) or CPU-heavy Argon2/image processing inside `async fn` starving Tokio workers | Move blocking/CPU work into `tokio::task::spawn_blocking` and drop `RwLock` guards before `.await` |
| **Container exits with code `137` (`SIGKILL`) on deploy** | Only listening to `tokio::signal::ctrl_c()` (`SIGINT`) and ignoring Unix `SIGTERM` | Use `tokio::select!` on both `signal::ctrl_c()` and `signal::unix::SignalKind::terminate()` |

---

## Final Verification Command

Verify the entire `096_Rust_Axum` workspace (all 14 example binaries + Capstone integration tests) from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo test --workspace
```

### Linux / macOS

```bash
cargo test --workspace
```

Congratulations on completing the **Comprehensive Rust Axum 0.8 Backend Engineering Handbook**!
