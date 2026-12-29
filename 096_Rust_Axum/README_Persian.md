<div dir="rtl">

# هندبوک جامع و مرحله‌به‌مرحله مهندسی بک‌اند با Rust Axum 0.8

[نسخه انگلیسی](README_English.md) · [انتخاب زبان](README.md) · [راهنمای نصب و اجرا](RUNNING_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md) · [پیش‌نیاز: هندبوک جامع Rust](../090_Rust/README_Persian.md)

این هندبوک مستقل و ۱۶ فصلی، **مهندسی بک‌اند مدرن با فریمورک Axum 0.8 در Rust** را از مبانی پایه تا سطح معماری و استقرار Production به ترتیب اولویت یادگیری آموزش می‌دهد. هر فصل در پوشه شماره‌گذاری‌شده مجزای خود (`001_` تا `016_`) به دو زبان کامل فارسی و انگلیسی قرار دارد و همراه با **۱۴ مثال اجرایی Cargo** (`examples/src/bin/001_*.rs` تا `014_*.rs`) و یک **پروژه جامع چندفایلی با معماری تمیز** (`projects/001_task_api/`) ارائه شده است.

---

## پیش‌نیازها و نحوه مطالعه

- **پیش‌نیازها:** آشنایی پایه با مالکیت (Ownership)، قرض‌گیری (Borrowing)، Traitها، `Result`/`Option` و `async`/`await` در Rust (به‌طور کامل در [090_Rust](../090_Rust/README_Persian.md) پوشش داده شده است) و مفاهیم پایه HTTP.
- **نسخه Axum:** تمام درس‌ها و کدهای کامپایل‌شده بر اساس **Axum 0.8** (از جمله سینتکس مسیر `matchit 0.8` با `/{id}` و `/{*wildcard}`، قید `Sync`، `OptionalFromRequestParts` و `axum::serve`) و **Rust Edition 2024** (`rustc 1.85+`) نوشته شده‌اند.
- **مثال‌های دوحالته:** هر باینری داخل `examples/src/bin/` به‌صورت پیش‌فرض تست‌های HTTP درون‌پروسه‌ای را با `tower::ServiceExt::oneshot` اجرا و تایید می‌کند تا سریع و بدون اشغال پورت نتیجه را ببینید — و با افزودن فلگ `--serve` به‌عنوان سرور زنده روی `http://127.0.0.1:3000` بالا می‌آید!

---

## مسیر یادگیری اولویت‌بندی‌شده (۱۶ فصل — از مقدماتی تا Production)

