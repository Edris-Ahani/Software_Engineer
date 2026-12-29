<div dir="rtl">

# فصل ۰۱۱: مشاهده‌پذیری (Observability): Tracing، لاگینگ و متریک

[نسخه انگلیسی](011_Observability_Tracing_Logging_and_Metrics_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۱۰](../010_Streaming_SSE_WebSockets_and_Uploads/010_Streaming_SSE_WebSockets_and_Uploads_Persian.md) · [فصل بعدی: فصل ۰۱۲](../012_Testing_Axum_Applications/012_Testing_Axum_Applications_Persian.md)

در Rust ناهمزمان (Async)، صدها درخواست به‌صورت همزمان روی یک ترد سیستم‌عامل در هم تنیده می‌شوند. خطوط ساده `println!` یا لاگ‌های بدون ساختار به‌سرعت به انبوهی ناخوانا تبدیل می‌شوند که مشخص نیست کدام خطای SQL متعلق به کدام درخواست HTTP بوده است. اکوسیستم **`tracing`** در Rust این مشکل را با **Spanها و رویدادهای ساخت‌یافته و آگاه از Async** حل می‌کند. با ترکیب آن با انتشار `X-Request-ID` در `tower-http`، پروب‌های سلامت Kubernetes و متریک‌های Prometheus، دید کاملی به تک‌تک میلی‌ثانیه‌های ترافیک Production خواهید داشت.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. کتابخانه `tracing-subscriber` را با `EnvFilter` طوری پیکربندی کنید که در محیط توسعه خروجی خوانا و در محیط Production **لاگ‌های JSON ساخت‌یافته** تولید کند.
2. شناسه یکتای **`X-Request-ID`** را با `tower-http` در درخواست ورودی، Spanهای Tracing و پاسخ HTTP منتشر کنید.
3. از `#[tracing::instrument(skip(...))]` به‌درستی استفاده کنید تا نه اسرار نشت کنند و نه Spanها سنگین شوند.
4. تفاوت **Liveness (`/health/live`)** و **Readiness (`/health/ready`)** را برای Kubernetes، Docker و Load Balancerها پیاده‌سازی کنید.
5. تاخیر، نرخ درخواست و خطاهای HTTP را در قالب **Prometheus (`/metrics`)** با کاردینالیتی کنترل‌شده ثبت کنید و با **OpenTelemetry** آشنا شوید.

---

## ۱. لاگینگ ساخت‌یافته با `tracing` و `tracing-subscriber`

برخلاف لاگرهای سنتی، `tracing` بین **Span** (یک بازه زمانی همراه با فیلدهای کلید-مقدار مانند `http_request{request_id="...", method="POST"}`) و **Event** (یک لحظه زمانی داخل Span) تفکیک قائل می‌شود. هر `tracing::info!` یا `tracing::error!` داخل هندلر یا Repository به‌صورت خودکار تمام فیلدهای Span والد خود را به ارث می‌برد.

```rust
use tracing_subscriber::{EnvFilter, fmt, layer::SubscriberExt, util::SubscriberInitExt};

pub fn init_telemetry(json_output: bool) {
    let env_filter = EnvFilter::try_from_default_env()
        .unwrap_or_else(|_| EnvFilter::new("info,tower_http=debug,sqlx::query=warn"));

    let registry = tracing_subscriber::registry().with(env_filter);

    if json_output {
        // Production: machine-parsable JSON for Loki, Datadog, ELK, or CloudWatch
        registry
            .with(
                fmt::layer()
                    .json()
                    .with_current_span(true)
                    .with_span_list(true)
                    .with_target(true),
            )
            .init();
    } else {
        // Local development: readable colored output
        registry.with(fmt::layer().pretty()).init();
    }
}
```

### استفاده ایمن از `#[tracing::instrument]`

افزودن `#[tracing::instrument]` به توابع Async باعث می‌شود هنگام هر Poll وارد Span شده و هنگام Yield از آن خارج شوند. **همیشه State، Pool دیتابیس، رمز عبور و بدنه بزرگ را `skip` کنید**:

```rust
use axum::extract::{Path, State};
use tracing::instrument;

#[instrument(
    name = "tasks.get_by_id",
    skip(state),
    fields(task_id = %id)
)]
pub async fn get_task(
    State(state): State<AppState>,
    Path(id): Path<uuid::Uuid>,
) -> Result<String, axum::http::StatusCode> {
    tracing::info!("loading task from repository");
    // Every nested async call inherits `task_id` AND the outer `request_id`!
    let _ = state;
    Ok(format!("task:{id}"))
}
```

---

## ۲. همبستگی درخواست‌ها با `X-Request-ID` و `TraceLayer`

وقتی کاربری خطای `500 Internal Server Error` گزارش می‌دهد، وجود هدر `X-Request-ID` در پاسخ HTTP باعث می‌شود با یک UUID واحد تمام خطوط لاگ همان درخواست را در سیستم لاگ پیدا کنید.

