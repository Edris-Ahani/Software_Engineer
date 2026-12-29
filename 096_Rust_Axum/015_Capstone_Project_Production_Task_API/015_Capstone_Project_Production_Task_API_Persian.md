<div dir="rtl">

# فصل ۰۱۵: پروژه جامع — API مدیریت تسک پروداکشن (`task-api`)

[نسخه انگلیسی](015_Capstone_Project_Production_Task_API_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۱۴](../014_Performance_Graceful_Shutdown_and_Deployment/014_Performance_Graceful_Shutdown_and_Deployment_Persian.md) · [فصل بعدی: فصل ۰۱۶](../016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_Persian.md)

این فصل شما را قدم‌به‌قدم با معماری، تصمیم‌های طراحی، مرزهای امنیتی و چرخه تست **پروژه جامع چندفایلی** موجود در [projects/001_task_api/README_Persian.md](../projects/001_task_api/README_Persian.md) آشنا می‌کند. پروژه `task-api` به‌جای یک کد تک‌فایلی آزمایشی، **تمامی مفاهیم فصل‌های ۰۰۱ تا ۰۱۴** را در یک سرویس واقعی، تست‌پذیر و ساختاریافته با **Axum 0.8** و Rust Edition 2024 یکپارچه می‌کند.

---

## اهداف یادگیری

با بررسی و گسترش پروژه `task-api` بر مهارت‌های زیر مسلط می‌شوید:

1. درک نحوه اتصال مرزهای معماری تمیز (`config`، `domain`، `error`، `auth`، `repository`، `state` و `routes`) در یک پکیج واقعی Cargo.
2. استفاده از `AppState` و `#[derive(FromRef)]` برای تزریق زیر-Stateهای تخصصی (`TokenService`، `Arc<dyn TaskRepository>` و `AppConfig`) به هندلرها و Extractorهای سفارشی.
3. ترکیب **RBAC** (`AdminUser`) با **کنترل مالکیت رکورد** (Owner یا Admin) برای جلوگیری از دسترسی غیرمجاز افقی (IDOR/BOLA).
4. ترکیب یک استک ۷ لایه‌ای Tower با `ServiceBuilder` داخل `build_app(state)` به‌صورت مشترک بین `src/main.rs` و `tests/api_integration.rs`.
5. تعویض آداپتور In-Memory با آداپتور واقعی PostgreSQL (`SQLx` یا `SeaORM`) بدون تغییر در حتی یک خط از هندلرهای HTTP.

---

## ۱. کالبدشکافی ساختار پروژه و نقشه معماری

```text
projects/001_task_api/
├── Cargo.toml
├── README.md / README_English.md / README_Persian.md
├── src/
│   ├── config.rs        # Environment-backed AppConfig with validated defaults
│   ├── domain.rs        # Role, TaskStatus, Task entity, request/response DTOs & validation
│   ├── error.rs         # Central AppError -> RFC 7807 (application/problem+json) & AppJson<T>
│   ├── auth.rs          # HMAC-SHA256 TokenService, AuthUser & AdminUser extractors
│   ├── repository.rs    # TaskRepository port trait & InMemoryTaskRepository adapter
│   ├── state.rs         # AppState deriving axum::extract::FromRef
│   ├── routes/
│   │   ├── mod.rs       # Route module aggregation
│   │   ├── health.rs    # GET /health/live & GET /health/ready
│   │   ├── auth.rs      # POST /api/v1/auth/login & GET /api/v1/auth/me
│   │   └── tasks.rs     # /api/v1/tasks CRUD, filtering, pagination & /api/v1/admin/stats
│   ├── lib.rs           # build_app(state) + 7-layer Tower ServiceBuilder middleware stack
│   └── main.rs          # JSON tracing init, TcpListener bind, axum::serve + graceful shutdown
└── tests/
    └── api_integration.rs  # End-to-end tower::ServiceExt::oneshot integration suite
```

### مسیر حرکت هر درخواست در سیستم

