<div dir="rtl">

# فصل ۰۱۶: تمرین‌های جامع، پاسخ‌های تشریحی و ماتریس عیب‌یابی Axum 0.8

[نسخه انگلیسی](016_Exercises_Solutions_and_Troubleshooting_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۱۵](../015_Capstone_Project_Production_Task_API/015_Capstone_Project_Production_Task_API_Persian.md)

تسلط واقعی با نوشتن کدهای Axum 0.8، مواجهه با خطاهای واقعی کامپایلر و شناخت دقیق علت آن‌ها به‌دست می‌آید. این فصل پایانی شامل **۱۲ تمرین سطح‌بندی‌شده** از مبانی مسیریابی تا استقرار و Graceful Shutdown، همراه با **پاسخ‌های کامل و استاندارد Axum 0.8 (Rust Edition 2024)** و **ماتریس جامع عیب‌یابی خطاهای کامپایلر و زمان اجرا** است.

---

## بخش ۱: ۱۲ تمرین سطح‌بندی‌شده Axum 0.8

### سطح ۱ — مبانی (فصل‌های ۰۰۱ تا ۰۰۴)

1. **تمرین ۱ (مسیریابی و Wildcard در Axum 0.8):** یک `Router` بسازید با مسیرهای `GET /api/v1/items/{id}` (استخراج `u64`)، `GET /files/{*path}` (گیرنده Wildcard) و یک `fallback` که پاسخ JSON با کد `404 Not Found` برگرداند.
2. **تمرین ۲ (ترتیب چند Extractor):** هندلر `POST /api/v1/projects/{project_id}/issues` را بنویسید که `Path<Uuid>`، `Query<Pagination>` (با مقادیر پیش‌فرض `page = 1` و `limit = 20`)، `HeaderMap` (`x-client-version`) و `Json<CreateIssue>` را به ترتیب صحیح استخراج کرده و کد `201 Created` به همراه هدر سفارشی `X-Issue-Created: true` برگرداند.
3. **تمرین ۳ (Extractor سفارشی `FromRequestParts`):** یک Extractor به نام `ClientLocale(pub String)` (با `async fn` بومی و بدون `#[async_trait]`) پیاده‌سازی کنید که هدر `Accept-Language` را خوانده، `"fa-IR,fa;q=0.9"` را به `"fa"` نرمال‌سازی کند و در صورت نبود آن مقدار `"en"` برگرداند.
4. **تمرین ۴ (پاسخ سفارشی با `IntoResponse`):** ساختار `ApiSuccess<T: Serialize>` را بسازید که `IntoResponse` را پیاده‌سازی کرده و `200 OK`، هدر `X-API-Version: 1` و قالب JSON `{ "ok": true, "data": ... }` برگرداند.

### سطح ۲ — State، خطاها، Middleware و داده (فصل‌های ۰۰۵ تا ۰۰۸)

5. **تمرین ۵ (استخراج زیر-State با `FromRef`):** ساختار `AppState` شامل `db_label: String` و `max_items: usize` را با `#[derive(Clone, FromRef)]` تعریف کنید و هندلری بنویسید که فقط `State<usize>` را استخراج کند.
6. **تمرین ۶ (`AppError` استاندارد RFC 7807 + `AppJson<T>`):** اینام `AppError` (`Validation(String)`، `NotFound(String)`، `BadJson(String)`) را با هدر `Content-Type: application/problem+json` پیاده‌سازی کنید و Extractor سفارشی `AppJson<T>` (`FromRequest`) بنویسید که `JsonRejection` را به `AppError::BadJson` تبدیل کند.
7. **تمرین ۷ (Middleware زمان‌سنجی با State):** یک `middleware::from_fn_with_state` بنویسید که شمارنده `Arc<AtomicU64>` را افزایش دهد، زمان اجرای هندلر را بر حسب میلی‌ثانیه اندازه‌گیری کند و هدر `X-Response-Time-Ms` را به هر پاسخ اضافه نماید.
8. **تمرین ۸ (Trait مخزن و انتقال اتمیک):** تریت `WalletRepository` را با متد `transfer(from, to, amount)` و آداپتور In-Memory مبتنی بر `tokio::sync::RwLock<HashMap<String, u64>>` طوری پیاده‌سازی کنید که بررسی موجودی و انتقال وجه به‌صورت اتمیک (همه‌یاهیچ زیر یک قفل نوشتن) انجام شود.

