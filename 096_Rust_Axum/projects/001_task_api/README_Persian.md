<div dir="rtl">

# پروژه جامع: سرویس مدیریت وظایف با Axum 0.8 (`task-api`)

> **زبان دیگر:** [English](README_English.md)

این پروژه یک REST API با ساختار پروداکشن و مبتنی بر **Axum 0.8** است که جداسازی لایه‌ها در معماری تمیز (Clean Architecture)، احراز هویت با توکن امضاشده HMAC-SHA256، کنترل دسترسی مبتنی بر نقش (RBAC) و مالکیت داده، خطاهای استاندارد RFC 7807 (`application/problem+json`)، پشته میدل‌ویرهای Tower، لاگینگ ساخت‌یافته JSON و خاموشی ایمن (Graceful Shutdown) را پیاده‌سازی می‌کند.

## نمای کلی معماری

```text
projects/001_task_api/
├── Cargo.toml
├── src/
│   ├── config.rs        # AppConfig loaded from environment variables with safe defaults
│   ├── domain.rs        # Role, TaskStatus, Task entity, DTOs, and validation rules
│   ├── error.rs         # Central AppError (RFC 7807) and AppJson<T> extractor
│   ├── auth.rs          # HMAC-SHA256 TokenService, AuthUser, and AdminUser extractors
│   ├── repository.rs    # TaskRepository trait port and InMemoryTaskRepository adapter
│   ├── state.rs         # AppState deriving FromRef for decoupled sub-state extraction
│   ├── routes/
│   │   ├── mod.rs
│   │   ├── health.rs    # /health/live and /health/ready probes
│   │   ├── auth.rs      # /api/v1/auth/login and /api/v1/auth/me endpoints
│   │   └── tasks.rs     # Task CRUD, filtering, pagination, and /api/v1/admin/stats
│   ├── lib.rs           # build_app(state) and Tower ServiceBuilder middleware stack
│   └── main.rs          # JSON tracing init, TcpListener bind, and graceful shutdown
└── tests/
    └── api_integration.rs
```

### ترتیب لایه‌های میدل‌ویر (`src/lib.rs`)

درخواست‌ها به ترتیب از بالا به پایین از `tower::ServiceBuilder` عبور می‌کنند:

1. `CatchPanicLayer` — پنیک‌های غیرمنتظره در هندلرها را به پاسخ امن `500` تبدیل می‌کند.
2. `SetRequestIdLayer` — در نبود هدر `x-request-id` یک UUID جدید تولید می‌کند.
3. `TraceLayer` — اسپن‌های ساخت‌یافته برای ردیابی درخواست و پاسخ ثبت می‌کند.
4. `PropagateRequestIdLayer` — مقدار `x-request-id` را در پاسخ HTTP بازمی‌گرداند.
5. `RequestBodyLimitLayer` — حداکثر حجم بدنه درخواست را محدود می‌کند (پیش‌فرض `64 KiB`).
6. `TimeoutLayer` — سقف زمان اجرای هر درخواست را اعمال می‌کند (`408 Request Timeout`).
7. `CorsLayer` — سیاست‌های CORS (مبدا، متدها و هدرهای مجاز) را اعمال می‌کند.

## حساب‌های کاربری آزمایشی (Demo)

این حساب‌ها صرفاً برای آزمایش محلی و تست‌های یکپارچه‌سازی تعریف شده‌اند (در محیط پروداکشن باید هش رمزعبور با الگوریتم Argon2id در پایگاه‌داده بررسی شود):

| نام کاربری | رمز عبور | نقش | سطح دسترسی |
| :--- | :--- | :--- | :--- |
| `alice` | `alice123` | `user` | فقط وظایف متعلق به خود |
| `bob` | `bob123` | `user` | فقط وظایف متعلق به خود |
| `admin` | `admin123` | `admin` | همه وظایف + `/api/v1/admin/stats` |

## فهرست Endpointها

