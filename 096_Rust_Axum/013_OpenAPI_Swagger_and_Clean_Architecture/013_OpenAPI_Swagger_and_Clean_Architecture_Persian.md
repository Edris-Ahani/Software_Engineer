<div dir="rtl">

# فصل ۰۱۳: OpenAPI، Swagger UI و معماری تمیز (Clean Architecture)

[نسخه انگلیسی](013_OpenAPI_Swagger_and_Clean_Architecture_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۱۲](../012_Testing_Axum_Applications/012_Testing_Axum_Applications_Persian.md) · [فصل بعدی: فصل ۰۱۴](../014_Performance_Graceful_Shutdown_and_Deployment/014_Performance_Graceful_Shutdown_and_Deployment_Persian.md)

نمونه‌های کوچک به‌راحتی داخل یک فایل `main.rs` جا می‌شوند؛ اما سیستم‌های واقعی Production با ده‌ها Endpoint، چندین مهندس، کلاینت‌های وب و موبایل و اسکیمای دیتابیس در حال تکامل بدون دو ستون اصلی به‌سرعت دچار آشفتگی می‌شوند: **قراردادهای ماشینی API (OpenAPI 3.1 / Swagger UI)** که مستقیم از تایپ‌های Rust تولید می‌شوند، و **معماری تمیز / شش‌ضلعی (Clean / Hexagonal Architecture)** که توسط ماژول‌ها و Cargo Workspace در زمان کامپایل تضمین می‌شود.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. مستندات دقیق و همیشه همگام **OpenAPI 3.1** و رابط تعاملی **Swagger UI** را مستقیماً از هندلرهای Axum 0.8 با **`utoipa`** و **`utoipa-swagger-ui`** تولید کنید.
2. بک‌اند Axum را با **معماری تمیز / شش‌ضلعی (Ports & Adapters)** در چهار لایه `domain`، `application`، `infrastructure` و `presentation` (`http`) سازماندهی کنید.
3. اصل **وارونگی وابستگی (Dependency Inversion)** را در سطح کامپایلر با تفکیک Cargo Workspace (`crates/domain`، `crates/application`، `crates/infrastructure`، `crates/api`) اعمال کرده و سرعت کامپایل مجدد را افزایش دهید.
4. DTOهای HTTP (`CreateOrderRequest`، `OrderResponse`) را از موجودیت‌های دامنه و مدل‌های دیتابیس کاملاً جدا نگه دارید.

---

## ۱. تولید کد-محور OpenAPI 3.1 و Swagger UI با `utoipa`

فایل‌های `openapi.yaml` دست‌نویس ظرف چند هفته از کد واقعی عقب می‌افتند. با **`utoipa`**، استراکت‌های DTO و هندلرهای Axum 0.8 **تنها منبع حقیقت (Single Source of Truth)** هستند؛ بنابراین هر تغییری در نام فیلد یا کد وضعیت بلافاصله در `/api-docs/openapi.json`، Swagger UI و SDKهای تولیدشده برای TypeScript/Dart/Swift منعکس می‌شود.

### وابستگی‌های معمول

```toml
utoipa = { version = "5", features = ["axum_extras", "uuid", "chrono"] }
utoipa-swagger-ui = { version = "9", features = ["axum"] }
```

### مستندسازی اسکیماها، هندلرها و احراز هویت Bearer