ترتیب لایه‌های Tower (فصل ۰۰۷) اینجا بسیار حیاتی است: **`SetRequestIdLayer` باید بیرون از `TraceLayer` قرار بگیرد** تا هنگام ساخت Span توسط `TraceLayer`، شناسه درخواست از قبل تولید شده باشد!

```rust
use axum::{
    Router,
    extract::MatchedPath,
    http::{HeaderName, Request},
};
use tower::ServiceBuilder;
use tower_http::{
    request_id::{MakeRequestUuid, PropagateRequestIdLayer, SetRequestIdLayer},
    trace::{DefaultOnResponse, TraceLayer},
};
use tracing::Level;

pub fn add_observability_layers(router: Router) -> Router {
    let request_id_header = HeaderName::from_static("x-request-id");

    let layers = ServiceBuilder::new()
        // 1. Generate UUID v4 if client did not already supply X-Request-ID
        .layer(SetRequestIdLayer::new(
            request_id_header.clone(),
            MakeRequestUuid,
        ))
        // 2. Open a structured tracing span containing method, matched route template, and request_id
        .layer(
            TraceLayer::new_for_http()
                .make_span_with(|req: &Request<_>| {
                    let matched_path = req
                        .extensions()
                        .get::<MatchedPath>()
                        .map(MatchedPath::as_str)
                        .unwrap_or("unmatched");
                    let request_id = req
                        .headers()
                        .get("x-request-id")
                        .and_then(|v| v.to_str().ok())
                        .unwrap_or("missing");

                    tracing::info_span!(
                        "http_request",
                        method = %req.method(),
                        matched_path = %matched_path,
                        request_id = %request_id,
                    )
                })
                .on_response(DefaultOnResponse::new().level(Level::INFO)),
        )
        // 3. Copy X-Request-ID onto the outgoing HTTP response
        .layer(PropagateRequestIdLayer::new(request_id_header));

    router.layer(layers)
}
```

> **چرا `MatchedPath` (`/api/v1/users/{id}`) را به‌جای URI خام ثبت کنیم؟** URI خام ممکن است حاوی توکن در Query String (`?token=...`) باشد و در سیستم متریک باعث انفجار کاردینالیتی شود. ثبت الگوی مسیر هم حریم خصوصی را حفظ می‌کند و هم حافظه متریک را ایمن نگه می‌دارد.

---

## ۳. پروب‌های سلامت: Liveness در برابر Readiness

ارکستراتورها (Kubernetes، Docker Compose، ECS و Coolify) به دو پروب مجزا متکی هستند و ترکیب اشتباه آن‌ها می‌تواند باعث قطع سراسری سرویس شود:

| پروب | مسیر | چه چیزی را بررسی می‌کند؟ | واکنش در صورت خطا |
| :--- | :--- | :--- | :--- |
| **Liveness** | `GET /health/live` | زنده بودن Event Loop پروسه (بدون هیچ I/O خارجی!) | کانتینر **کشته و Restart** می‌شود |
| **Readiness** | `GET /health/ready` | در دسترس بودن وابستگی‌های حیاتی (مثل `SELECT 1` در PostgreSQL یا `PING` در Redis با Timeout کوتاه ۱ ثانیه‌ای) و نبودن در حالت Drain | کانتینر بدون Restart **از Load Balancer خارج** می‌شود |

اگر `/health/live` دیتابیس را چک کند و دیتابیس ۵ ثانیه دچار Failover شود، Kubernetes همزمان تمام Podهای سالم API را ری‌استارت می‌کند! پس `/health/live` را کاملاً درون‌پروسه‌ای نگه دارید:

```rust
use axum::{Json, extract::State, http::StatusCode, response::IntoResponse};
use serde_json::json;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

#[derive(Clone)]
pub struct HealthState {
    pub is_ready: Arc<AtomicBool>,
}

pub async fn liveness() -> impl IntoResponse {
    (StatusCode::OK, Json(json!({ "status": "alive" })))
}

pub async fn readiness(State(health): State<HealthState>) -> impl IntoResponse {
    if health.is_ready.load(Ordering::Acquire) {
        (StatusCode::OK, Json(json!({ "status": "ready" })))
    } else {
        (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(json!({ "status": "not_ready" })),
        )
    }
}
```

---

## ۴. متریک‌های Prometheus و OpenTelemetry

### Middleware ثبت متریک‌های Prometheus

با کریت‌های `metrics` و `metrics-exporter-prometheus` (یا شمارنده‌های سبک `AtomicU64`) سیگنال‌های طلایی **RED** را پایش کنید: **Rate** (نرخ درخواست)، **Errors** (تعداد خطای 5xx) و **Duration** (هیستوگرام تاخیر):

