<div dir="rtl">

# فصل ۰۰۴: پاسخ‌ها، کدهای وضعیت و `IntoResponse`

[English](004_Responses_Status_Codes_and_IntoResponse_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۳: Extractorها: Path، Query، Header و JSON](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_Persian.md) · [بعدی: فصل ۰۰۵ — مدیریت State و تزریق وابستگی ←](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. سازوکار تریت‌های **`IntoResponse`** و **`IntoResponseParts`** را برای تبدیل مقادیر Rust به پاسخ HTTP درک کنید.
2. کدهای وضعیت، هدرهای سفارشی، HTML، ریدایرکت و JSON را به‌شکل تمیز با **تاپل‌های پاسخ (Response Tuples)** ترکیب نمایید.
3. پاسخ‌های چندشاخه‌ای را با **`Result<T, E>`**، `enum` سفارشی یا `.into_response()` بدون برخورد به خطای عدم تطابق نوع در `impl IntoResponse` مدیریت کنید.
4. پوشش‌های پاسخ قابل استفاده مجدد (مانند `ApiResponse<T>`) بسازید و خطاهای پیچیده هندلرها را بلافاصله با **`#[axum::debug_handler]`** عیب‌یابی نمایید.

---

## ۱. تریت `IntoResponse`

هر هندلر در Axum باید نوعی برگرداند که تریت `axum::response::IntoResponse` را پیاده‌سازی کرده باشد:

```rust
pub trait IntoResponse {
    fn into_response(self) -> Response;
}
```

Axum به‌صورت آماده `IntoResponse` را برای انواع پرکاربرد پیاده‌سازی کرده است:

| نوع خروجی | کد وضعیت پیش‌فرض | هدر `Content-Type` | توضیحات |
| :--- | :--- | :--- | :--- |
| `()` | `200 OK` | ندارد | بدنه خالی |
| `StatusCode` | کد داده‌شده | ندارد | عالی برای `204 No Content` و `202 Accepted` |
| `&'static str` / `String` | `200 OK` | `text/plain; charset=utf-8` | بدون کپی برای `&'static str` |
| `Vec<u8>` / `Bytes` | `200 OK` | `application/octet-stream` | داده‌های باینری |
| `Json<T>` (`T: Serialize`) | `200 OK` | `application/json` | در صورت خطای سریال‌سازی `500` برمی‌گرداند |
| `Html<T>` | `200 OK` | `text/html; charset=utf-8` | صفحات یا قطعات HTML |
| `Redirect` | `303` / `307` / `308` | ندارد + هدر `Location` | `Redirect::to(...)`، `temporary(...)`، `permanent(...)` |
| `Result<T, E>` | بسته به حالت | بسته به حالت | هر دو `T` و `E` باید `IntoResponse` باشند |

---

## ۲. ترکیب پاسخ‌ها با تاپل‌ها و `IntoResponseParts`

به‌ندرت لازم است `http::Response::builder()` را دستی بسازید. Axum اجازه می‌دهد پاسخ را به‌صورت اعلانی با تاپل بسازید:

- `(StatusCode, body)`
- `(HeaderMap, body)` یا `([(HeaderName, &str); N], body)`
- `(StatusCode, AppendHeaders([...]), body)`
- `(StatusCode, headers, extensions, body)`

**قانون:** **آخرین عنصر** تاپل پاسخ باید `IntoResponse` باشد (تأمین‌کننده بدنه)، و تمام عناصر قبلی باید `IntoResponseParts` را پیاده‌سازی کنند (اصلاح وضعیت، هدرها یا Extensionها).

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

> **چرا برای هدرهای تکراری از `AppendHeaders` به‌جای `HeaderMap` استفاده کنیم؟**
> متد `.insert(...)` در `HeaderMap` مقدار قبلی یک کلید را بازنویسی می‌کند، اما `AppendHeaders` هر هدر را اضافه (Append) می‌کند — که برای ارسال چند هدر `Set-Cookie` در یک پاسخ حیاتی است.

---

## ۳. بازگرداندن انواع مختلف پاسخ از یک هندلر

یکی از خطاهای کلاسیک در Rust زمانی رخ می‌دهد که شاخه‌های `if` یا `match` انواع متفاوتی برمی‌گردانند در حالی که امضای تابع `-> impl IntoResponse` است:

```rust
// DOES NOT COMPILE: `if` branch returns StatusCode, `else` returns Json<...>
// async fn broken(found: bool) -> impl IntoResponse {
//     if found { Json(json!({"ok": true})) } else { StatusCode::NOT_FOUND }
// }
```

در Rust، عبارت `impl Trait` در خروجی نیازمند **یک نوع عینی (Concrete Type) واحد** در تمام مسیرهای اجراست. سه راه‌حل تمیز وجود دارد:

### روش اول (بهترین برای منطق کسب‌وکار): بازگرداندن `Result<T, AppError>`

زمانی که شاخه‌بندی بین «موفقیت و خطا» است، همیشه `Result<Json<T>, AppError>` برگردانید (به‌طور کامل در فصل ۰۰۶ بررسی می‌شود).

### روش دوم (بهترین برای حالت‌های دامنه): `enum` اختصاصی پاسخ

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

### روش سوم (راه‌حل سریع محلی): بازگرداندن `Response`

روی هر شاخه `.into_response()` صدا بزنید و نوع یکپارچه `axum::response::Response` را برگردانید.

---

## ۴. ساخت پوشش پاسخ استاندارد (`ApiResponse<T>`)

بسیاری از APIهای پروداکشن ساختار خروجی و هدرهای استاندارد (مثل نسخه API) را از طریق یک Wrapper جنریک یکپارچه می‌کنند:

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

به این ترتیب هندلرها بسیار خوانا و خودتوصیف می‌شوند:

```rust
async fn get_health() -> ApiResponse<serde_json::Value> {
    ApiResponse::ok(serde_json::json!({ "healthy": true }))
}
```

---

## ۵. عیب‌یابی سریع هندلرها با `#[axum::debug_handler]`

هندلرهای Axum بر پایه پیاده‌سازی‌های جنریک تریت `Handler<T, S>` کار می‌کنند. وقتی اشتباهی رخ دهد — مثل برگرداندن نوعی که `IntoResponse` ندارد، قرار دادن `Json<T>` پیش از `State<S>` یا نگه داشتن یک مقدار `!Send` (مانند `std::rc::Rc` یا `std::sync::MutexGuard`) در طول یک `.await` — پیام خام `rustc` ممکن است طولانی و گنگ باشد.

قابلیت `macros` را روی `axum` فعال کنید (`axum = { version = "0.8", features = ["macros"] }`) و بالای هندلر `#[axum::debug_handler]` بگذارید:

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

به‌جای ۴۰ خط خطای Trait Bound، ماکروی `#[debug_handler]` دقیقاً علت را اعلام می‌کند:
- *"Json must be the last argument"*
- *"Future returned by handler is not `Send`: `MutexGuard` is held across await"*
- *"Return type does not implement `IntoResponse`"*

> **نکته:** `#[debug_handler]` در بیلدهای Release **هیچ سربار زمان اجرا ندارد**.

---

## ۶. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل تاپل‌های پاسخ، `AppendHeaders`، `Html`، `Redirect`، پوشش سفارشی `ApiResponse<T>` و یک `enum` چندحالته `IntoResponse` را پیاده‌سازی و با `oneshot` تست می‌کند.

- **فایل منبع:** [004_responses_and_into_response.rs](../examples/src/bin/004_responses_and_into_response.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 004_responses_and_into_response
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 004_responses_and_into_response
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 004_responses_and_into_response -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 004_responses_and_into_response -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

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

## ۷. اشتباهات رایج و تله‌ها

1. **ترتیب غلط تاپل مثل `(Json(body), StatusCode::CREATED)`:**
   - **نشانه:** کامپایل نمی‌شود زیرا `StatusCode` باید *پیش از* بدنه قرار بگیرد (`(StatusCode::CREATED, Json(body))`).
   - **راه‌حل:** همیشه ابتدا کد وضعیت، سپس هدرها و در نهایت بدنه را بگذارید.
2. **بازگرداندن انواع ناهمگون با `impl IntoResponse`:**
   - **نشانه:** خطای `if and else have incompatible types`.
   - **راه‌حل:** از `Result<T, E>`، یک `enum` اختصاصی یا `axum::response::Response` استفاده کنید.
3. **افشای خطاهای داخلی با `format!("{err:?}")` در پاسخ HTTP:**
   - **نشانه:** لو رفتن کوئری‌های SQL، نام جدول‌ها یا مسیر فایل‌ها برای مهاجمان.
   - **راه‌حل:** جزئیات کامل را سمت سرور با `tracing::error!` لاگ کنید و به کلاینت پیام امن و ساختاریافته برگردانید.
4. **بازنویسی چند هدر `Set-Cookie` با `HeaderMap::insert`:**
   - **نشانه:** تنها آخرین کوکی به مرورگر می‌رسد.
   - **راه‌حل:** از `AppendHeaders` یا `HeaderMap::append` استفاده کنید.

---

## ۸. تمرین‌های عملی

1. **مذاکره محتوا (Content Negotiation با هدر `Accept`):** هندلر `GET /status` را بنویسید که هدر `Accept` را بخواند؛ اگر شامل `text/html` بود خروجی `Html("<h1>OK</h1>")` و در غیر این صورت `Json(json!({"status": "ok"}))` را با استفاده از یک `enum` سفارشی `NegotiatedResponse` برگرداند.
2. **پوشش صفحه‌بندی‌شده:** ساختار `PaginatedResponse<T>` را بسازید که فیلدهای `page`، `limit` و `total` را در بدنه JSON قرار دهد و به‌صورت خودکار هدر `X-Total-Count` را در `IntoResponse` اضافه کند.
3. **پاسخ `304 Not Modified` و `ETag`:** هندلر `GET /config` را بنویسید که هدر `If-None-Match` را با یک ETag ثابت (`"v1-abc"`) مقایسه کند؛ در صورت تطابق `304 Not Modified` با بدنه خالی و در غیر این صورت `200 OK` همراه با هدر `ETag` و بدنه JSON برگرداند.

---

[→ فصل ۰۰۳](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۵ — مدیریت State و تزریق وابستگی ←](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_Persian.md)

</div>