```rust
use axum::{Json, Router, extract::Path, http::StatusCode, routing::get};
use serde::{Deserialize, Serialize};
use utoipa::{
    Modify, OpenApi, ToSchema,
    openapi::security::{HttpAuthScheme, HttpBuilder, SecurityScheme},
};
use utoipa_swagger_ui::SwaggerUi;

#[derive(Debug, Serialize, Deserialize, ToSchema)]
pub struct TaskResponse {
    /// Unique task identifier
    #[schema(example = "550e8400-e29b-41d4-a716-446655440000")]
    pub id: String,
    #[schema(example = "Ship Axum 0.8 API")]
    pub title: String,
    pub completed: bool,
}

#[derive(Debug, Serialize, ToSchema)]
pub struct ProblemDetails {
    pub r#type: String,
    pub title: String,
    pub status: u16,
    pub detail: String,
}

#[utoipa::path(
    get,
    path = "/api/v1/tasks/{id}",
    tag = "Tasks",
    params(
        ("id" = String, Path, description = "Task UUID")
    ),
    responses(
        (status = 200, description = "Task found", body = TaskResponse),
        (status = 401, description = "Unauthorized", body = ProblemDetails),
        (status = 404, description = "Task not found", body = ProblemDetails)
    ),
    security(
        ("bearer_auth" = [])
    )
)]
pub async fn get_task_doc(Path(id): Path<String>) -> (StatusCode, Json<TaskResponse>) {
    (
        StatusCode::OK,
        Json(TaskResponse {
            id,
            title: "Ship Axum 0.8 API".to_owned(),
            completed: false,
        }),
    )
}

struct BearerAuthAddon;

impl Modify for BearerAuthAddon {
    fn modify(&self, openapi: &mut utoipa::openapi::OpenApi) {
        if let Some(components) = openapi.components.as_mut() {
            components.add_security_scheme(
                "bearer_auth",
                SecurityScheme::Http(
                    HttpBuilder::new()
                        .scheme(HttpAuthScheme::Bearer)
                        .bearer_format("JWT")
                        .build(),
                ),
            );
        }
    }
}

#[derive(OpenApi)]
#[openapi(
    paths(get_task_doc),
    components(schemas(TaskResponse, ProblemDetails)),
    modifiers(&BearerAuthAddon),
    tags((name = "Tasks", description = "Task management endpoints")),
    info(title = "Task Management API", version = "1.0.0")
)]
pub struct ApiDoc;

pub fn router_with_docs() -> Router {
    Router::new()
        .route("/api/v1/tasks/{id}", get(get_task_doc))
        // Mount interactive Swagger UI at /docs and raw JSON at /api-docs/openapi.json
        .merge(SwaggerUi::new("/docs").url("/api-docs/openapi.json", ApiDoc::openapi()))
}
```

> **نکته Production:** در سرورهای عمومی Production، مسیر `/docs` را با متغیر محیطی (`ENABLE_SWAGGER_UI=false`) یا پشت VPN/Basic Auth محدود کنید و در پایپ‌لاین CI خروجی `ApiDoc::openapi().to_pretty_json()` را بررسی کنید تا تغییرات ناسازگار (Breaking Changes) به‌صورت تصادفی وارد نشوند.

---

## ۲. معماری تمیز / شش‌ضلعی (Ports & Adapters) در Rust

در معماری تمیز جهت تمام وابستگی‌ها **به‌سمت داخل (هسته دامنه)** است. لایه دامنه هرگز نمی‌داند درخواست از طریق Axum HTTP آمده، gRPC (`tonic`) بوده یا یک CLI Worker، و هرگز نمی‌داند داده‌ها در PostgreSQL ذخیره می‌شوند یا SQLite یا `HashMap`.

```text
                +-----------------------------------------------+
                |    Presentation / Delivery (Axum 0.8 HTTP)    |
                |  Routes, Handlers, Extractors, HTTP DTOs,     |
                |  RFC 7807 AppError -> IntoResponse, OpenAPI   |
                +-----------------------+-----------------------+
                                        | calls
                                        v
                +-----------------------------------------------+
                |       Application Layer (Use Cases)           |
                |  TaskService, AuthService, DTO validation,    |
                |  Transaction orchestration, Authorization     |
                +-----------------------+-----------------------+
                                        | depends on traits (Ports)
                                        v
                +-----------------------------------------------+
                |         Domain Layer (Pure Rust Core)         |
                |  Entities (Task), Value Objects (TaskTitle),  |
                |  DomainError, Repository Port Traits          |
                |  (ZERO axum, ZERO sqlx, ZERO serde_json!)     |
                +-----------------------^-----------------------+
                                        | implements Ports
                +-----------------------+-----------------------+
                |      Infrastructure Layer (Adapters)          |
                |  PgTaskRepository (SQLx), InMemoryTaskRepo,   |
                |  JwtTokenProvider, Argon2Hasher, S3Storage    |
                +-----------------------------------------------+
```