### سطح ۳ — امنیت، استریمینگ، تست و Production (فصل‌های ۰۰۹ تا ۰۱۴)

9. **تمرین ۹ (`OptionalFromRequestParts` + RBAC):** نوع `ApiUser` را با هر دو تریت `FromRequestParts` و `OptionalFromRequestParts` برای خواندن هدر `X-Demo-User: <name>:<role>` پیاده‌سازی کنید؛ در نبود هدر `Ok(None)`، در فرمت غلط `401` و همچنین Extractor `ModeratorOnly` را بسازید که برای کاربران عادی `403` برگرداند.
10. **تمرین ۱۰ (SSE و وب‌سوکت `Utf8Bytes` در Axum 0.8):** (الف) هندلر SSE برای استریم ۳ رویداد پیشرفت همراه با `KeepAlive` و (ب) حلقه Echo وب‌سوکت Axum 0.8 که `Message::Text(Utf8Bytes)` را دریافت کرده و `"echo: {text}"` پاسخ دهد.
11. **تمرین ۱۱ (تست یکپارچه با `tower::ServiceExt::oneshot`):** یک `#[tokio::test]` بنویسید که چرخه کامل (ایجاد -> دریافت -> حذف -> تایید `404`) را با `app.clone().oneshot(...)` و `http_body_util::BodyExt::collect` تست کند.
12. **تمرین ۱۲ (Graceful Shutdown + Readiness Drain):** تابع `serve_production(listener, app, ready_flag)` را طوری بنویسید که هر دو سیگنال `SIGINT` (`Ctrl+C`) و `SIGTERM` یونیکس را دریافت کرده، فوراً `ready_flag` را `false` کند و با `axum::serve(...).with_graceful_shutdown(...)` اتصالات فعال را ایمن به پایان برساند.

---

## بخش ۲: پاسخ‌های کامل نمونه (Axum 0.8 / Edition 2024)

### پاسخ ۱ — مسیریابی و Wildcard در Axum 0.8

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

### پاسخ ۲ — ترتیب صحیح Extractorها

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

### پاسخ ۳ — Extractor سفارشی `ClientLocale`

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

### پاسخ ۴ — نوع پاسخ سفارشی `ApiSuccess<T>`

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

### پاسخ ۵ — استخراج زیر-State با `FromRef`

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

### پاسخ ۶ — `AppError` (RFC 7807) و `AppJson<T>`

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

### پاسخ ۷ — Middleware زمان‌سنجی با State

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

### پاسخ ۸ — Trait مخزن و انتقال اتمیک وجه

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

### پاسخ ۹ — `OptionalFromRequestParts` و RBAC (`ModeratorOnly`)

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

### پاسخ ۱۰ — استریم SSE و وب‌سوکت Echo در Axum 0.8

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

### پاسخ ۱۱ — تست قراردادی با `tower::ServiceExt::oneshot`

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

### پاسخ ۱۲ — Graceful Shutdown چندپلتفرمی و Readiness Drain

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

## بخش ۳: ماتریس عیب‌یابی خطاهای کامپایلر و زمان اجرا در Axum 0.8

