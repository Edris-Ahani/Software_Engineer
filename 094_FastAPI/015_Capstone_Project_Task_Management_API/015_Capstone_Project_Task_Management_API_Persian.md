<div dir="rtl">

# فصل ۰۱۵: پروژه جامع — API مدیریت وظایف در سطح پروداکشن

[English](./015_Capstone_Project_Task_Management_API_English.md) | [صفحه اصلی دوره](../README_Persian.md) | [فصل قبلی: ۰۱۴ - کارایی، کشینگ و استقرار در پروداکشن](../014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_Persian.md) | [فصل بعدی: ۰۱۶ - تمرین‌ها، پاسخ‌های تشریحی و عیب‌یابی](../016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_Persian.md)

---

## اهداف یادگیری

در این فصل جامع، تمام مفاهیم معماری فصل‌های ۰۰۱ تا ۰۱۴ را در قالب یک **API مدیریت وظایف چندفایلی (Task Management API)** درون پوشه [`project/`](./project/README_Persian.md) ترکیب می‌کنیم:

1. جداسازی کامل بر اساس معماری تمیز (Clean Architecture): **Routers -> Services -> Repositories -> SQLAlchemy 2.0 Models**.
2. احراز هویت امن با هش رمز عبور `bcrypt` و توکن‌های Bearer مبتنی بر `PyJWT`.
3. کنترل دسترسی سخت‌گیرانه بین کاربران برای جلوگیری از نشت داده (`403 Forbidden` در برابر `404 Not Found`).
4. مدیریت خطای یکپارچه مطابق استاندارد **RFC 7807 Problem Details** (`application/problem+json`) برای خطاهای دامنه، HTTP و اعتبارسنجی Pydantic.
5. میان‌افزار خالص ASGI برای شناسه همبستگی درخواست (`X-Request-ID`) و زمان پردازش (`X-Process-Time-Ms`).
6. الگوی کارخانه اپلیکیشن (`create_app(database_url=...)`) برای اجرای تست‌های یکپارچه‌سازی کاملاً ایزوله با `pytest`.

---

## ۱. نمای کلی معماری لایه‌بندی‌شده

```mermaid
flowchart TD
    Client["HTTP Client / Swagger UI"] --> Middleware["Pure ASGI RequestContextMiddleware (X-Request-ID, Timing)"]
    Middleware --> Routers["Routers (auth, projects, tasks, health) + Pydantic v2 Schemas"]
    Routers --> Security["Security Dependency (Bearer JWT -> get_current_user)"]
    Routers --> Services["Services (AuthService, ProjectService, TaskService)"]
    Services --> Exceptions["DomainError -> RFC 7807 Problem Details Handler"]
    Services --> Repositories["Repositories (UserRepo, ProjectRepo, TaskRepo)"]
    Repositories --> ORM["SQLAlchemy 2.0 ORM Models (User, Project, Task)"]
    ORM --> DB[("SQLite / PostgreSQL Database")]
```

### مسئولیت یکتای هر لایه (اصل SRP)

| ماژول | لایه | مسئولیت اصلی | کاری که هرگز انجام نمی‌دهد |
| :--- | :--- | :--- | :--- |
| `app/routers/*.py` | انتقال / HTTP | دریافت پارامترها، تزریق `Depends` و نگاشت کد وضعیت | کوئری مستقیم SQL یا منطق مجوزدهی کسب‌وکار |
| `app/schemas.py` | قراردادها (DTO) | اعتبارسنجی سخت‌گیرانه Pydantic v2، نرمال‌سازی و خروجی ایمن | دسترسی به پایگاه داده |
| `app/services.py` | دامنه / Use Cases | بررسی مالکیت (`project.owner_id == actor.id`)، بررسی تکراری نبودن ایمیل | ساخت پاسخ HTTP یا خواندن هدرها |
| `app/repositories.py` | ماندگاری داده | اجرای `select()`، `func.count()`، `commit()` و `refresh()` در SQLAlchemy 2.0 | پرتاب خطاهای HTTP |
| `app/models.py` | اسکیما و مدل ORM | تعریف جدول‌ها، کلید خارجی (`ON DELETE CASCADE`) و ایندکس‌های ترکیبی | سریال‌سازی HTTP |
| `app/exceptions.py` | ترجمه خطا | تبدیل `DomainError`، `RequestValidationError` و `HTTPException` به JSON استاندارد RFC 7807 | قوانین کسب‌وکار |
| `app/middleware.py` | دغدغه‌های متقاطع ASGI | افزودن `X-Request-ID` و `X-Process-Time-Ms` بدون بافر کردن بدنه | تجزیه JSON |

---

## ۲. ساختار پایگاه داده و روابط