### تشریح چهار لایه

1. **`domain/` (قوانین خالص تجاری):**
   - شامل موجودیت‌ها (`Task`)، اشیای ارزشی اعتبارسنجی‌شده (`Email`، `TaskTitle`)، خطاهای دامنه (`DomainError::EmptyTitle`، `DomainError::NotFound`) و **Traitهای Port** (`TaskRepository`).
   - **هیچ وابستگی به فریمورک ندارد**؛ در چند میلی‌ثانیه کامپایل می‌شود و با `#[test]` ساده تست می‌گردد.
2. **`application/` (موارد کاربرد / Use Cases):**
   - جریان‌های کاری (مانند `TaskService::create_task` و `complete_task`) را با تکیه بر `Arc<dyn TaskRepository>` و تایپ‌های دامنه هماهنگ می‌کند.
   - قواعد دسترسی تجاری را اعمال می‌کند (مثلاً فقط مالک یا Admin اجازه بایگانی تسک را دارد).
3. **`infrastructure/` (آداپتورها):**
   - پیاده‌سازی واقعی Traitهای دامنه: `PostgresTaskRepository` (`sqlx::PgPool`)، `InMemoryTaskRepository` (برای تست‌های سریع)، `Argon2PasswordHasher` و `JwtService`.
4. **`presentation/` یا `http/` (لایه تحویل Axum):**
   - درخواست HTTP (`Path`، `Query`، `Json`، `AuthUser`) را به ورودی سرویس تبدیل کرده، سرویس را صدا می‌زند و `DomainError` را از طریق `IntoResponse` به پاسخ RFC 7807 نگاشت می‌کند.

### چرا DTOها باید از موجودیت دامنه جدا باشند؟

در پروژه‌های بزرگ هرگز `sqlx::FromRow`، `serde::Deserialize` و `utoipa::ToSchema` را روی یک Struct واحد قرار ندهید:
- تغییر نام یک ستون دیتابیس نباید قرارداد عمومی JSON API را بشکند.
- ورودی JSON کلاینت نباید بتواند به‌صورت تصادفی ستون‌های حساس مثل `role` یا `is_admin` را بازنویسی کند (آسیب‌پذیری Mass Assignment).

---

## ۳. مقیاس‌دهی به Cargo Workspace چندکریتی

در یک تک‌کریت، ممکن است یک فایل در `src/domain/task.rs` به‌اشتباه `use sqlx::PgPool` بنویسد. تقسیم پروژه به **Cargo Workspace** قوانین معماری را **توسط کامپایلر اجباری** می‌کند و زمان کامپایل مجدد را به‌شدت کاهش می‌دهد (تغییر یک هندلر Axum فقط کریت `api` را دوباره کامپایل می‌کند نه `domain` و `infrastructure` را):

```text
my-service/
├── Cargo.toml                 # [workspace] members = ["crates/*"]
└── crates/
    ├── domain/                # Pure Rust: uuid, thiserror (NO axum, NO sqlx)
    ├── application/           # Depends ONLY on `domain`
    ├── infrastructure/        # Depends on `domain`, `sqlx`, `redis`, `argon2`
    └── api/                   # Composition root: depends on `application`, `infrastructure`, `axum`, `tower-http`, `utoipa`
```

### چه زمانی ماژول تک‌کریتی و چه زمانی Workspace چندکریتی؟

