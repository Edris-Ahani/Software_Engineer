<div dir="rtl">

# فصل ۰۱۲: تست‌نویسی اپلیکیشن‌های Axum

[نسخه انگلیسی](012_Testing_Axum_Applications_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۱۱](../011_Observability_Tracing_Logging_and_Metrics/011_Observability_Tracing_Logging_and_Metrics_Persian.md) · [فصل بعدی: فصل ۰۱۳](../013_OpenAPI_Swagger_and_Clean_Architecture/013_OpenAPI_Swagger_and_Clean_Architecture_Persian.md)

یکی از بزرگ‌ترین مزایای معماری Axum این است که `Router` در واقع یک `Service<Request<Body>, Response = Response<Body>>` استاندارد Tower است. این یعنی می‌توانید **تست‌های کامل مسیریابی HTTP، Extractorها، Middlewareها و مدیریت خطا را کاملاً در حافظه — بدون باز کردن هیچ پورت TCP، بدون تداخل پورت و با سرعت زیر یک میلی‌ثانیه** اجرا کنید و در مواقع نیاز (مانند WebSocket یا `ConnectInfo`) به‌سادگی از سوکت‌های موقت `127.0.0.1:0` استفاده کنید.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. اپلیکیشن خود را با تابع کارخانه‌ای **`build_app(state: AppState) -> Router`** ساختاردهی کنید تا `main.rs` و تمام تست‌ها دقیقاً روی یک استک مسیریابی و Middleware مشترک اجرا شوند.
2. تست‌های یکپارچه سریع و بدون پورت را با **`tower::ServiceExt::oneshot`** و `http_body_util::BodyExt` بنویسید.
3. تست‌های کامل شبکه و WebSocket/SSE را با پورت موقت **`tokio::net::TcpListener::bind("127.0.0.1:0")`** و کاملاً امن برای اجرای موازی پیاده‌سازی کنید.
4. Repositoryها را به‌شکل تمیز با تزریق Trait (`Arc<dyn TaskRepository>`) شبیه‌سازی (Mock/Fake) و تزریق خطا کنید.
5. تست‌های یکپارچه واقعی PostgreSQL را با ایزوله‌سازی خودکار در **`#[sqlx::test]`** اجرا نمایید.

---

## ۱. قانون طلایی تست‌پذیری در Axum: تابع `build_app()`

هرگز `Router` را مستقیماً داخل `main()` نسازید. ساخت روتر را به یک تابع عمومی داخل کتابخانه (`src/app.rs` یا `src/lib.rs`) منتقل کنید که `AppState` دریافت می‌کند:

```rust
use axum::{Router, routing::get};

pub fn build_app(state: AppState) -> Router {
    Router::new()
        .route("/api/v1/tasks/{id}", get(get_task))
        .with_state(state)
    // Attach the exact same Tower middleware layers used in production!
}
```

از آنجا که `main.rs` صرفاً تنظیمات را می‌خواند، Pool را می‌سازد، `build_app(state)` را صدا می‌زند و `axum::serve` را اجرا می‌کند، تست‌های شما صددرصد مسیریابی واقعی، Extractorها، JSON، خطاهای RFC 7807 و لایه‌های Tower را پوشش می‌دهند.

---

## ۲. تست‌های درون‌حافظه‌ای و بدون پورت با `tower::ServiceExt::oneshot`

برای ۹۰ درصد تست‌های API (عملیات CRUD، خطاهای احراز هویت، اعتبارسنجی، هدرهای CORS و `X-Request-ID`) متد `tower::ServiceExt::oneshot` بی‌رقیب است:

```rust
use axum::{
    body::Body,
    http::{Method, Request, StatusCode, header},
};
use http_body_util::BodyExt; // for `.collect()`
use serde_json::{Value, json};
use tower::ServiceExt; // for `.oneshot()`

async fn read_json(body: Body) -> Value {
    let bytes = body.collect().await.expect("body collection").to_bytes();
    serde_json::from_slice(&bytes).expect("valid JSON response")
}

#[tokio::test]
async fn create_and_fetch_task_in_memory() {
    let app = build_app(AppState::in_memory_for_tests());

    // IMPORTANT: `.oneshot()` consumes the Router, so clone it for multiple requests!
    let create_req = Request::builder()
        .method(Method::POST)
        .uri("/api/v1/tasks")
        .header(header::CONTENT_TYPE, "application/json")
        .body(Body::from(json!({ "title": "Write tests" }).to_string()))
        .unwrap();

    let create_res = app.clone().oneshot(create_req).await.unwrap();
    assert_eq!(create_res.status(), StatusCode::CREATED);

    let created = read_json(create_res.into_body()).await;
    let id = created["id"].as_str().expect("id field");

    // Second request reuses the SAME underlying AppState (Arc-backed)
    let get_req = Request::builder()
        .method(Method::GET)
        .uri(format!("/api/v1/tasks/{id}"))
        .body(Body::empty())
        .unwrap();

    let get_res = app.oneshot(get_req).await.unwrap();
    assert_eq!(get_res.status(), StatusCode::OK);
    let fetched = read_json(get_res.into_body()).await;
    assert_eq!(fetched["title"], "Write tests");
}
```