مدل رابطه‌ای از سه جدول با حذف آبشاری (`PRAGMA foreign_keys=ON` به‌صورت خودکار روی اتصالات SQLite در `app/database.py`) تشکیل شده است:

- **`users`**: `id`، ایمیل یکتا و ایندکس‌شده (`email`)، `full_name`، `password_hash` (هرگز در هیچ اسکیمای خروجی برگردانده نمی‌شود) و `created_at`.
- **`projects`**: `id`، `owner_id -> users.id` (ایندکس‌شده)، `name`، `description`، `created_at` و `updated_at`.
- **`tasks`**: `id`، `project_id -> projects.id` (ایندکس‌شده)، `title`، `description`، `status` (`todo` | `in_progress` | `done`)، `priority` (`low` | `medium` | `high`)، `created_at`، `updated_at` و یک ایندکس ترکیبی `ix_tasks_project_status(project_id, status)` برای فیلتر سریع.

---

## ۳. قرارداد کامل API

### پروب‌های سلامت (Health Probes)

| متد | مسیر | احراز هویت | وضعیت موفق | کاربرد |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | عمومی | `200 OK` | بررسی زنده بودن پردازش (بدون وابستگی به DB) |
| `GET` | `/health/ready` | عمومی | `200 OK` / `503` | بررسی اتصال پایگاه داده (`SELECT 1`) |

### احراز هویت (`/api/v1/auth`)

| متد | مسیر | احراز هویت | وضعیت‌های پاسخ | کاربرد |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | عمومی | `201 Created`، `409 Conflict`، `422` | ثبت حساب جدید با ایمیل نرمال‌شده و هش `bcrypt` |
| `POST` | `/api/v1/auth/login` | عمومی | `200 OK`، `401 Unauthorized` | اعتبارسنجی رمز و صدور توکن JWT Bearer |
| `GET` | `/api/v1/auth/me` | Bearer JWT | `200 OK`، `401 Unauthorized` | دریافت پروفایل کاربر احراز هویت‌شده |

### پروژه‌ها (`/api/v1/projects`)

| متد | مسیر | احراز هویت | وضعیت‌های پاسخ | کاربرد |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/projects?limit=20&offset=0` | Bearer JWT | `200 OK` | لیست صفحه‌بندی‌شده پروژه‌های کاربر جاری |
| `POST` | `/api/v1/projects` | Bearer JWT | `201 Created`، `422` | ایجاد پروژه جدید به نام کاربر جاری |
| `GET` | `/api/v1/projects/{project_id}` | Bearer JWT | `200 OK`، `403`، `404` | مشاهده جزئیات یک پروژه متعلق به کاربر |
| `PATCH` | `/api/v1/projects/{project_id}` | Bearer JWT | `200 OK`، `403`، `404` | ویرایش جزئی نام یا توضیحات پروژه |
| `DELETE` | `/api/v1/projects/{project_id}` | Bearer JWT | `204 No Content`، `403`، `404` | حذف پروژه و حذف آبشاری وظایف آن |

### وظایف (`/api/v1/projects/{project_id}/tasks`)

| متد | مسیر | احراز هویت | وضعیت‌های پاسخ | کاربرد |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/projects/{project_id}/tasks?status=todo&limit=20&offset=0` | Bearer JWT | `200 OK`، `403`، `404` | فیلتر وضعیت و صفحه‌بندی وظایف یک پروژه |
| `POST` | `/api/v1/projects/{project_id}/tasks` | Bearer JWT | `201 Created`، `403`، `404`، `422` | افزودن وظیفه جدید در پروژه |
| `GET` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Bearer JWT | `200 OK`، `403`، `404` | دریافت جزئیات یک وظیفه |
| `PATCH` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Bearer JWT | `200 OK`، `403`، `404` | ویرایش فیلدها یا وضعیت وظیفه |
| `DELETE` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Bearer JWT | `204 No Content`، `403`، `404` | حذف وظیفه |

---

## ۴. اجرا و راستی‌آزمایی پروژه جامع

### ۴.۱ اجرای مجموعه کامل تست‌های یکپارچه‌سازی `pytest`

از ریشه مخزن (`c:\Users\Edris\MyProjects\Software_Engineer`) دستور زیر را اجرا کنید:

```powershell
cmd /c py -3.12 -m pytest 094_FastAPI\015_Capstone_Project_Task_Management_API\project\tests\test_capstone_api.py -v
```