- **سرویس‌های کوچک تا متوسط (۱ تا ۳ توسعه‌دهنده، کمتر از ۲۵ مسیر):** یک تک‌کریت با پوشه‌بندی دقیق (`src/domain/`، `src/application/`، `src/infrastructure/`، `src/http/`) — دقیقاً مشابه پروژه جامع فصل ۰۱۵ — تعادل عالی میان سادگی و معماری تمیز ایجاد می‌کند.
- **سرویس‌های بزرگ یا Monorepo (۴+ توسعه‌دهنده یا چند باینری مانند `api` + `worker` + `cli`):** تفکیک به کریت‌های مجزا در Workspace بهترین انتخاب است.

---

## مثال اجرایی

مثال اجرایی این فصل را بررسی و اجرا کنید: [013_clean_architecture_api.rs](../examples/src/bin/013_clean_architecture_api.rs).

این مثال موارد زیر را نشان می‌دهد:
- جداسازی دقیق چهار لایه (`domain`، `application`، `infrastructure`، `presentation`) داخل یک باینری قابل اجرا.
- اعتبارسنجی شیء ارزشی (`OrderTitle`)، Trait پورت (`OrderRepository`) و سرویس کاربرد (`OrderService`).
- ارائه مستندات OpenAPI 3.1 JSON روی `/api-docs/openapi.json` در کنار مسیرهای REST.

دستورات اجرا از داخل پوشه `096_Rust_Axum/`:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 013_clean_architecture_api
cmd /c cargo run --package axum-handbook-examples --bin 013_clean_architecture_api -- --serve
```

### لینوکس و مک (Linux / macOS)

```bash
cargo run --package axum-handbook-examples --bin 013_clean_architecture_api
cargo run --package axum-handbook-examples --bin 013_clean_architecture_api -- --serve
```

---

## اشتباهات رایج و دام‌های پرتکرار

1. **وارد کردن `axum::http::StatusCode` یا `sqlx::Error` داخل `domain/`:** این کار نگرانی‌های HTTP و SQL را به هسته تجاری نشت می‌دهد. خطاهای معنایی (`NotFound`، `ValidationFailed`، `Conflict`) را در دامنه تعریف کنید و فقط در لایه `http` به کد وضعیت HTTP نگاشت نمایید.
2. **انتزاع‌گرایی افراطی (Over-Engineering):** الگوی Ports & Adapters را در مرزهای واقعی (دیتابیس، سرویس‌های خارجی، ساعت سیستم، درگاه پرداخت) به‌کار ببرید نه برای توابع کمکی خالص.
3. **فراموش کردن ثبت هندلر یا اسکیمای جدید در `#[derive(OpenApi)]`:** ثبت نشدن مسیر یا اسکیما در `utoipa` باعث لینک `$ref` شکسته در Swagger UI می‌شود. یک تست خودکار برای تایید خروجی `ApiDoc::openapi().to_json()` اضافه کنید یا از `OpenApiRouter` در `utoipa-axum` بهره ببرید.
4. **افشای فیلدهای داخلی مثل `password_hash` در پاسخ API:** همیشه موجودیت‌های دامنه را به DTOهای خروجی صریح (`*Response`) تبدیل کنید.

---

## تمرین‌های کوتاه

1. **شیء ارزشی `PositiveAmount`:** یک Value Object به نام `PositiveAmount(u64)` با سازنده `try_new(cents: u64)` بسازید که مقدار `0` را با `DomainError::InvalidAmount` رد کند تا مبالغ نامعتبر اصلاً در لایه Application قابل ساخت نباشند.
2. **تست CI برای OpenAPI:** یک `#[tokio::test]` بنویسید که با `oneshot` مسیر `GET /api-docs/openapi.json` را بخواند و تایید کند نسخه `"openapi"` با `"3."` شروع می‌شود و همه مسیرهای مستندشده با `"/api/v1/"` آغاز می‌گردند.
3. **تعویض آداپتور بدون تغییر هندلرها:** یک Decorator به نام `LoggingTaskRepo<R>` بنویسید که دور هر `TaskRepository` قرار گرفته و زمان اجرای هر متد را با `tracing::info!` لاگ کند، سپس بدون تغییر یک خط در هندلرهای Axum آن را به `build_app()` متصل کنید.

</div>