| خطا یا نشانه | علت ریشه‌ای | راه‌حل فوری |
| :--- | :--- | :--- |
| **`panic: Path segments must not start with ':'`** (یا `'*'`) | استفاده از سینتکس مسیر Axum 0.7 (`/:id` یا `/*rest`) در Axum 0.8 (`matchit 0.8`) | مسیرها را به `/{id}` و `/{*rest}` تغییر دهید |
| **`the trait bound fn(...): Handler<_, _> is not satisfied`** | رایج‌ترین خطای Axum! علل: (۱) `Json<T>` یا `String` آخرین پارامتر نیست؛ (۲) نوع بازگشتی `IntoResponse` ندارد؛ (۳) Future نوع `Send` نیست (مثل نگه داشتن `std::sync::MutexGuard` روی `.await`)؛ (۴) نوع `State<S>` با `Router<S>` همخوانی ندارد | موقتاً `#[axum::debug_handler]` را بالای هندلر قرار دهید تا کامپایلر دقیقاً خطا را گزارش دهد |
| **`Router<AppState>` به `axum::serve` قابل ارسال نیست** | روتر همچنان منتظر دریافت State است و `.with_state(state)` صدا زده نشده | متد `.with_state(state)` را فراخوانی کنید تا به `Router<()>` تبدیل شود |
| **`mismatched types: expected Utf8Bytes, found String`** در وب‌سوکت | در Axum 0.8 تایپ `ws::Message::Text` به `Utf8Bytes` و `Message::Binary` به `Bytes` تغییر کرده است | از `Utf8Bytes::from(...)` و `Bytes::from(...)` استفاده کنید |
| **خطای ماکروی `#[async_trait]` روی `FromRequest` / `FromRequestParts`** | در Axum 0.8 نیاز به `#[async_trait]` حذف شده و از `async fn` بومی استفاده می‌شود | ویژگی `#[async_trait]` را از `impl FromRequestParts` و `impl FromRequest` حذف کنید |
| **`panic: Cannot combine Access-Control-Allow-Credentials: true with Access-Control-Allow-Origin: *`** | ترکیب `CorsLayer::permissive()` یا `.allow_origin(Any)` با `.allow_credentials(true)` | لیست صریح Originهای مجاز را با `.allow_origin([...])` مشخص کنید |
| **خطای `use of moved value: app` در تست‌ها** | متد `tower::ServiceExt::oneshot(req)` مالکیت `Router` را مصرف می‌کند | در همه درخواست‌ها جز آخری از `app.clone().oneshot(req)` استفاده کنید |
| **خالی بودن `X-Request-ID` داخل `TraceLayer::make_span_with`** | قرار گرفتن `TraceLayer` بیرون (بالاتر) از `SetRequestIdLayer` در `ServiceBuilder` | ترتیب از بالا به پایین را اصلاح کنید: `SetRequestIdLayer` -> `TraceLayer` -> `PropagateRequestIdLayer` |
| **قطع شدن مکرر SSE یا WebSocket هر ۱۵ تا ۳۰ ثانیه** | اعمال `TimeoutLayer` سراسری روی کل روتر یا بافرینگ/Timeout کوتاه در Nginx | مسیرهای استریم را از `TimeoutLayer` جدا کنید، `KeepAlive` بفرستید و در Nginx گزینه `proxy_buffering off;` را فعال کنید |
| **عدم دسترسی به سرور داخل Docker یا Coolify** | بایند کردن روی `127.0.0.1:8080` به‌جای `0.0.0.0:8080` | از متغیر محیطی `BIND_ADDR=0.0.0.0:8080` استفاده کنید |
| **کند شدن شدید درخواست‌ها با وجود مصرف پایین CPU** | عملیات Blocking (`std::fs` یا Argon2 مستقیم داخل `async fn`) تردهای Worker توکیو را مسدود کرده است | کارهای سنگین را به `tokio::task::spawn_blocking` منتقل کرده و قفل‌ها را قبل از `.await` آزاد کنید |
| **خروج کانتینر با کد `137` (`SIGKILL`) هنگام Deploy** | گوش دادن صرف به `ctrl_c()` (`SIGINT`) و نادیده گرفتن `SIGTERM` یونیکس | از `tokio::select!` روی هر دو `signal::ctrl_c()` و `signal::unix::SignalKind::terminate()` استفاده کنید |

---

## دستور اعتبارسنجی نهایی کل هندبوک

برای اجرای تمام تست‌های Workspace (۱۴ باینری مثال + تست‌های یکپارچه پروژه جامع) از داخل پوشه `096_Rust_Axum/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo test --workspace
```

### لینوکس و مک (Linux / macOS)

```bash
cargo test --workspace
```

تبریک بابت اتمام **هندبوک جامع مهندسی بک‌اند با Rust Axum 0.8**!

</div>