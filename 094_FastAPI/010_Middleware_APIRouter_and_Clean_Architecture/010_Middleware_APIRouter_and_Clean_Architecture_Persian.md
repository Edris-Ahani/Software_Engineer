<div dir="rtl">

[English](./010_Middleware_APIRouter_and_Clean_Architecture_English.md) | [فهرست سرفصل‌ها](../README_Persian.md) | [فصل قبلی: فصل ۰۰۹ - احراز هویت، مجوزدهی و امنیت](../009_Authentication_Authorization_and_Security/009_Authentication_Authorization_and_Security_Persian.md) | [فصل بعدی: فصل ۰۱۱ - WebSockets، رویدادهای SSE و استریمینگ](../011_WebSockets_SSE_and_Streaming/011_WebSockets_SSE_and_Streaming_Persian.md)

# فصل ۰۱۰: میان‌افزار (Middleware)، ماژولارسازی با `APIRouter` و معماری تمیز (Clean Architecture)

قرار دادن کل کد در یک فایل `main.py` برای نمونه‌های اولیه عالی است، اما APIهای تولیدی به‌سرعت به ده‌ها مسیر، چندین نسخه، نیازمندی‌های سراسری مشاهده‌پذیری و قواعد پیچیده کسب‌وکار رشد می‌کنند. تسلط بر **ترکیب ماژولار `APIRouter`**، **میان‌افزارهای ASGI خالص** و **معماری تمیز لایه‌بندی‌شده** تضمین می‌کند کدبیس شما تست‌پذیر، نگه‌داشت‌پذیر و رها از وابستگی شدید به فریم‌ورک یا پایگاه‌داده باقی بماند.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. برنامه‌های بزرگ FastAPI را در قالب واحدهای ماژولار `APIRouter` با پیشوند مشترک، تگ‌های OpenAPI، وابستگی‌های سطح روتر و نسخه‌بندی تمیز `/api/v1` به `/api/v2` سازمان‌دهی کنید.
2. **میان‌افزارهای ASGI خالص** (`__call__(scope, receive, send)`) با کارایی بالا بنویسید و دلیل برتری آن‌ها را بر `BaseHTTPMiddleware` (`@app.middleware("http")`) توضیح دهید.
3. شناسه‌های همبستگی درخواست (`X-Request-ID`) را بدون پاس‌دادن شیء `Request` به سرویس‌های دامنه، با `contextvars.ContextVar` در سراسر فراخوانی‌های ناهمگام منتشر کنید.
4. برنامه FastAPI را بر اساس معماری تمیز (موجودیت‌های Domain، قراردادهای `Protocol` در نقش Port، لایه Service، آداپتورهای Infrastructure و روترهای HTTP) و اصل وارونگی وابستگی (DIP) ساختاردهی کنید.
5. ترتیب اجرای میان‌افزارها (مدل پیازی LIFO) را بشناسید و وابستگی‌ها را در تست‌ها با `app.dependency_overrides` به‌سادگی جایگزین نمایید.

---

## ۱. ترکیب ماژولار `APIRouter` و نسخه‌بندی API

کلاس `APIRouter` مانند یک مینی‌برنامه FastAPI عمل می‌کند که مسیرهای هم‌بسته را کنار هم گرد می‌آورد. می‌توانید ویژگی‌های زیر را در سطح روتر تنظیم کنید:

- `prefix="/items"` — به‌صورت خودکار به ابتدای تمام مسیرهای آن روتر اضافه می‌شود.
- `tags=["Items v2"]` — مسیرها را در Swagger UI (`/docs`) و ReDoc (`/redoc`) به‌شکل منظم دسته‌بندی می‌کند.
- `dependencies=[Depends(...)]` — گاردهای مشترک (کلید API، اعتبارسنجی مستأجر، محدودیت نرخ یا هدرهای منسوخ‌سازی) را پیش از تمام مسیرهای روتر بدون تکرار پارامتر در تک‌تک توابع اجرا می‌کند.

### راهبرد نسخه‌بندی: پیشوند مسیر URL (`/api/v1` در برابر `/api/v2`)

```python
app = FastAPI(title="Catalog Service")
app.include_router(router_v1, prefix="/api/v1")
app.include_router(router_v2, prefix="/api/v2")
```