1. **لایه‌های Middleware ورودی (`src/lib.rs`):** هر درخواست به ترتیب از `CatchPanicLayer` -> `SetRequestIdLayer` -> `TraceLayer` -> `PropagateRequestIdLayer` -> `CorsLayer` -> `RequestBodyLimitLayer` -> `TimeoutLayer` عبور می‌کند.
2. **مسیریابی و Nesting:** پروب‌های سلامت زیر `/health` و مسیرهای نسخه‌بندی‌شده تجاری زیر `/api/v1` قرار دارند؛ مسیرهای ناموجود توسط `not_found_fallback` به‌صورت استاندارد RFC 7807 (`404`) پاسخ داده می‌شوند.
3. **استخراج و امنیت (`src/auth.rs` و `src/error.rs`):**
   - Extractor `AuthUser` توکن امضاشده HMAC-SHA256 را با `TokenService` (برگرفته از `FromRef<AppState>`) اعتبارسنجی می‌کند.
   - `AdminUser` روی `AuthUser` سوار می‌شود و کاربران عادی را با `403 Forbidden` رد می‌کند.
   - `AppJson<T>` دور `axum::Json<T>` قرار می‌گیرد تا JSON خراب یا فیلدهای ناقص به پاسخ یکپارچه `application/problem+json` تبدیل شوند.
4. **اعتبارسنجی دامنه و مالکیت (`src/domain.rs` و `src/routes/tasks.rs`):**
   - ورودی ایجاد و ویرایش تسک تمیزکاری و اعتبارسنجی می‌شود.
   - مسیرهای تک‌تسک (`GET`/`PATCH`/`DELETE /api/v1/tasks/{id}`) شرط `task.owner == user.username || user.role == Role::Admin` را بررسی می‌کنند.
5. **پورت ذخیره‌سازی (`src/repository.rs`):** تمام هندلرها فقط با `Arc<dyn TaskRepository>` کار می‌کنند.

---

## ۲. خلاصه قرارداد API

| متد | مسیر | احراز هویت | وضعیت موفق | رفتار |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | عمومی | `200 OK` | پروب Liveness (بدون I/O خارجی) |
| `GET` | `/health/ready` | عمومی | `200 OK` / `503` | پروب Readiness |
| `POST` | `/api/v1/auth/login` | عمومی | `200 OK` | بررسی اعتبار ورود و صدور توکن Bearer امضاشده |
| `GET` | `/api/v1/auth/me` | Bearer | `200 OK` | بازگرداندن نام کاربری و نقش کاربر احراز هویت‌شده |
| `GET` | `/api/v1/tasks` | Bearer | `200 OK` | لیست تسک‌های کاربر (یا همه برای ادمین) با `?status=...&page=...&limit=...` |
| `POST` | `/api/v1/tasks` | Bearer | `201 Created` | اعتبارسنجی و ایجاد تسک جدید به مالکیت کاربر |
| `GET` | `/api/v1/tasks/{id}` | Bearer | `200 OK` | دریافت تسک در صورت مالک یا ادمین بودن (در غیر این صورت `403` یا `404`) |
| `PATCH` | `/api/v1/tasks/{id}` | Bearer | `200 OK` | به‌روزرسانی جزئی عنوان، توضیحات یا وضعیت تسک |
| `DELETE` | `/api/v1/tasks/{id}` | Bearer | `204 No Content` | حذف تسک در صورت مالک یا ادمین بودن |
| `GET` | `/api/v1/admin/stats` | Admin | `200 OK` | آمار کلی تسک‌های تمام کاربران (`403` برای غیرادمین) |

حساب‌های آزمایشی پیش‌فرض (`alice`/`alice123`، `bob`/`bob123` و `admin`/`admin123`) در [projects/001_task_api/README_Persian.md](../projects/001_task_api/README_Persian.md) مستند شده‌اند.

---

## ۳. اجرا و تست پروژه جامع

مستندات کامل پروژه: [projects/001_task_api/README_Persian.md](../projects/001_task_api/README_Persian.md).

تمام دستورات را از ریشه `096_Rust_Axum/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo test --package task-api
cmd /c cargo run --package task-api
```

### لینوکس و مک (Linux / macOS)