**خروجی مورد انتظار:** هر ۵ تست جامع با موفقیت پاس می‌شوند (`5 passed`) و موارد زیر را تأیید می‌کنند:
- پروب‌های سلامت (`/health/live`، `/health/ready`) و هدرهای `X-Request-ID` و `X-Process-Time-Ms`
- ثبت‌نام کاربر، ایمیل تکراری (`409`)، ورود نامعتبر (`401`)، ورود موفق و `/auth/me`
- چرخه کامل CRUD پروژه و وظیفه، فیلتر `status` و صفحه‌بندی `limit`/`offset`
- ایزوله‌سازی کامل بین کاربران (`403 Forbidden` هنگام تلاش Bob برای دسترسی یا تغییر پروژه/وظایف Alice، و `404` برای شناسه‌های ناموجود)
- قالب استاندارد RFC 7807 (`application/problem+json`) برای خطاهای اعتبارسنجی `422`

### ۴.۲ اجرای سرور محلی توسعه

```powershell
cmd /c "cd /d c:\Users\Edris\MyProjects\Software_Engineer\094_FastAPI\015_Capstone_Project_Task_Management_API\project && py -3.12 -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
```

سپس آدرس `http://127.0.0.1:8000/docs` را در مرورگر باز کنید تا تمام مسیرها را به‌صورت تعاملی آزمایش نمایید.

---

## ۵. نقشه راه ارتقا به پروداکشن واقعی

برای انتقال این پروژه جامع به یک کلاستر چندنمونه‌ای پروداکشن:

1. **جایگزینی SQLite با PostgreSQL و Alembic:** مقدار `TASK_API_DATABASE_URL=postgresql+psycopg://...` را تنظیم کنید و تغییرات اسکیما را به‌جای `Base.metadata.create_all()` با `alembic revision --autogenerate` مدیریت نمایید.
2. **افزودن چرخش Refresh Token و ابطال خروج:** هش توکن‌های بازآوری را در جدول `refresh_tokens` همراه با ستون `revoked_at` ذخیره کنید.
3. **افزودن Rate Limiter مبتنی بر Redis و متریک‌ها:** میان‌افزار محدودسازی نرخ (فصل ۰۱۴) متصل به Redis و خروجی `/metrics` پرومتئوس (فصل ۰۱۲) را اضافه نمایید.
4. **مدیریت امن اسرار:** متغیر `TASK_API_JWT_SECRET_KEY` را از Secrets Manager تزریق کنید و اگر در محیط `production` مقدار پیش‌فرض تشخیص داده شد، اجرای برنامه را متوقف سازید.

---

## ۶. اشتباهات رایجی که در این معماری پیشگیری شده‌اند

1. **بازگرداندن مدل ORM همراه با `password_hash`:** با تعریف صریح `response_model=UserResponse` روی تمام مسیرهای احراز هویت مسدود شده است.
2. **آسیب‌پذیری BOLA / IDOR (دسترسی غیرمجاز به آبجکت دیگران):** تمام متدهای `ProjectService` و `TaskService` پیش از خواندن یا تغییر داده، شرط `project.owner_id == actor.id` را بررسی می‌کنند.
3. **آلودگی تست‌ها به‌خاطر موتور پایگاه داده سراسری:** الگوی `create_app(database_url=...)` به هر تابع تست `pytest` یک فایل SQLite موقت و ایزوله در `tmp_path` می‌دهد.
4. **غیرفعال بودن پیش‌فرض Foreign Key در SQLite:** با شنونده رویداد `connect` در SQLAlchemy دستور `PRAGMA foreign_keys=ON` خودکار اجرا می‌شود.

---

## ۷. تمرین‌های توسعه پروژه جامع

1. **فیلتر اولویت و جستجو در وظایف:** پارامترهای `priority: TaskPriority | None = None` و `q: str | None = None` (جستجوی غیرحساس به حروف در `title`) را به مسیر لیست وظایف اضافه کرده و تست‌های آن را در `test_capstone_api.py` بنویسید.
2. **ارتقا به صفحه‌بندی کرسری:** مسیر `GET /api/v1/projects/{project_id}/tasks` را از `offset` به صفحه‌بندی Keyset Cursor (`after_id`) تبدیل کنید.
3. **اندپوینت آمار خلاصه پروژه:** مسیر `GET /api/v1/projects/{project_id}/summary` را اضافه کنید که تعداد وظایف هر `status` را با یک کوئری واحد `GROUP BY` در SQL برگرداند.
4. **نگهبان کلید JWT در پروداکشن:** یک `@model_validator(mode="after")` به `AppSettings` در `app/config.py` اضافه کنید تا اگر `environment == "production"` بود و کلید با `"dev-only-"` شروع می‌شد، `ValueError` پرتاب کند.

---

[فصل بعدی: ۰۱۶ - تمرین‌ها، پاسخ‌های تشریحی و عیب‌یابی <-](../016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_Persian.md)

</div>