- **چه زمانی نسخه اصلی را بالا ببریم (`v1` ← `v2`)؟** تنها برای **تغییرات ناسازگار (Breaking Changes)** (حذف فیلد، تغییر نام کلید یا تغییر نوع مانند تبدیل دلار `float` به ساختار `MoneyV2` بر حسب سنت). افزودن فیلد اختیاری سازگار با گذشته است و نیازی به نسخه جدید ندارد.
- **اعلام منسوخ‌شدن نسخه قدیمی:** با یک وابستگی سطح روتر روی `v1` هدرهای استاندارد `Deprecation: true` و `Sunset: <date>` را برگردانید تا مصرف‌کنندگان فرصت مهاجرت داشته باشند.

---

## ۲. میان‌افزار ASGI خالص در برابر `BaseHTTPMiddleware`

FastAPI دکوراتور `@app.middleware("http")` را ارائه می‌دهد که بر پایه `BaseHTTPMiddleware` در Starlette است. با وجود سادگی برای نمونه‌های کوچک، **`BaseHTTPMiddleware` محدودیت‌های شناخته‌شده‌ای در محیط تولید دارد**:

| معیار | `BaseHTTPMiddleware` (`@app.middleware("http")`) | میان‌افزار ASGI خالص (`__call__(scope, receive, send)`) |
| :--- | :--- | :--- |
| استریمینگ / SSE / فایل‌های حجیم | یک Task Group و جریان حافظه داخلی ایجاد می‌کند که می‌تواند تأخیر یا اختلال در Backpressure ایجاد کند | بدون بافرینگ اضافی؛ هر قطعه `http.response.body` را مستقیم عبور می‌دهد |
| WebSockets | تنها درخواست‌های HTTP را رهگیری می‌کند | کنترل کامل بر `scope["type"]` (`http`، `websocket`، `lifespan`) |
| `ContextVar` و استثناها | به‌دلیل ایجاد Task داخلی، انتشار `ContextVar` می‌تواند رفتار غیرمنتظره داشته باشد | در دقیقاً همان Context اجرا می‌شود؛ `set()` و `reset()` کاملاً قطعی هستند |
| سربار کارایی | تخصیص حافظه محسوس در هر درخواست | کمترین سربار—هم‌تراز با میان‌افزارهای هسته Starlette (`CORSMiddleware`، `GZipMiddleware`) |

### ساختار میان‌افزار ASGI خالص

```python
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class TimingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Powered-By"] = "FastAPI-ASGI"
            await send(message)

        await self.app(scope, receive, send_wrapper)
```

### ترتیب اجرای میان‌افزارها (مدل پیازی LIFO)

فراخوانی `app.add_middleware(...)` برنامه را **از داخل به بیرون** پوشش می‌دهد؛ بنابراین **آخرین** میان‌افزاری که اضافه می‌شود در مسیر ورود **اول** و در مسیر خروج **آخر** اجرا می‌گردد:

```python
app.add_middleware(InnerMiddleware)   # Runs 2nd on request, 1st on response
app.add_middleware(OuterMiddleware)   # Runs 1st on request, 2nd on response
```

```text
Request  ──▶ OuterMiddleware ──▶ InnerMiddleware ──▶ FastAPI Route
Response ◀── OuterMiddleware ◀── InnerMiddleware ◀── FastAPI Route
```

> **نتیجه عملی مهم:** میان‌افزارهای `CORSMiddleware` و `RequestContextMiddleware` را **در انتها (بیرونی‌ترین لایه)** اضافه کنید تا حتی پاسخ‌های خطای لایه‌های داخلی (`401`، `422`، `500`) نیز هدرهای CORS و `X-Request-ID` را دریافت نمایند!

---

## ۳. معماری تمیز (Clean Architecture) و ساختار پوشه‌ها

معماری تمیز یک قانون بنیادین دارد: **جهت وابستگی‌ها همیشه به سمت داخل (منطق خالص کسب‌وکار) است**. موجودیت‌ها و سرویس‌های دامنه هرگز نباید به‌طور مستقیم `fastapi`، `starlette` یا `sqlalchemy` را ایمپورت کنند.

