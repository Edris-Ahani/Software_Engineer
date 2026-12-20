<div dir="rtl">

# هندبوک جامع و مرحله‌به‌مرحله مهندسی FastAPI

[نسخه انگلیسی](README_English.md) · [انتخاب زبان](README.md) · [راهنمای نصب و اجرا](RUNNING_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md) · [مبحث قبلی: هندبوک جامع پایتون](../093_Python/README_Persian.md)

این هندبوک مستقل و ۱۶ فصلی شما را **از ساخت اولین Endpoint مبتنی بر ASGI تا طراحی، ایمن‌سازی، تست و استقرار سرویس‌های Production با FastAPI** به‌صورت گام‌به‌گام همراهی می‌کند. هر فصل در پوشه شماره‌گذاری‌شده مجزای خود (`001_` تا `016_`) قرار دارد و شامل مستندات کامل فارسی و انگلیسی، مثال‌های اجرایی شماره‌گذاری‌شده (`examples/001_...py`، `002_...py`، `003_...py`) و یک پروژه جامع چندفایلی با معماری تمیز در فصل ۱۵ است.

---

## پیش‌نیازها و نحوه مطالعه

- **پیش‌نیازها:** تسلط مناسب بر توابع، کلاس‌ها، Type Hintها، دکوراتورها و `async`/`await` در پایتون (به‌طور کامل در [093_Python](../093_Python/README_Persian.md) آموزش داده شده است) و آشنایی پایه با HTTP (متدها، کدهای وضعیت، هدرها و JSON).
- **وابستگی‌ها:** مثال‌های اجرایی اصلی از `fastapi`، `pydantic`، `uvicorn`، `httpx`، `sqlalchemy`، `PyJWT`، `bcrypt`، `websockets` و `pytest` استفاده می‌کنند (لیست‌شده در [requirements.txt](requirements.txt)). پکیج‌های اختیاری محیط Production (`pydantic-settings`، `python-multipart`، `email-validator`، `aiosqlite`، `asyncpg`، `redis`) به‌صورت جداگانه در [requirements-optional.txt](requirements-optional.txt) مشخص شده‌اند.
- **اجرای دوحالته مثال‌ها:** هر مثال را می‌توانید هم به‌صورت مستقیم اجرا کنید (`py -3.12 <file>`) تا مجموعه خودآزمایی `TestClient`/`httpx` آن بدون مسدود کردن ترمینال اجرا و تایید شود، و هم با Uvicorn بالا بیاورید تا مستندات تعاملی `/docs` (Swagger UI) را در مرورگر ببینید!

---

## مسیر یادگیری منظم (۱۶ فصل)