| # | فصل | مباحث کلیدی | کد اجرایی |
| :---: | :--- | :--- | :--- |
| 001 | [مقدمه، معماری و راه‌اندازی](001_Introduction_Architecture_and_Setup/001_Introduction_Architecture_and_Setup_Persian.md) | استک Tokio + Hyper + Tower، مقایسه با Actix/Rocket/Loco، تغییرات Axum 0.8، نصب `rustup`/Cargo | `examples/src/bin/001_hello_axum.rs` |
| 002 | [مسیریابی، متدها و Nesting](002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_Persian.md) | `Router`، سینتکس `/{id}` و `/{*rest}`، `nest`، `merge`، `fallback`، نسخه‌بندی `/api/v1` | `examples/src/bin/002_routing_and_nesting.rs` |
| 003 | [Extractorها: Path، Query، Header و JSON](003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_Persian.md) | قانون ترتیب `FromRequestParts` در برابر `FromRequest`، `Path`، `Query`، `HeaderMap`، `Json`، Extractor سفارشی | `examples/src/bin/003_extractors_and_custom.rs` |
| 004 | [پاسخ‌ها، کدهای وضعیت و IntoResponse](004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_Persian.md) | `IntoResponse`، تاپل پاسخ، هدرها، `Html`، `Redirect`، پاسخ سفارشی و ماکروی `#[debug_handler]` | `examples/src/bin/004_responses_and_into_response.rs` |
| 005 | [مدیریت State و تزریق وابستگی (DI)](005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_Persian.md) | مقایسه `State<S>` با `Extension<T>`، `Arc`، `FromRef`، `tokio::sync::RwLock` و DI با Trait | `examples/src/bin/005_state_and_from_ref.rs` |
| 006 | [مدیریت خطا و اعتبارسنجی](006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_Persian.md) | `AppError` مرکزی با `thiserror`، RFC 7807 (`application/problem+json`)، `AppJson<T>` و اعتبارسنجی دامنه | `examples/src/bin/006_error_handling_and_validation.rs` |
| 007 | [Middleware و Layerهای Tower](007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_Persian.md) | ترتیب اجرای لایه‌های Tower، `from_fn`، `from_fn_with_state`، `ServiceBuilder` و `tower-http` | `examples/src/bin/007_tower_middleware_and_layers.rs` |
| 008 | [دیتابیس: PostgreSQL، SQLx و SeaORM](008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_Persian.md) | کوئری‌های تایپ‌سیف `SQLx` و `PgPool`، ORM کامل `SeaORM` و جلوگیری از N+1، `Diesel`، الگوی Repository | `examples/src/bin/008_repository_pattern_and_transactions.rs` |
| 009 | [احراز هویت، JWT، RBAC و امنیت](009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_Persian.md) | هش رمز Argon2id، توکن‌های JWT/HMAC، Extractor سفارشی `AuthUser`، کنترل نقش RBAC، CORS و OWASP | `examples/src/bin/009_auth_extractor_jwt_and_rbac.rs` |
| 010 | [استریمینگ، SSE، WebSocket و آپلود فایل](010_Streaming_SSE_WebSockets_and_Uploads/010_Streaming_SSE_WebSockets_and_Uploads_Persian.md) | `Body::from_stream`، Server-Sent Events (`Sse`)، وب‌سوکت در Axum 0.8 (`Utf8Bytes`/`Bytes`)، آپلود `Multipart` | `examples/src/bin/010_sse_and_streaming.rs` |
| 011 | [مشاهده‌پذیری: Tracing، لاگینگ و متریک](011_Observability_Tracing_Logging_and_Metrics/011_Observability_Tracing_Logging_and_Metrics_Persian.md) | `tracing` و لاگ JSON، `#[instrument]`، `X-Request-ID`، پروب `/health/live` و `/health/ready`، Prometheus | `examples/src/bin/011_tracing_health_and_metrics.rs` |
| 012 | [تست‌نویسی اپلیکیشن‌های Axum](012_Testing_Axum_Applications/012_Testing_Axum_Applications_Persian.md) | تست بدون پورت با `tower::ServiceExt::oneshot`، تست سوکت `127.0.0.1:0`، Mock با Trait، `#[sqlx::test]` | `examples/src/bin/012_testing_patterns.rs` |
| 013 | [OpenAPI، Swagger و معماری تمیز](013_OpenAPI_Swagger_and_Clean_Architecture/013_OpenAPI_Swagger_and_Clean_Architecture_Persian.md) | مستندسازی با `utoipa` و Swagger UI، لایه‌بندی Clean/Hexagonal در Rust و تفکیک Cargo Workspace | `examples/src/bin/013_clean_architecture_api.rs` |
| 014 | [کارایی، Graceful Shutdown و استقرار](014_Performance_Graceful_Shutdown_and_Deployment/014_Performance_Graceful_Shutdown_and_Deployment_Persian.md) | `with_graceful_shutdown`، `spawn_blocking`، پرهیز از Deadlock، بهینه‌سازی Release LTO، Docker با `cargo-chef` و Coolify | `examples/src/bin/014_graceful_shutdown_and_concurrency.rs` |
| 015 | [پروژه جامع: API مدیریت تسک پروداکشن](015_Capstone_Project_Production_Task_API/015_Capstone_Project_Production_Task_API_Persian.md) | پروژه کامل چندفایلی Axum 0.8 با معماری تمیز، احراز هویت، RFC 7807، لایه‌های Tower و تست یکپارچه | `projects/001_task_api/` ([راهنما](projects/001_task_api/README_Persian.md)) |
| 016 | [تمرین‌ها، پاسخ‌ها و راهنمای عیب‌یابی](016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_Persian.md) | ۱۲ تمرین سطح‌بندی‌شده Axum 0.8، پاسخ‌های کامل و ماتریس عیب‌یابی خطاهای کامپایلر و اجرا | فصل‌های `001` تا `015` + پروژه جامع |

---

## دستورات سریع اجرا و اعتبارسنجی

تمام دستورات زیر را از داخل پوشه `096_Rust_Axum/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo test --workspace
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum
cmd /c cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
cmd /c cargo test --package task-api
```

### لینوکس و مک (Linux / macOS)

```bash
cargo test --workspace
cargo run --package axum-handbook-examples --bin 001_hello_axum
cargo run --package axum-handbook-examples --bin 007_tower_middleware_and_layers
cargo test --package task-api
```

برای راهنمای نصب Rust در سیستم‌عامل‌ها، اجرای مثال‌ها در حالت سرور زنده (`--serve`) و راهنمای PostgreSQL/SQLx/SeaORM به [RUNNING_Persian.md](RUNNING_Persian.md) و برای نتایج دقیق کامپایل و تست روی این دستگاه به [VALIDATION_Persian.md](VALIDATION_Persian.md) مراجعه کنید.

</div>
