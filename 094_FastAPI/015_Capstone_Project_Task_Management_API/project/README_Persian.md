<div dir="rtl">

# API مدیریت وظایف (Task Management API) — پروژه جامع

[English](./README_English.md) | [راهنمای فصل ۰۱۵](../015_Capstone_Project_Task_Management_API_Persian.md)

یک بک‌اند FastAPI با ساختار پروداکشن و معماری تمیز (Clean Architecture) که احراز هویت JWT، هش رمز عبور با `bcrypt`، لایه داده SQLAlchemy 2.0، ایزوله‌سازی مالکیت کاربران، مدیریت خطای استاندارد RFC 7807، میان‌افزار خالص ASGI برای `X-Request-ID` و مجموعه تست کامل `pytest` را یکجا پیاده‌سازی می‌کند.

## ساختار پروژه

```text
project/
├── app/
│   ├── __init__.py
│   ├── config.py          # Typed 12-Factor environment settings
│   ├── database.py        # SQLAlchemy 2.0 engine, Base, session dependency, DB probe
│   ├── models.py          # User, Project, Task ORM models & indexes
│   ├── schemas.py         # Pydantic v2 strict input/output DTOs
│   ├── security.py        # bcrypt hashing, PyJWT tokens, get_current_user
│   ├── exceptions.py      # DomainError hierarchy + RFC 7807 handlers
│   ├── middleware.py      # Pure ASGI X-Request-ID & X-Process-Time-Ms middleware
│   ├── repositories.py    # UserRepository, ProjectRepository, TaskRepository
│   ├── services.py        # AuthService, ProjectService, TaskService
│   ├── routers/
│   │   ├── auth.py        # /api/v1/auth/*
│   │   ├── projects.py    # /api/v1/projects/*
│   │   ├── tasks.py       # /api/v1/projects/{project_id}/tasks/*
│   │   └── health.py      # /health/live, /health/ready
│   └── main.py            # create_app() factory + module-level app
└── tests/
    └── test_capstone_api.py
```

## اجرای سریع (ویندوز / پاورشل)

اجرای مجموعه تست یکپارچه‌سازی `pytest`:

```powershell
cmd /c py -3.12 -m pytest 094_FastAPI\015_Capstone_Project_Task_Management_API\project\tests\test_capstone_api.py -v
```

اجرای محلی سرور API (از داخل پوشه `project/`):

```powershell
cmd /c "cd /d c:\Users\Edris\MyProjects\Software_Engineer\094_FastAPI\015_Capstone_Project_Task_Management_API\project && py -3.12 -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
```

مستندات تعاملی Swagger UI در آدرس `http://127.0.0.1:8000/docs` در دسترس خواهد بود.

## متغیرهای محیطی

| متغیر | مقدار پیش‌فرض | کاربرد |
| :--- | :--- | :--- |
| `TASK_API_NAME` | `Task Management API` | نام سرویس |
| `TASK_API_ENV` | `development` | یکی از `development`، `staging`، `production` یا `test` |
| `TASK_API_DATABASE_URL` | `sqlite:///./capstone_tasks.db` | رشته اتصال پایگاه داده SQLAlchemy |
| `TASK_API_JWT_SECRET_KEY` | کلید نمونه توسعه (+۳۲ کاراکتر) | کلید امضای JWT (در پروداکشن باید تغییر کند) |
| `TASK_API_TOKEN_EXPIRE_MINUTES` | `60` | مدت اعتبار توکن دسترسی به دقیقه |

</div>
