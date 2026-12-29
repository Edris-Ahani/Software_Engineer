<div dir="rtl">

# فصل ۰۰۷: میان‌افزارهای Tower و لایه‌ها (Middleware & Layers)

[English](007_Tower_Middleware_and_Layers_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۶: مدیریت خطا و اعتبارسنجی](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_Persian.md) · [بعدی: فصل ۰۰۸ — پایگاه‌های داده: PostgreSQL، SQLx و SeaORM ←](../008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. انتزاع‌های **`Service<Request>`** و **`Layer<S>`** در Tower و نحوه ساخت خط لوله میان‌افزار Axum روی آن‌ها را درک کنید.
2. درباره **ترتیب اجرای لایه‌ها** (پایین به بالا در `.layer()` در برابر بالا به پایین در `ServiceBuilder`) و تفاوت **`.layer()`** با **`.route_layer()`** به‌طور دقیق استدلال نمایید.
3. میان‌افزارهای سبک و دارای State را با **`axum::middleware::from_fn`** و **`axum::middleware::from_fn_with_state`** بنویسید.
4. یک پشته پروداکشن از لایه‌های **`tower-http`** (شامل Tracing، Request ID، CORS، Timeout، فشرده‌سازی، CatchPanic و محدودیت بدنه) را به‌درستی ترکیب کنید.

---

## ۱. مدل ذهنی Tower: دو تریت `Service` و `Layer`

Axum هیچ سیستم میان‌افزار اختصاصی ندارد. در عوض خود `Router` در Axum تریت `tower::Service<http::Request<Body>>` را پیاده‌سازی می‌کند و هر میان‌افزار یک `tower::Layer<S>` است که یک سرویس درونی را در لایه جدیدی می‌پیچد:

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

به لطف این **مدل پیازی (Onion Model)**، هر لایه دو نقطه کنترلی دارد:
1. **پیش از `next.run(request).await`:** بررسی یا تغییر هدرها، افزودن داده به `Extensions`، اعمال Timeout/احراز هویت یا قطع زودهنگام درخواست با پاسخ خطا.
2. **پس از `next.run(request).await`:** اندازه‌گیری زمان پاسخ‌گویی، افزودن هدرهای خروجی (`X-Response-Time-Ms` یا هدرهای امنیتی)، فشرده‌سازی بدنه پاسخ یا ثبت لاگ ساختاریافته.

---

## ۲. تسلط بر ترتیب اجرای لایه‌ها (رایج‌ترین تله!)

### ۲.۱ زنجیره `.layer(...)` از پایین به بالا اجرا می‌شود

هر فراخوانی `.layer(...)` تمام لایه‌های *بالای* خود را دربر می‌گیرد؛ بنابراین **آخرین `.layer(...)` روی درخواست ورودی زودتر از همه اجرا می‌شود**:

```rust
// Execution order for REQUEST:  layer_3 -> layer_2 -> layer_1 -> handler
// Execution order for RESPONSE: handler -> layer_1 -> layer_2 -> layer_3
let app = Router::new()
    .route("/", get(handler))
    .layer(layer_1)
    .layer(layer_2)
    .layer(layer_3);
```

### ۲.۲ `tower::ServiceBuilder` از بالا به پایین اجرا می‌شود (پیشنهادی!)

برای جلوگیری از خطای ذهنی برعکس شدن ترتیب، لایه‌ها را درون `tower::ServiceBuilder` ترکیب کنید که دقیقاً به ترتیب خواندن **از بالا به پایین** اجرا می‌شود:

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

### ۲.۳ تفاوت `.layer()` و `.route_layer()`

| متد | اجرا روی مسیرهای منطبق | اجرا روی `404` / `fallback` | کاربرد متداول |
| :--- | :---: | :---: | :--- |
| **`.layer(...)`** | بله | **بله** | Request ID، Tracing، CORS، CatchPanic، Timeout سراسری |
| **`.route_layer(...)`** | بله | **خیر** | گارد احراز هویت، بررسی نقش (RBAC)، محدودیت نرخ مسیرهای خاص (تا مسیر ناموجود `404` به `401` تبدیل نشود) |

> **نکته کلیدی:** هر دو متد `.layer(...)` و `.route_layer(...)` تنها مسیرهایی را پوشش می‌دهند که **پیش از** فراخوانی آن‌ها ثبت شده‌اند. مسیرهایی که *بعداً* اضافه یا `merge` شوند تحت تأثیر قرار نمی‌گیرند؛ این ویژگی جداسازی مسیرهای عمومی از خصوصی را فوق‌العاده تمیز می‌کند.

---

## ۳. نوشتن میان‌افزار سفارشی با `from_fn` و `from_fn_with_state`

در ۹۵٪ کاربردهای واقعی نیازی به پیاده‌سازی دستی و طولانی `tower::Service` با `Pin<Box<dyn Future>>` نیست. از `axum::middleware::from_fn` یا `from_fn_with_state` استفاده کنید:

### ۳.۱ میان‌افزار سنجش زمان پاسخ (`from_fn`)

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

### ۳.۲ میان‌افزار محافظت با کلید API و State (`from_fn_with_state`)

توابع میان‌افزار می‌توانند پیش از `request: Request, next: Next` از **هر Extractorای** (مانند `State<S>` و `HeaderMap`) استفاده کنند و در صورت نامعتبر بودن، بدون اجرای `next.run(...)` پاسخ خطا برگردانند:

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

## ۴. لایه‌های حیاتی `tower-http` برای APIهای پروداکشن

کتابخانه رسمی `tower-http` (نسخه `0.6` سازگار با Axum 0.8 و `http 1.x`) لایه‌های آزموده‌شده زیر را فراهم می‌کند:

| لایه | کاربرد | نکته کلیدی پروداکشن |
| :--- | :--- | :--- |
| `CatchPanicLayer` | تبدیل Panic هندلر به HTTP `500` به‌جای قطع ناگهانی سوکت TCP | در بیرونی‌ترین لایه قرار دهید |
| `SetRequestIdLayer` + `PropagateRequestIdLayer` | تولید `X-Request-ID` (UUID) و کپی آن به هدر پاسخ | *پیش از* `TraceLayer` قرار دهید تا در لاگ‌ها ثبت شود |
| `TraceLayer::new_for_http()` | ثبت Spanهای ساختاریافته `tracing` برای درخواست، تأخیر و خطاها | با `make_span_with` شناسه درخواست و مسیر را ضمیمه کنید |
| `CorsLayer` | مدیریت سیاست‌های Cross-Origin مرورگر | هرگز `allow_origin(Any)` را با `allow_credentials(true)` ترکیب نکنید |
| `TimeoutLayer` | لغو هندلرهای کند پس از مهلت مشخص SLA | با `with_status_code` پاسخ `408` می‌سازد و Future را لغو می‌کند |
| `CompressionLayer` | فشرده‌سازی خودکار پاسخ با `gzip` / `br` / `zstd` | بر اساس هدر `Accept-Encoding` مذاکره می‌کند |
| `RequestBodyLimitLayer` / `DefaultBodyLimit` | جلوگیری از مصرف بی‌رویه RAM در برابر بدنه حجیم | به‌صورت سراسری اعمال کرده و فقط در مسیر آپلود بازتر کنید |
| `SensitiveHeadersLayer` | مخفی‌سازی هدرهای `Authorization` و `Cookie` در لاگ‌ها | ضروری برای انطباق امنیتی و حفظ حریم خصوصی |

---

## ۵. چه زمانی `tower::Layer` و `tower::Service` را دستی پیاده‌سازی کنیم؟

برای ۹۵٪ میان‌افزارهای داخل اپلیکیشن، **`axum::middleware::from_fn`** بهترین انتخاب است. تنها زمانی سراغ پیاده‌سازی مستقیم `tower::Layer<S>` و `tower::Service<Request>` بروید که:
- در حال انتشار یک **کتابخانه مستقل از فریم‌ورک** هستید که باید روی Axum، Tonic (gRPC) و Hyper بدون وابستگی به `axum` کار کند.
- به **کنترل Backpressure** در متد `Service::poll_ready` نیاز دارید (مانند محدودکننده نرخ توزیع‌شده یا سمافور همزمانی که پیش از بافر کردن درخواست، بار اضافی را رد می‌کند).

---

## ۶. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل ترتیب اجرای لایه‌ها در `ServiceBuilder`، میان‌افزار زمان‌سنجی `from_fn` (`X-Response-Time-Ms`)، محافظت با کلید API از طریق `from_fn_with_state` و `.route_layer(...)` و تزریق داده در `Extensions` را تست می‌کند.

- **فایل منبع:** [007_tower_middleware_and_layers.rs](../examples/src/bin/007_tower_middleware_and_layers.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 007: Tower Middleware & Layers ===
GET /public               -> 200 OK | x-response-time-ms present
GET /secret (no key)      -> 401 Unauthorized | x-response-time-ms present
GET /secret (valid key)   -> 200 OK | actor injected via Extension
GET /does-not-exist       -> 404 Not Found (route_layer did NOT turn 404 into 401)
All Chapter 007 self-tests passed!
```

---

## ۷. اشتباهات رایج و تله‌ها

1. **ترتیب معکوس لایه‌ها با زنجیره‌کردن `.layer(a).layer(b)`:**
   - **نشانه:** `TraceLayer` هدر `X-Request-ID` را نمی‌بیند یا مرورگر روی خطای `401` با خطای CORS مواجه می‌شود چون `CorsLayer` *داخل* لایه احراز هویت قرار گرفته است!
   - **راه‌حل:** همیشه از `ServiceBuilder` (ترتیب بالا به پایین) استفاده کنید و `CorsLayer` را *بیرون* از لایه احراز هویت قرار دهید.
2. **استفاده از `.layer(auth)` روی کل روتر به‌جای `.route_layer(auth)` روی زیرروتر محافظت‌شده:**
   - **نشانه:** مسیر `/health` یا مسیرهای ناموجود `404` به‌اشتباه `401 Unauthorized` برمی‌گردانند.
   - **راه‌حل:** مسیرهای عمومی را جدا نگه دارید و احراز هویت را با `.route_layer(...)` تنها روی زیرروتر خصوصی اعمال کنید.
3. **خواندن بدنه درخواست در میان‌افزار و فراموش کردن بازسازی آن:**
   - **نشانه:** هندلر `Json<T>` بعدی بدنه خالی دریافت می‌کند!
   - **راه‌حل:** برای بررسی بدنه (مثل اعتبارسنجی HMAC)، یا از یک Extractor سفارشی `FromRequest` استفاده کنید (اولویت اول)، یا درخواست را به `(parts, body)` بشکنید، بایت‌ها را با سقف حجم بخوانید و با `Request::from_parts(parts, Body::from(bytes))` دوباره بسازید.
4. **استفاده مستقیم از `tower::timeout::TimeoutLayer` بدون `HandleErrorLayer`:**
   - **نشانه:** خطای کامپایل چون نوع خطای آن `BoxError` است اما Axum نیازمند `Infallible` است.
   - **راه‌حل:** از **`tower_http::timeout::TimeoutLayer::with_status_code(...)`** استفاده کنید که مستقیم پاسخ HTTP با `Error = Infallible` برمی‌گرداند.

---

## ۸. تمرین‌های عملی

1. **آزمایش ترتیب اجرا:** دو میان‌افزار `layer_a` و `layer_b` بنویسید که پیش و پس از `next.run(req).await` مقادیر مشخصی به هدر `X-Order` اضافه کنند؛ آن‌ها را با `ServiceBuilder::new().layer(a).layer(b)` وصل کنید و ترتیب دقیق نهایی را در یک تست بررسی نمایید.
2. **محدودکننده همزمانی با سمافور:** یک میان‌افزار با `Arc<tokio::sync::Semaphore>` با ظرفیت ۲ بسازید که با `try_acquire_owned()` در صورت اشباع بلافاصله `429 Too Many Requests` همراه با هدر `Retry-After: 1` برگرداند.
3. **لایه هدرهای امنیتی:** یک میان‌افزار `from_fn` بنویسید که هدرهای `X-Content-Type-Options: nosniff`، `X-Frame-Options: DENY` و `Referrer-Policy: no-referrer` را روی تمام پاسخ‌ها اضافه کند.

---

[→ فصل ۰۰۶](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۸ — پایگاه‌های داده: PostgreSQL، SQLx و SeaORM ←](../008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_Persian.md)

</div>