### چرا `app.clone().oneshot(...)` بدون کپی داده‌ها کار می‌کند؟

ساختار `Router` درونی بر پایه `Arc` است و کلون کردن آن بسیار ارزان است؛ `AppState` نیز Repositoryها را درون `Arc` نگه می‌دارد. بنابراین `app.clone().oneshot(...)` در طول یک تست دقیقاً روی همان State مشترک اجرا می‌شود در حالی که هر `#[tokio::test]` کاملاً از تست‌های دیگر ایزوله است.

---

## ۳. تست با سوکت واقعی و پورت موقت (`127.0.0.1:0`)

هنگامی که نیاز به تست شبکه واقعی دارید، روی پورت `0` بایند کنید تا سیستم‌عامل یک پورت آزاد اختصاص دهد و تست‌های موازی هرگز با خطای `AddrInUse` مواجه نشوند. این روش برای موارد زیر ضروری است:
- تست ارتقای WebSocket (`tokio-tungstenite`)
- تست استریم واقعی SSE روی HTTP
- تست `ConnectInfo<SocketAddr>` (`app.into_make_service_with_connect_info::<SocketAddr>()`)
- تست رفتار کلاینت واقعی HTTP (`reqwest`)

```rust
use std::net::SocketAddr;
use tokio::net::TcpListener;

pub async fn spawn_test_server(app: axum::Router) -> SocketAddr {
    let listener = TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind ephemeral port");
    let addr = listener.local_addr().expect("local_addr");

    tokio::spawn(async move {
        axum::serve(
            listener,
            app.into_make_service_with_connect_info::<SocketAddr>(),
        )
        .await
        .expect("test server failed");
    });

    addr
}
```

---

## ۴. شبیه‌سازی با Trait و تست ایزوله Extractorها و Middlewareها

به‌جای وابستگی مستقیم هندلرها به `PgPool`، یک Trait مانند `Arc<dyn TaskRepository>` تزریق کنید. در تست‌ها می‌توانید هم از `InMemoryTaskRepo` (برای تست جریان‌های موفق و خطاهای دامنه) و هم از `FailingTaskRepo` (برای تزریق خطای قطعی و تایید اینکه API بدون افشای جزئیات SQL کد `503` یا `500` برمی‌گرداند) استفاده کنید.

### تست یک Extractor سفارشی به‌صورت مستقیم

```rust
#[tokio::test]
async fn admin_extractor_rejects_viewer_with_403() {
    let state = AppState::for_tests();
    let viewer_token = state.jwt.issue("user-42", Role::Viewer).unwrap();

    let app = axum::Router::new()
        .route("/admin-only", axum::routing::get(|_: AdminUser| async { "ok" }))
        .with_state(state);

    let req = Request::builder()
        .uri("/admin-only")
        .header(header::AUTHORIZATION, format!("Bearer {viewer_token}"))
        .body(Body::empty())
        .unwrap();

    let res = app.oneshot(req).await.unwrap();
    assert_eq!(res.status(), StatusCode::FORBIDDEN);
}
```

---

## ۵. تست یکپارچه واقعی PostgreSQL با `#[sqlx::test]`

پیاده‌سازی‌های In-Memory منطق تجاری و قرارداد HTTP را سریع تایید می‌کنند، اما خطاهای سینتکس SQL، نبود ایندکس یکتا، قوانین `ON DELETE CASCADE` یا قیدهای PostgreSQL را نمی‌گیرند. ماکروی **`#[sqlx::test]`** ایزوله‌سازی دیتابیس را خودکار انجام می‌دهد:

```rust
#[sqlx::test(migrations = "./migrations")]
async fn unique_email_constraint_maps_to_409_conflict(pool: sqlx::PgPool) {
    // SQLx automatically creates a fresh temporary database, runs all migrations,
    // injects the pool, and drops the database when the test passes!
    let app = build_app(AppState::from_pool(pool));

    let payload = json!({ "email": "alice@example.com", "password": "StrongPassword123!" });

    let first = app
        .clone()
        .oneshot(post_json("/api/v1/users", &payload))
        .await
        .unwrap();
    assert_eq!(first.status(), StatusCode::CREATED);

    let duplicate = app
        .oneshot(post_json("/api/v1/users", &payload))
        .await
        .unwrap();
    assert_eq!(duplicate.status(), StatusCode::CONFLICT);
}
```