```bash
cargo test --package task-api
cargo run --package task-api
```

### تست دستی جریان API با `curl`

پس از بالا آمدن سرور روی `http://127.0.0.1:3000`:

```bash
# 1. Health check (verify X-Request-ID header is returned)
curl -i http://127.0.0.1:3000/health/ready

# 2. Authenticate as alice
curl -s -X POST http://127.0.0.1:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}'

# 3. Create a task (substitute <ALICE_TOKEN>)
curl -s -X POST http://127.0.0.1:3000/api/v1/tasks \
  -H "Authorization: Bearer <ALICE_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Review Axum 0.8 Capstone","description":"Check middleware and RFC 7807","status":"in_progress"}'

# 4. Verify RBAC blocks alice from /api/v1/admin/stats (expect 403 problem+json)
curl -i http://127.0.0.1:3000/api/v1/admin/stats \
  -H "Authorization: Bearer <ALICE_TOKEN>"
```

---

## ۴. نقشه راه ارتقا به Production (مهاجرت به PostgreSQL)

چون `routes/tasks.rs` فقط به `Arc<dyn TaskRepository>` وابسته است، ارتقا به PostgreSQL تنها در ۴ گام بدون دست زدن به هیچ مسیر HTTP انجام می‌شود:

1. افزودن `sqlx = { version = "0.8", features = ["runtime-tokio", "tls-rustls", "postgres", "uuid", "chrono", "migrate"] }` و `argon2` به `projects/001_task_api/Cargo.toml`.
2. ایجاد `migrations/0001_init.sql` برای جداول `users` و `tasks` همراه با کلید خارجی `owner_id` و ایندکس ترکیبی `(owner_id, status, created_at DESC)`.
3. پیاده‌سازی `PostgresTaskRepository` (`impl TaskRepository for PostgresTaskRepository`) و نگاشت خطاهای `sqlx::Error` به `AppError`.
4. جایگزینی `InMemoryTaskRepository` در `src/main.rs` با `PostgresTaskRepository::new(pool)` ضمن حفظ `InMemoryTaskRepository` برای تست‌های فوق‌سریع و افزودن `#[sqlx::test]` برای تست واقعی SQL.

---

## اشتباهات رایج و دام‌های پرتکرار

1. **فراموش کردن محدودسازی `CorsLayer::allow_origin(Any)` پیش از Production:** در محیط واقعی لیست صریح دامنه‌های مجاز را از متغیر محیطی `TASK_API_ALLOWED_ORIGINS` بخوانید.
2. **باقی ماندن `TASK_API_TOKEN_SECRET` پیش‌فرض محلی:** در محیط Production، تابع `AppConfig::from_env` باید در صورت نبود یا کوتاه بودن کلید امضا (کمتر از ۳۲ بایت) بلافاصله با خطا متوقف شود (Fail Fast).
3. **اشتراک‌گذاری State تغییرپذیر بین تست‌ها:** در `tests/api_integration.rs` برای هر `#[tokio::test]` یک `AppState` تازه بسازید تا تست‌ها کاملاً قطعی و قابل اجرای موازی باشند.

---

## چالش‌های گسترش پروژه جامع

1. **جستجو و مرتب‌سازی:** مسیر `GET /api/v1/tasks` را با پارامترهای `?q=<keyword>&sort=created_asc|created_desc` گسترش دهید و تست‌های یکپارچه آن را در `tests/api_integration.rs` اضافه کنید.
2. **حذف نرم (Soft Delete) و بازیابی توسط ادمین:** فیلد `deleted_at: Option<u64>` را به `Task` اضافه کرده، `DELETE /api/v1/tasks/{id}` را به Soft Delete تبدیل کنید و مسیر `POST /api/v1/admin/tasks/{id}/restore` را با `AdminUser` پیاده‌سازی نمایید.
3. **افزودن `/metrics` و `/api-docs/openapi.json`:** شمارنده‌های متریک Prometheus و خروجی OpenAPI را به `build_app(state)` متصل کرده و هر دو را با `tower::ServiceExt::oneshot` تست کنید.

</div>