```rust
use axum::{
    extract::{MatchedPath, Request},
    middleware::Next,
    response::Response,
};
use std::time::Instant;

pub async fn track_http_metrics(req: Request, next: Next) -> Response {
    let start = Instant::now();
    let method = req.method().as_str().to_owned();
    let path = req
        .extensions()
        .get::<MatchedPath>()
        .map(|p| p.as_str().to_owned())
        .unwrap_or_else(|| "unmatched".to_owned());

    let response = next.run(req).await;
    let status = response.status().as_u16().to_string();
    let elapsed_secs = start.elapsed().as_secs_f64();

    // Example with `metrics` facade crate:
    // metrics::counter!("http_requests_total", "method" => method.clone(), "path" => path.clone(), "status" => status).increment(1);
    // metrics::histogram!("http_request_duration_seconds", "method" => method, "path" => path).record(elapsed_secs);

    tracing::debug!(%method, %path, %status, elapsed_secs, "recorded http metrics");
    response
}
```

> **نکته امنیتی:** مسیر `/metrics` را فقط روی یک پورت داخلی (مانند `127.0.0.1:9090` یا شبکه داخلی VPC) باز کنید و هرگز مستقیم به اینترنت عمومی عرضه نکنید؛ زیرا توپولوژی مسیرها و الگوی خطای سرویس را افشا می‌کند.

### Tracing توزیع‌شده با OpenTelemetry

از آنجا که `tracing` معماری لایه‌ای دارد، افزودن Tracing توزیع‌شده (Jaeger، Tempo، Honeycomb یا Datadog) نیاز به هیچ تغییری در هندلرها ندارد: کافی است لایه `tracing_opentelemetry::layer().with_tracer(otel_tracer)` را به `tracing_subscriber::registry()` متصل کرده و هدر W3C `traceparent` را در فراخوانی‌های خروجی `reqwest` منتقل کنید.

---

## مثال اجرایی

مثال اجرایی این فصل را بررسی و اجرا کنید: [011_tracing_health_and_metrics.rs](../examples/src/bin/011_tracing_health_and_metrics.rs).

این مثال موارد زیر را نشان می‌دهد:
- Spanهای ساخت‌یافته `tracing` همراه با تولید و بازگرداندن `X-Request-ID`.
- تفکیک مسیرهای `/health/live` و `/health/ready`.
- خروجی متریک در قالب متنی سازگار با Prometheus روی مسیر `/metrics`.

دستورات اجرا از داخل پوشه `096_Rust_Axum/`:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics
cmd /c cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics -- --serve
```

### لینوکس و مک (Linux / macOS)

```bash
cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics
cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics -- --serve
```

---

## اشتباهات رایج و دام‌های پرتکرار

1. **برچسب‌های متریک با کاردینالیتی بالا (High Cardinality):** قرار دادن مسیر خام (`/users/550e8400-...`)، `user_id` یا `request_id` داخل Labelهای Prometheus باعث انفجار حافظه و سقوط Prometheus می‌شود. همیشه از `MatchedPath` (`/users/{id}`) استفاده کنید.
2. **قرار دادن `TraceLayer` بیرون از `SetRequestIdLayer`:** اگر `TraceLayer` قبل از `SetRequestIdLayer` اجرا شود، مقدار `x-request-id` داخل `make_span_with` همیشه خالی خواهد بود.
3. **نشت رمز عبور از طریق `#[instrument]`:** فراموش کردن `skip(payload)` روی هندلر Login باعث ثبت رمز عبور خام در لاگ می‌شود! همیشه فیلدهای حساس را `skip` کنید و از نوع سفارشی با خروجی `"[REDACTED]"` در `Debug` استفاده نمایید.
4. **چک کردن دیتابیس داخل `/health/live`:** یک اختلال کوتاه در دیتابیس باعث ری‌استارت زنجیره‌ای تمام Podهای اپلیکیشن می‌شود.
5. **فراموش کردن مقداردهی Subscriber:** بدون فراخوانی `init()` روی `tracing_subscriber`، تمام رویدادهای `tracing::info!` بی‌سروصدا دور ریخته می‌شوند.

---

## تمرین‌های کوتاه

1. **Middleware هشدار درخواست کند:** یک لایه `middleware::from_fn` بنویسید که زمان اجرای هر درخواست را اندازه بگیرد و اگر از ۲۵۰ میلی‌ثانیه بیشتر شد یک `tracing::warn!` شامل `elapsed_ms`، `method` و `matched_path` ثبت کند.
2. **فلگ Readiness هنگام خاموش شدن:** یک `draining: Arc<AtomicBool>` به State اضافه کنید که با شروع Shutdown برابر `true` شود تا `/health/ready` بلافاصله `503 Service Unavailable` برگرداند اما `/health/live` تا پایان تخلیه درخواست‌ها `200 OK` بماند.
3. **غنی‌سازی Span با هدرهای کلاینت:** تابع `make_span_with` را طوری گسترش دهید که هدر `User-Agent` (محدود به ۶۴ کاراکتر) را نیز در Span ثبت کند.

</div>