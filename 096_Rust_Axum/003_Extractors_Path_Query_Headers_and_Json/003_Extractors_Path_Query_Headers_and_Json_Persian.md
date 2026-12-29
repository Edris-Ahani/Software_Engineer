<div dir="rtl">

# فصل ۰۰۳: Extractorها: Path، Query، Header و JSON

[English](003_Extractors_Path_Query_Headers_and_Json_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۲: مسیریابی، متدها و Nesting](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_Persian.md) · [بعدی: فصل ۰۰۴ — پاسخ‌ها، کدهای وضعیت و IntoResponse ←](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. تفاوت **`FromRequestParts`** و **`FromRequest`** را توضیح دهید و قانون ترتیب Extractorها در Axum را بدون خطای کامپایلر رعایت کنید.
2. ورودی‌های کاملاً نوع‌ایمن (Type-Safe) را با **`Path<T>`**، **`Query<T>`**، **`HeaderMap`**، **`Json<T>`**، **`Form<T>`** و **`Bytes`** استخراج نمایید.
3. ورودی‌های اختیاری و خطاپذیر را با **`OptionalFromRequestParts` / `OptionalFromRequest`** در Axum 0.8 (`Option<T>`) و `Result<T, E>` به‌صورت ایمن مدیریت کنید.
4. Extractorهای سفارشی را با **پشتیبانی بومی `async fn` در Traitهای Axum 0.8** (بدون نیاز به `#[async_trait]`) پیاده‌سازی نمایید.

---

## ۱. دو تریت اصلی Extractor: مقایسه `FromRequestParts` و `FromRequest`

**Extractor** هر نوعی است که به‌عنوان پارامتر به یک هندلر Axum داده می‌شود تا بخشی از `http::Request` ورودی را بخواند و پارس کند. هر Extractor یکی از این دو تریت را پیاده‌سازی می‌کند:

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

### قانون طلایی ترتیب پارامترها

- می‌توانید **هر تعداد Extractor از نوع `FromRequestParts`** را با هر ترتیبی (تا سقف ۱۶ پارامتر در هر هندلر) استفاده کنید؛ مانند `Path<T>`، `Query<T>`، `HeaderMap`، `Method`، `Uri`، `State<S>` و `Extension<T>`.
- در هر هندلر **حداکثر یک Extractor مصرف‌کننده بدنه (`FromRequest`)** مجاز است و **حتماً باید آخرین پارامتر** تابع باشد؛ مانند `Json<T>`، `Form<T>`، `String`، `Bytes`، `Multipart` و `Request`.
- در صورت نقض این قانون، خطا در **زمان کامپایل** گرفته می‌شود و از باگ‌های خواندن دوباره استریم بدنه در زمان اجرا جلوگیری می‌گردد.

---

## ۲. Extractorهای داخلی پرکاربرد

### ۲.۱ `Path<T>` — پارامترهای پویا در URL

`Path<T>` پارامترهای تعریف‌شده با `/{param}` در الگوی مسیر را با کمک `serde::Deserialize` استخراج می‌کند:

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

> **نکته مهندسی:** هرگاه مسیر ۲ پارامتر یا بیشتر دارد، به جای تاپل `Path<(String, u64)>` از یک `struct` با `#[derive(Deserialize)]` استفاده کنید. تاپل‌ها وابسته به ترتیب موقعیتی هستند و در صورت جابه‌جا شدن بخش‌های مسیر بی‌سروصدا باگ ایجاد می‌کنند، اما structها بر اساس نام فیلد نگاشت می‌شوند.

### ۲.۲ `Query<T>` — پارامترهای Query String

`Query<T>` رشته‌هایی مانند `?page=2&limit=25&sort=created_at` را با `serde_urlencoded` پارس می‌کند:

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

> **محدودیت `serde_urlencoded`:** کلیدهای تکراری مثل `?tag=rust&tag=axum` به‌صورت پیش‌فرض به `Vec<String>` تبدیل نمی‌شوند. برای آرایه‌های تکراری یا ساختارهای پیچیده در Query String از `axum_extra::extract::Query` (مبتنی بر `serde_html_form`) استفاده کنید.

### ۲.۳ `HeaderMap` و هدرهای HTTP

`HeaderMap` دسترسی بدون کپی اضافی به تمام هدرهای HTTP می‌دهد:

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

### ۲.۴ `Json<T>` — خواندن و Deserialize کردن بدنه JSON

`Json<T>` بررسی می‌کند که هدر `Content-Type` برابر `application/json` (یا `+json`) باشد، بدنه را تا سقف مجاز (**پیش‌فرض: ۲ مگابایت** در Axum) بافر می‌کند و آن را به نوع `T: DeserializeOwned` تبدیل می‌نماید:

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

## ۳. استخراج اختیاری و کنترل‌شده در Axum 0.8

یکی از بهبودهای مهم **Axum 0.8** معرفی تریت‌های `OptionalFromRequestParts` و `OptionalFromRequest` است:

- **پیش از Axum 0.8:** قرار دادن یک Extractor داخل `Option<T>` *تمام* خطاها را قورت می‌داد؛ یعنی JSON خراب یا توکن نامعتبر هم بی‌سروصدا به `None` تبدیل می‌شد!
- **در Axum 0.8:** نوع `Option<T>` فقط زمانی `Ok(None)` برمی‌گرداند که ورودی واقعاً *وجود نداشته باشد*. اگر کلاینت JSON نامعتبر ارسال کند، Axum همچنان بلافاصله خطای `400`/`422` برمی‌گرداند.
- **کنترل صریح خطا با `Result<T, T::Rejection>`:** اگر می‌خواهید خود هندلر خطای Rejection را مدیریت کند، از `Result<Json<Payload>, JsonRejection>` استفاده کنید:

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

## ۴. نوشتن Extractor سفارشی (پشتیبانی بومی `async fn` در Axum 0.8)

Extractorهای سفارشی یکی از قوی‌ترین قابلیت‌های Axum هستند و کدهای تکراری (مانند خواندن هدر Tenant، استخراج Request ID، بررسی JWT و اعتبارسنجی ورودی) را به‌صورت کامل از بدنه هندلرها حذف می‌کنند.

در **Axum 0.8**، تریت‌های `FromRequestParts` و `FromRequest` به‌طور بومی از `async fn` پشتیبانی می‌کنند — **دیگر نیازی به `#[async_trait]` نیست**.

### مثال: Extractor سفارشی `TenantContext` (`FromRequestParts`)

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

اکنون هر هندلری که صرفاً `tenant: TenantContext` را در لیست پارامترهایش قرار دهد، به‌طور خودکار وجود هدر را الزام می‌کند و در صورت نبود آن، پیش از اجرای هندلر پاسخ `400 Bad Request` به فرمت JSON برمی‌گرداند.

---

## ۵. محدودسازی حجم بدنه درخواست (`DefaultBodyLimit`)

به‌صورت پیش‌فرض Axum حجم بدنه را برای `Json`، `String`، `Bytes` و `Form` روی **۲ مگابایت** محدود می‌کند تا سرور در برابر حملات پر شدن حافظه (OOM DoS) محافظت شود. می‌توانید این سقف را برای هر مسیر تنظیم کنید:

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

## ۶. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل استفاده از `Path<T>`، `Query<T>`، `HeaderMap`، `Json<T>`، `Result<Json<T>, JsonRejection>` و یک Extractor سفارشی بومی Axum 0.8 (`TenantContext`) را به نمایش می‌گذارد.

- **فایل منبع:** [003_extractors_and_custom.rs](../examples/src/bin/003_extractors_and_custom.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 003_extractors_and_custom
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 003_extractors_and_custom
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 003_extractors_and_custom -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 003_extractors_and_custom -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 003: Extractors & Custom FromRequestParts ===
GET  /users/42?page=2&limit=10          -> 200 OK
POST /tenants/acme/orders (valid)       -> 201 Created
POST /tenants/acme/orders (no header)   -> 400 Bad Request
POST /tenants/acme/orders (bad json)    -> 400 Bad Request
All Chapter 003 self-tests passed!
```

---

## ۷. اشتباهات رایج و تله‌ها

1. **قرار دادن `Json<T>` پیش از `Path<T>` یا `State<S>`:**
   - **نشانه:** خطای مبهم کامپایلر: `the trait bound fn(...): Handler<_, _> is not satisfied`.
   - **راه‌حل:** همیشه Extractorهای مصرف‌کننده بدنه (`Json`، `Form`، `String`، `Bytes`) را **آخرین پارامتر** بگذارید و هنگام توسعه از `#[axum::debug_handler]` برای دریافت پیام خطای دقیق کمک بگیرید.
2. **استفاده از دو Extractor مصرف‌کننده بدنه در یک هندلر (`body: String, Json(data): Json<MyType>`):**
   - **نشانه:** کامپایل نمی‌شود زیرا استریم بدنه HTTP تنها یک‌بار قابل خواندن است.
   - **راه‌حل:** `Bytes` را یک‌بار بخوانید (یا یک Extractor سفارشی `FromRequest` بنویسید که ابتدا امضای HMAC وب‌هوک را روی `Bytes` بررسی کند و سپس `serde_json::from_slice` را اجرا نماید).
3. **فراموش کردن هدر `Content-Type: application/json` در درخواست کلاینت:**
   - **نشانه:** Axum پیش از پارس JSON پاسخ `415 Unsupported Media Type` می‌دهد.
   - **راه‌حل:** همیشه در `curl` و تست‌ها هدر `Content-Type: application/json` را ارسال کنید.
4. **افزودن `#[async_trait]` روی `FromRequestParts` در Axum 0.8:**
   - **نشانه:** خطای عدم تطابق امضای تریت در زمان کامپایل.
   - **راه‌حل:** `#[async_trait]` را حذف کنید و مستقیم `async fn from_request_parts(...)` بنویسید.

---

## ۸. تمرین‌های عملی

1. **Extractor سفارشی کلید API:** یک `FromRequestParts` به نام `ApiKey(String)` پیاده‌سازی کنید که هدر `X-API-Key` را بخواند؛ در صورت نبود آن `401 Unauthorized` و در صورت کوتاه‌تر بودن از ۱۶ کاراکتر `403 Forbidden` برگرداند.
2. **صفحه‌بندی اعتبارسنجی‌شده:** یک Extractor به نام `ValidatedPagination` با `FromRequestParts` بسازید که در داخل خود `Query<Pagination>` را اجرا کند و مقادیر `limit == 0` یا `limit > 100` را با کد `422 Unprocessable Entity` رد نماید.
3. **بدنه JSON با بررسی امضای HMAC:** یک Extractor از نوع `FromRequest` بنویسید که هدر `X-Signature` و بایت‌های خام بدنه (`Bytes`) را یک‌بار بخواند، امضا را بررسی کند و تنها در صورت معتبر بودن، بدنه را به `T: DeserializeOwned` تبدیل نماید.

---

[→ فصل ۰۰۲](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۴ — پاسخ‌ها، کدهای وضعیت و IntoResponse ←](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_Persian.md)

</div>