| # | فصل | مباحث کلیدی | مثال‌های اجرایی (`examples/` یا `project/`) |
| :---: | :--- | :--- | :--- |
| 001 | [مقدمه، ASGI و نصب](001_Introduction_ASGI_and_Installation/001_Introduction_ASGI_and_Installation_Persian.md) | Starlette و Pydantic v2، تفاوت WSGI و ASGI، نصب با `uv`/`pip`، Uvicorn و OpenAPI `/docs` | `001_hello_fastapi_and_openapi.py`, `002_asgi_raw_vs_fastapi.py` |
| 002 | [مسیریابی، پارامترهای Path و Query](002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_Persian.md) | ترتیب مسیرها، `Enum` در مسیر، `Path`، `Query`، `Annotated` و مدل پارامترهای Query | `001_path_params_enums_and_ordering.py`, `002_query_params_filtering_and_pagination.py`, `003_annotated_constraints_and_models.py` |
| 003 | [بدنه درخواست و Pydantic v2](003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_Persian.md) | `BaseModel`، `ConfigDict`، اعتبارسنج‌های سفارشی، `@computed_field`، آپدیت جزئی `PATCH` و Union متمایز | `001_pydantic_models_and_nested_bodies.py`, `002_custom_validators_and_computed_fields.py`, `003_partial_updates_and_discriminated_unions.py` |
| 004 | [پاسخ‌ها، کدهای وضعیت و هدرها](004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_Persian.md) | فیلتر کردن فیلدهای حساس با `response_model`، کدهای `201`/`204`، `Header`، `Cookie`، `StreamingResponse` | `001_response_models_and_status_codes.py`, `002_headers_cookies_and_custom_responses.py`, `003_streaming_and_file_responses.py` |
| 005 | [مدیریت خطا و سفارشی‌سازی اعتبارسنجی](005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_Persian.md) | `HTTPException`، خطاهای دامنه، استاندارد RFC 7807 (`application/problem+json`)، مستندسازی خطا در OpenAPI | `001_http_exceptions_and_error_contracts.py`, `002_custom_domain_exception_handlers.py`, `003_rfc7807_validation_error_override.py` |
| 006 | [تزریق وابستگی (Dependency Injection) عمیق](006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_Persian.md) | `Depends`، کلاس‌های Callable، زیروابستگی‌ها، `use_cache`، آزادسازی منابع با `yield` و `dependency_overrides` | `001_function_and_class_dependencies.py`, `002_sub_dependencies_and_caching.py`, `003_yield_dependencies_and_overrides.py` |
| 007 | [Async، وظایف پس‌زمینه و Lifespan](007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_Persian.md) | تفاوت `async def` و `def` در Threadpool، پرهیز از مسدودسازی Event Loop، `BackgroundTasks` و `lifespan` | `001_sync_vs_async_and_threadpool.py`, `002_background_tasks_audit_and_emails.py`, `003_lifespan_state_and_resource_cleanup.py` |
| 008 | [دیتابیس، SQLAlchemy 2.0 و مایگریشن‌ها](008_Databases_SQLAlchemy_2_and_Migrations/008_Databases_SQLAlchemy_2_and_Migrations_Persian.md) | SQLAlchemy 2.0 (`Mapped`)، الگوی Repository، تراکنش‌ها، جلوگیری از N+1 (`selectinload`) و Alembic | `001_sqlalchemy2_models_and_crud_api.py`, `002_repository_pattern_and_transactions.py`, `003_relationships_and_n_plus_1_prevention.py` |
| 009 | [احراز هویت، مجوزدهی و امنیت](009_Authentication_Authorization_and_Security/009_Authentication_Authorization_and_Security_Persian.md) | `bcrypt`، توکن‌های دسترسی و تازه‌سازی `PyJWT`، `HTTPBearer`، `APIKeyHeader`، OAuth2، RBAC، CORS و OWASP | `001_api_key_and_bearer_auth.py`, `002_jwt_auth_and_bcrypt_hashing.py`, `003_rbac_permissions_and_cors.py` |
| 010 | [Middleware، APIRouter و معماری تمیز](010_Middleware_APIRouter_and_Clean_Architecture/010_Middleware_APIRouter_and_Clean_Architecture_Persian.md) | نسخه‌بندی با `APIRouter`، Middleware خالص ASGI در برابر `BaseHTTPMiddleware`، `X-Request-ID` و لایه‌بندی تمیز | `001_api_routers_and_versioning.py`, `002_pure_asgi_middleware_and_request_id.py`, `003_layered_clean_architecture_app.py` |
| 011 | [WebSocket، SSE و استریمینگ](011_WebSockets_SSE_and_Streaming/011_WebSockets_SSE_and_Streaming_Persian.md) | مدیریت اتاق‌های WebSocket با `ConnectionManager`، Server-Sent Events (`text/event-stream`) و NDJSON | `001_websocket_echo_and_rooms.py`, `002_sse_server_sent_events.py`, `003_ndjson_streaming_response.py` |
| 012 | [تست‌نویسی، پیکربندی و مشاهده‌پذیری](012_Testing_Configuration_and_Observability/012_Testing_Configuration_and_Observability_Persian.md) | `TestClient`، تست ناهمگام با `httpx.AsyncClient`، تنظیمات 12-Factor، `/health/*` و Prometheus | `001_testclient_and_dependency_overrides.py`, `002_async_httpx_testing.py`, `003_settings_health_probes_and_metrics.py` |
| 013 | [فایل‌ها، آپلود، فرم‌ها و قالب‌ها](013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_Persian.md) | آپلود جریانی با محدودیت حجم و بررسی Magic Bytes، مقابله با Path Traversal، `UploadFile`/Form و CSV | `001_streaming_binary_upload_with_limits.py`, `002_safe_file_download_and_csv_export.py` |
| 014 | [کارایی، کشینگ و استقرار Production](014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_Persian.md) | `ETag`/`304`، صفحه‌بندی Cursor، Rate Limiter خالص ASGI، ورکرهای Uvicorn، Docker چندمرحله‌ای و Nginx | `001_etag_caching_and_cursor_pagination.py`, `002_in_memory_rate_limiter_middleware.py` |
| 015 | [پروژه جامع: API مدیریت تسک‌ها](015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_Persian.md) | پروژه کامل چندفایلی با معماری تمیز، SQLAlchemy 2.0، JWT، RBAC، RFC 7807 و تست‌های pytest | `project/` ([راهنما](015_Capstone_Project_Task_Management_API/project/README_Persian.md)) |
| 016 | [تمرین‌ها، پاسخ‌ها و عیب‌یابی](016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_Persian.md) | ۱۲ تمرین سطح‌بندی‌شده FastAPI، پاسخ‌های کامل و ماتریس عیب‌یابی مشکلات واقعی | `001_exercise_solutions_api.py` |

---

## دستورات سریع اجرا و اعتبارسنجی

تمام دستورات زیر را از داخل پوشه `094_FastAPI/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_ASGI_and_Installation\examples\001_hello_fastapi_and_openapi.py
cmd /c py -3.12 -m unittest discover -s tests -v
cmd /c py -3.12 -m pytest 015_Capstone_Project_Task_Management_API\project\tests -v
```

### لینوکس و مک (Linux / macOS)

```bash
python3 001_Introduction_ASGI_and_Installation/examples/001_hello_fastapi_and_openapi.py
python3 -m unittest discover -s tests -v
python3 -m pytest 015_Capstone_Project_Task_Management_API/project/tests -v
```

برای راهنمای کامل نصب (`uv`، `pip`، `fastapi[standard]`) و اجرای سرور تعاملی Swagger به [RUNNING_Persian.md](RUNNING_Persian.md) و برای گزارش دقیق اعتبارسنجی روی این سیستم به [VALIDATION_Persian.md](VALIDATION_Persian.md) مراجعه کنید.

</div>