```text
┌──────────────────────────────────────────────────────────┐
│ Interface / HTTP Layer (FastAPI APIRouters, Pydantic DTOs)│
│  └── translates HTTP <-> Service & DomainErrors -> HTTP  │
├──────────────────────────────────────────────────────────┤
│ Infrastructure Layer (SQLAlchemy Repos, Redis, HTTP APIs) │
│  └── implements Port Protocols                           │
├──────────────────────────────────────────────────────────┤
│ Application / Service Layer (Use Cases, Orchestration)    │
│  └── depends ONLY on Domain + Repository Protocols       │
├──────────────────────────────────────────────────────────┤
│ Domain Layer (Pure Dataclasses, Invariants, Exceptions)   │
│  └── ZERO framework or database imports                  │
└──────────────────────────────────────────────────────────┘
```

### ساختار پوشه‌های پیشنهادی برای پروژه‌های تولیدی

```text
my_fastapi_service/
├── app/
│   ├── main.py                  # App factory, lifespan, middleware, router mounting
│   ├── core/
│   │   ├── config.py            # Environment settings
│   │   ├── logging.py           # Structured JSON logger reading REQUEST_ID_CTX
│   │   └── middleware.py        # Pure ASGI middlewares (RequestID, SecurityHeaders)
│   ├── domain/
│   │   └── tasks/
│   │       ├── entities.py      # Pure dataclasses / value objects
│   │       ├── exceptions.py    # Domain-specific exceptions
│   │       └── ports.py         # typing.Protocol repository interfaces
│   ├── services/
│   │   └── task_service.py      # Business rules & transaction coordination
│   ├── infrastructure/
│   │   └── db/
│   │       ├── session.py       # SQLAlchemy engine & sessionmaker
│   │       └── task_repo.py     # Concrete SQLAlchemy implementation of TaskRepository
│   └── api/
│       └── v1/
│           ├── schemas.py       # Pydantic request/response DTOs
│           ├── deps.py          # FastAPI Depends() wiring
│           └── routes_tasks.py  # Thin APIRouter handlers
└── tests/
    ├── unit/                    # Tests TaskService with fake in-memory repo (no DB!)
    └── integration/             # Tests HTTP routes via TestClient + dependency_overrides
```

---

## ۴. مثال‌های قابل اجرا

| شماره | فایل | موضوع و هدف مثال | دستور اجرا (ویندوز) |
| :--- | :--- | :--- | :--- |
| ۰۰۱ | [`001_api_routers_and_versioning.py`](./examples/001_api_routers_and_versioning.py) | ترکیب ماژولار `APIRouter` برای `/api/v1/items` (با هدرهای `Deprecation`/`Sunset`) و `/api/v2/items` همراه با تگ‌ها، پیشوندها و وابستگی‌های سطح روتر. | `cmd /c py -3.12 094_FastAPI/010_Middleware_APIRouter_and_Clean_Architecture/examples/001_api_routers_and_versioning.py` |
| ۰۰۲ | [`002_pure_asgi_middleware_and_request_id.py`](./examples/002_pure_asgi_middleware_and_request_id.py) | میان‌افزار ASGI خالص برای انتشار یا تولید `X-Request-ID` با `ContextVar` و افزودن `X-Process-Time-Ms` بدون بافرکردن پاسخ. | `cmd /c py -3.12 094_FastAPI/010_Middleware_APIRouter_and_Clean_Architecture/examples/002_pure_asgi_middleware_and_request_id.py` |
| ۰۰۳ | [`003_layered_clean_architecture_app.py`](./examples/003_layered_clean_architecture_app.py) | نمایش کامل جداسازی پنج لایه (Domain / `Protocol` / `TaskService` / `InMemoryTaskRepository` / `APIRouter`) همراه با تست ایزوله از طریق `app.dependency_overrides`. | `cmd /c py -3.12 094_FastAPI/010_Middleware_APIRouter_and_Clean_Architecture/examples/003_layered_clean_architecture_app.py` |

### خروجی مورد انتظار و محدودیت‌ها