### هرم تست پیشنهادی برای سرویس‌های Axum

| لایه | ابزار | سرعت | چه چیزی را اثبات می‌کند؟ |
| :--- | :--- | :--- | :--- |
| **تست واحد دامنه** | `#[test]` | میکروثانیه | قوانین اعتبارسنجی، محاسبات، تبدیل خطاها |
| **تست قرارداد HTTP** | `#[tokio::test]` + `ServiceExt::oneshot` + `InMemoryRepo` | زیر ۲ میلی‌ثانیه | مسیریابی، Extractorها، Auth/RBAC، خطاهای RFC 7807، هدرهای Middleware |
| **تست یکپارچه دیتابیس** | `#[sqlx::test]` | ۵۰ تا ۲۰۰ میلی‌ثانیه | کوئری‌های واقعی SQL، مایگریشن‌ها، تراکنش‌ها و قیدهای PostgreSQL |
| **تست شبکه و استریم E2E** | `TcpListener::bind("127.0.0.1:0")` | ۵ تا ۵۰ میلی‌ثانیه | وب‌سوکت، تحویل تکه‌تکه SSE، خاموش شدن ایمن و `ConnectInfo` |

---

## مثال اجرایی

مثال اجرایی این فصل را بررسی و اجرا کنید: [012_testing_patterns.rs](../examples/src/bin/012_testing_patterns.rs).

این مثال موارد زیر را نمایش می‌دهد:
- معماری `build_app()` با تزریق وابستگی مبتنی بر Trait (`InMemoryRepo` و `FailingRepo` برای تزریق خطا).
- تست‌های قراردادی با `tower::ServiceExt::oneshot` (بررسی کدهای 201، 200، 404، 422 و 500).
- تست واقعی روی پورت موقت `TcpListener::bind("127.0.0.1:0")`.

دستورات اجرا از داخل پوشه `096_Rust_Axum/`:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 012_testing_patterns
cmd /c cargo test --workspace
```

### لینوکس و مک (Linux / macOS)

```bash
cargo run --package axum-handbook-examples --bin 012_testing_patterns
cargo test --workspace
```

---

## اشتباهات رایج و دام‌های پرتکرار

1. **ثابت‌نویسی پورت `3000` در تست‌های یکپارچه:** دستور `cargo test` تست‌ها را موازی اجرا می‌کند و پورت ثابت باعث خطاهای تصادفی `Address already in use` می‌شود. همیشه از `oneshot` یا `127.0.0.1:0` استفاده کنید.
2. **فراموش کردن `.clone()` قبل از `.oneshot()`:** متد `oneshot` مالکیت `Router` را مصرف می‌کند. هرگاه چند درخواست در یک تست می‌فرستید، از `app.clone().oneshot(...)` استفاده کنید.
3. **فراخوانی مستقیم تابع هندلر به‌جای عبور از `Router`:** اجرای مستقیم تابع هندلر باعث دور زدن Parse مسیر، خطاهای JSON، لایه‌های Middleware و `IntoResponse` می‌شود.
4. **اشتراک‌گذاری State سراسری (`static`) بین تست‌ها:** برای هر تست یک `AppState` تازه بسازید تا تست‌ها کاملاً ایزوله و قابل اجرای موازی باشند.
5. **نادیده گرفتن تست‌های منفی و تزریق خطا:** همیشه JSON نامعتبر، نبود هدر Auth، نقش ناکافی، ID ناموجود و خطای Repository را تست کنید تا مطمئن شوید جزئیات داخلی دیتابیس به کاربر نشت نمی‌کند.

---

## تمرین‌های کوتاه

1. **ساخت کلاس کمکی `TestClient`:** یک ساختار کمکی `TestClient` دور `Router` بسازید که متدهای `.get(uri)`، `.post_json(uri, &body)` و `.with_bearer(token)` داشته باشد و `(StatusCode, HeaderMap, serde_json::Value)` برگرداند.
2. **تست تزریق خطا:** یک `FailingTaskRepo` بنویسید که همیشه `Err(RepoError::DatabaseDown)` برگرداند و تایید کنید `GET /api/v1/tasks` کد `503 Service Unavailable` با `Content-Type: application/problem+json` و بدون هیچ پیام داخلی دیتابیس برمی‌گرداند.
3. **تست رگرسیون Middleware:** با `oneshot` تست کنید که اگر کلاینت `X-Request-ID: custom-trace-123` بفرستد دقیقاً همان مقدار برگردد و اگر نفرستد یک UUID v4 معتبر تولید شود.

</div>