| متد | مسیر | احراز هویت | توضیح |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | عمومی | بررسی زنده بودن سرویس (`200 OK`) |
| `GET` | `/health/ready` | عمومی | بررسی آمادگی سرویس برای پذیرش ترافیک (`200 OK` یا `503`) |
| `POST` | `/api/v1/auth/login` | عمومی | دریافت توکن امضاشده Bearer در ازای نام کاربری و رمز عبور |
| `GET` | `/api/v1/auth/me` | Bearer | بازگرداندن هویت و نقش کاربر احراز هویت‌شده |
| `GET` | `/api/v1/tasks` | Bearer | لیست وظایف با فیلتر و صفحه‌بندی (`?status=todo\|in_progress\|done&page=1&limit=20`) |
| `POST` | `/api/v1/tasks` | Bearer | ایجاد وظیفه جدید پس از اعتبارسنجی (`201 Created`) |
| `GET` | `/api/v1/tasks/{id}` | Bearer | دریافت یک وظیفه (فقط مالک یا ادمین؛ در غیر این صورت `403`) |
| `PATCH` | `/api/v1/tasks/{id}` | Bearer | ویرایش جزئی وظیفه (فقط مالک یا ادمین) |
| `DELETE` | `/api/v1/tasks/{id}` | Bearer | حذف وظیفه (`204 No Content`؛ فقط مالک یا ادمین) |
| `GET` | `/api/v1/admin/stats` | Admin | آمار تجمیعی وظایف کل سیستم (`403` برای کاربران عادی) |

## متغیرهای محیطی پیکربندی

| متغیر | مقدار پیش‌فرض | توضیح |
| :--- | :--- | :--- |
| `TASK_API_BIND_ADDR` | `127.0.0.1:3000` | آدرس و پورت گوش‌دادن سرور |
| `TASK_API_TOKEN_SECRET` | کلید پیش‌فرض توسعه | کلید امضای HMAC-SHA256 (در پروداکشن حتماً جایگزین شود) |
| `TASK_API_TOKEN_TTL_SECS` | `3600` | مدت اعتبار توکن بر حسب ثانیه |
| `TASK_API_REQUEST_TIMEOUT_SECS` | `15` | حداکثر زمان پاسخ‌گویی هر درخواست بر حسب ثانیه |
| `TASK_API_MAX_BODY_BYTES` | `65536` | حداکثر اندازه بدنه درخواست بر حسب بایت |
| `RUST_LOG` | `task_api=info,tower_http=info` | فیلتر سطح لاگ برای `tracing-subscriber` |

## نحوه اجرا و تست

همه دستورات زیر را از ریشه workspace موضوع (`096_Rust_Axum/`) اجرا کنید:

```bash
# Run integration tests for task-api
cargo test --package task-api

# Start the HTTP server on http://127.0.0.1:3000
cargo run --package task-api
```

### نمونه درخواست با `curl`

```bash
# 1. Login and capture Bearer token
curl -s -X POST http://127.0.0.1:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"alice123"}'

# 2. Create a task (replace <TOKEN>)
curl -s -X POST http://127.0.0.1:3000/api/v1/tasks \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Finish Axum handbook","description":"Verify tests","status":"in_progress"}'

# 3. List tasks filtered by status
curl -s "http://127.0.0.1:3000/api/v1/tasks?status=in_progress&page=1&limit=10" \
  -H "Authorization: Bearer <TOKEN>"
```

## محدودیت‌ها و نکات آماده‌سازی برای پروداکشن

- **ذخیره‌سازی درون‌حافظه‌ای:** `InMemoryTaskRepository` با راه‌اندازی مجدد پروسه پاک می‌شود. از آنجا که هندلرها فقط به پورت `Arc<dyn TaskRepository>` وابسته‌اند، می‌توان یک آداپتور PostgreSQL (با `sqlx` یا `sea-orm`) را بدون تغییر در مسیرها یا منطق دامنه جایگزین کرد.
- **حساب‌های آزمایشی:** کاربران پیش‌فرض صرفاً برای اجرای آفلاین و تست‌های خودکار هستند؛ در محیط واقعی باید هش رمزها با Argon2id ذخیره شده و کلید امضا از سرویس مدیریت کلید (Secret Manager) خوانده شود.

</div>