- **خروجی مورد انتظار:** هر اسکریپت پاسخ مسیرها و هدرهای تزریق‌شده (`X-Request-ID`، `X-Process-Time-Ms`، `Deprecation`) را چاپ می‌کند، پاک‌سازی `ContextVar` و ایزوله‌بودن DI Override را بررسی کرده و با کد خروج `0` پایان می‌یابد.
- **محدودیت‌ها:** مثال ۰۰۳ برای سهولت اجرا هر پنج لایه معماری را در یک فایل آورده است؛ در پروژه‌های واقعی هر لایه را در پکیج مجزا (`domain/`، `services/`، `infrastructure/`، `api/`) قرار دهید تا ابزارهای بررسی ایمپورت بتوانند جهت وابستگی‌ها را کنترل کنند.

---

## ۵. اشتباهات رایج و تله‌ها

1. **پرتاب `HTTPException` داخل سرویس‌های دامنه:** منطق کسب‌وکار را به کدهای وضعیت HTTP گره می‌زند و استفاده مجدد از سرویس در CLI، WebSocket یا کارگر پس‌زمینه را دشوار می‌کند. استثنای معنایی دامنه (`TaskNotFoundError`) پرتاب کنید و در لایه API یا با `@app.exception_handler` آن را به پاسخ HTTP نگاشت دهید.
2. **استفاده از `BaseHTTPMiddleware` روی مسیرهای Streaming یا SSE:** می‌تواند قطعات پاسخ را ناخواسته بافر کند یا قطع اتصال کلاینت را مختل نماید. از میان‌افزار ASGI خالص استفاده کنید.
3. **فراموش کردن `ContextVar.reset(token)` داخل `finally`:** موجب نشت اطلاعات درخواست قبلی به عملیات بعدی می‌شود. همیشه `token = ctx.set(...)` را با `try ... finally: ctx.reset(token)` جفت کنید.
4. **ثبت `CORSMiddleware` پیش از میان‌افزارهای احراز هویت/خطا:** اگر میان‌افزار بیرونی‌تر پاسخ خطا برگرداند، `CORSMiddleware` داخلی هرگز اجرا نمی‌شود و مرورگر خطای واقعی را پشت خطای CORS پنهان می‌کند.
5. **پاس‌دادن `Request` یا `Session` به تمام توابع:** موجودیت‌های دامنه را خالص نگه دارید و تنها داده‌های صریح و قراردادهای Repository را به سرویس بدهید.
6. **معماری بیش‌ازحد پیچیده برای سرویس‌های بسیار کوچک:** معماری تمیز در سرویس‌هایی با قواعد کسب‌وکار جدی و چندین آداپتور ذخیره‌سازی می‌درخشد؛ برای یک میکروسرویس ۲۰ خطی پنج لایه غیرضروری نسازید.

---

## ۶. تمرین‌های عملی

1. **هندلر سراسری استثناهای دامنه:** فایل `003_layered_clean_architecture_app.py` را طوری بازآرایی کنید که بلوک‌های `try / except` داخل `create_task_endpoint` و `complete_task_endpoint` حذف شوند و به‌جای آن دو هندلر سراسری `@app.exception_handler(DuplicateTaskTitleError)` (`409`) و `@app.exception_handler(TaskNotFoundError)` (`404`) ثبت شوند.
2. **میان‌افزار ASGI محاسبه حجم پاسخ:** یک میان‌افزار ASGI خالص دوم به فایل `002_pure_asgi_middleware_and_request_id.py` بیفزایید که مجموع بایت‌های ارسال‌شده در تمامی پیام‌های `http.response.body` را بدون بافرکردن بدنه بشمارد و `(request_id, path, status_code, bytes_sent)` را در یک لیست لاگ دسترسی ثبت کند.
3. **تعویض آداپتور Repository:** کلاس دومی به نام `SQLiteTaskRepository` منطبق بر پروتکل `TaskRepository` در فایل `003_layered_clean_architecture_app.py` بنویسید، آن را به `get_task_repository` متصل کنید و اثبات نمایید که `TaskService` و `tasks_router` به **هیچ** تغییری نیاز ندارند.

---

## منابع رسمی

- [راهنمای FastAPI برای برنامه‌های بزرگ‌تر و `APIRouter`](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [راهنمای میان‌افزار ASGI خالص در Starlette](https://www.starlette.io/middleware/#pure-asgi-middleware)
- [مستندات رسمی `contextvars` در پایتون](https://docs.python.org/3/library/contextvars.html)
- [مستندات `typing.Protocol` (PEP 544)](https://peps.python.org/pep-0544/)

</div>
