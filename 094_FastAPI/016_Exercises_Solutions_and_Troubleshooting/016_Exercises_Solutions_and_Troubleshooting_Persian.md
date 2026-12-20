<div dir="rtl">

# فصل ۰۱۶: تمرین‌ها، پاسخ‌های تشریحی و مرجع جامع عیب‌یابی

[English](./016_Exercises_Solutions_and_Troubleshooting_English.md) | [صفحه اصلی دوره](../README_Persian.md) | [فصل قبلی: ۰۱۵ - پروژه جامع: API مدیریت وظایف](../015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_Persian.md)

---

## نمای کلی

این فصل پایانی تمام آموخته‌های دوره FastAPI را در چهار بخش عملی جمع‌بندی می‌کند:

1. **۱۲ تمرین مرحله‌بندی‌شده** در سه سطح مقدماتی (۱ تا ۴)، میانی (۵ تا ۸) و ارشد / پروداکشن (۹ تا ۱۲).
2. **پاسخ‌های کامل و استاندارد** برای تک‌تک تمرین‌ها مطابق Clean Architecture، Pydantic v2 و SQLAlchemy 2.0.
3. **اپلیکیشن قابل اجرا و تأییدشده** (`examples/001_exercise_solutions_api.py`) شامل پیاده‌سازی الگوهای کلیدی پروداکشن.
4. **ماتریس جامع عیب‌یابی FastAPI** برای تشخیص و حل ۱۵ خطای پرتکرار در توسعه و محیط تولید.

---

## بخش ۱: ۱۲ تمرین مرحله‌بندی‌شده

### سطح ۱ — مقدماتی (مبانی، اعتبارسنجی و تزریق وابستگی)

1. **فیلتر کوئری تایپ‌شده و محدودیت مسیر:** مسیرهای `GET /api/v1/products/{sku}` و `GET /api/v1/products` را با اعتبارسنجی الگوی `sku` (`^[A-Z]{3}-\d{4}$`)، `min_price`، `max_price` و `category` بسازید و در صورت `min_price > max_price` کد `422` برگردانید.
2. **اعتبارسنجی بین‌فیلدی در Pydantic v2:** اسکیمای `BookingRequest` را با `check_in: date`، `check_out: date` و `guests: int` طراحی کنید که `check_out > check_in`، حداکثر مدت اقامت ۳۰ شب و `1 <= guests <= 10` را تضمین کند.
3. **وابستگی صفحه‌بندی قابل استفاده مجدد:** کلاس وابستگی `PaginationParams` (`limit` و `offset`) را بنویسید تا از طریق `Depends()` در چند اندپوینت لیست بدون تکرار کد تزریق شود.
4. **جداسازی اسکیماهای Create / Update / Public (جلوگیری از Mass Assignment):** اسکیماهای `UserCreate`، `UserUpdate` و `UserPublic` را طوری تعریف کنید که کاربر نتواند `is_admin=True` تزریق کند و `password_hash` هرگز در خروجی نشت نیابد.

### سطح ۲ — میانی (خطاها، پایگاه داده، احراز هویت و ناهم‌زمانی)

5. **مدیریت خطای سفارشی RFC 7807:** کلاس `ProblemError` و هندلرهای FastAPI را طوری پیاده‌سازی کنید که هم خطاهای دامنه و هم `RequestValidationError` با قالب `application/problem+json` برگردانده شوند.
6. **حذف کوئری‌های N+1 در SQLAlchemy 2.0:** برای رابطه یک‌به‌چند `Project` -> `Task` کوئری‌ای بنویسید که تمام پروژه‌ها و وظایف آن‌ها را دقیقاً در ۲ کوئری (و نه `N + 1`) واکشی کند.
7. **وابستگی کلید API مقاوم در برابر Timing Attack:** وابستگی `verify_api_key` را بنویسید که هدر `X-API-Key` را با `hmac.compare_digest` مقایسه کرده و در صورت نامعتبر بودن `401 Unauthorized` برگرداند.
8. **فراخوانی هم‌زمان Async با محدودیت هم‌روندی:** یک تابع `async def` بنویسید که از ۵ سرویس بالادستی به‌صورت هم‌زمان با `asyncio.gather` داده بگیرد ولی هم‌روندی را با `asyncio.Semaphore(3)` محدود کرده و برای هر درخواست تایم‌اوت اعمال کند.

### سطح ۳ — ارشد و معماری پروداکشن

9. **API یادداشت‌ها با صفحه‌بندی کرسری (Cursor Pagination):** مسیرهای `POST /api/v1/notes` و `GET /api/v1/notes?limit=&cursor=` را با کرسر غیرشفاف base64url و ترفند `limit + 1` (بدون `COUNT(*)`) پیاده‌سازی کنید.
10. **اندپوینت پرداخت با `Idempotency-Key`:** مسیر `POST /api/v1/payments` را با هدر اجباری `Idempotency-Key` ایمن کنید:
    - فراخوانی اول اجرا و نتیجه ذخیره می‌شود (`X-Idempotent-Replay: false`).
    - تکرار با همان کلید و بدنه یکسان، رسید قبلی را بازپخش می‌کند (`X-Idempotent-Replay: true`).
    - تکرار با همان کلید و بدنه *متفاوت* با خطای `409 Conflict` رد می‌شود.
11. **گیرنده Webhook با کلید مخفی و Rate Limit:** احراز هویت زمان‌ثابت `X-Webhook-Secret` را با محدودساز پنجره لغزان ترکیب کنید تا در حالت عادی `202 Accepted` و هنگام عبور از سقف `429 Too Many Requests` به همراه `Retry-After` برگرداند.
12. **مجموعه تست قطعی با `TestClient` و `dependency_overrides`:** یک فیکسچر `pytest` تمیز بنویسید که وابستگی خارجی را جایگزین کرده و پاک‌سازی تضمینی در پایان تست انجام دهد.

---

## بخش ۲: پاسخ‌های تشریحی کامل

### پاسخ ۱ — فیلتر کوئری تایپ‌شده و محدودیت مسیر

```python
from decimal import Decimal
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query

app = FastAPI()


@app.get("/api/v1/products/{sku}")
def get_product(
    sku: Annotated[str, Path(pattern=r"^[A-Z]{3}-\d{4}$")],
) -> dict[str, str]:
    return {"sku": sku}


@app.get("/api/v1/products")
def search_products(
    min_price: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
    max_price: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
    category: Annotated[str | None, Query(min_length=2, max_length=40)] = None,
) -> dict[str, str | None]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=422,
            detail="min_price cannot be greater than max_price.",
        )
    return {
        "min_price": str(min_price) if min_price is not None else None,
        "max_price": str(max_price) if max_price is not None else None,
        "category": category,
    }
```

### پاسخ ۲ — اعتبارسنجی بین‌فیلدی در Pydantic v2

```python
from datetime import date
from pydantic import BaseModel, Field, model_validator


class BookingRequest(BaseModel):
    check_in: date
    check_out: date
    guests: int = Field(ge=1, le=10)

    @model_validator(mode="after")
    def validate_date_range(self) -> "BookingRequest":
        nights = (self.check_out - self.check_in).days
        if nights <= 0:
            raise ValueError("check_out must be strictly after check_in.")
        if nights > 30:
            raise ValueError("Bookings cannot exceed 30 nights.")
        return self
```

### پاسخ ۳ — وابستگی صفحه‌بندی قابل استفاده مجدد

```python
from typing import Annotated
from fastapi import Depends, FastAPI, Query

app = FastAPI()


class PaginationParams:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


@app.get("/api/v1/items")
def list_items(page: Annotated[PaginationParams, Depends()]) -> dict[str, int]:
    return {"limit": page.limit, "offset": page.offset}
```

### پاسخ ۴ — جداسازی اسکیماهای Create / Update / Public

```python
from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(pattern=r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
    full_name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=72)


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=100)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
```

> تنظیم `extra="forbid"` باعث می‌شود فیلدهای غیرمجاز مانند `"is_admin": true` بلافاصله با کد `422` رد شوند.

### پاسخ ۵ — مدیریت خطای RFC 7807 Problem Details

پیاده‌سازی کامل در [`examples/001_exercise_solutions_api.py`](./examples/001_exercise_solutions_api.py) قرار دارد:

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ProblemError(Exception):
    def __init__(self, status_code: int, title: str, detail: str, error_type: str) -> None:
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.error_type = error_type


def register_problem_handler(app: FastAPI) -> None:
    @app.exception_handler(ProblemError)
    async def handle_problem(request: Request, exc: ProblemError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            media_type="application/problem+json",
            content={
                "type": exc.error_type,
                "title": exc.title,
                "status": exc.status_code,
                "detail": exc.detail,
                "instance": str(request.url.path),
            },
        )
```

### پاسخ ۶ — حذف کوئری‌های N+1 در SQLAlchemy 2.0

```python
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload


def list_projects_with_tasks(db: Session, owner_id: int) -> list:
    stmt = (
        select(Project)
        .where(Project.owner_id == owner_id)
        .options(selectinload(Project.tasks))
        .order_by(Project.id.asc())
    )
    return list(db.scalars(stmt).all())
```

> گزینه `selectinload(Project.tasks)` دقیقاً ۱ کوئری برای پروژه‌ها و ۱ کوئری `WHERE project_id IN (...)` برای تمام وظایف اجرا می‌کند؛ چه کاربر ۵ پروژه داشته باشد و چه ۵۰۰ پروژه.

### پاسخ ۷ — وابستگی کلید API با مقایسه زمان‌ثابت

```python
import hmac
from fastapi import Header, HTTPException, status

EXPECTED_API_KEY = "sk_live_replace_with_env_secret"


def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if x_api_key is None or not hmac.compare_digest(x_api_key, EXPECTED_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )
    return x_api_key
```

### پاسخ ۸ — فراخوانی هم‌زمان Async با سمافور و تایم‌اوت

```python
import asyncio
from typing import Any


async def fetch_with_guard(
    sem: asyncio.Semaphore,
    service_name: str,
    timeout_seconds: float = 2.0,
) -> dict[str, Any]:
    async with sem:
        try:
            async with asyncio.timeout(timeout_seconds):
                await asyncio.sleep(0.05)  # Replace with httpx.AsyncClient call
                return {"service": service_name, "ok": True}
        except TimeoutError:
            return {"service": service_name, "ok": False, "error": "timeout"}


async def aggregate_services(services: list[str]) -> list[dict[str, Any]]:
    sem = asyncio.Semaphore(3)
    return await asyncio.gather(*(fetch_with_guard(sem, name) for name in services))
```

### پاسخ‌های ۹، ۱۰ و ۱۱ — یادداشت‌های کرسری، پرداخت Idempotent و گیرنده Webhook

هر سه پاسخ سطح ارشد به‌صورت کامل در [`examples/001_exercise_solutions_api.py`](./examples/001_exercise_solutions_api.py) پیاده‌سازی و با assert تأیید شده‌اند:

- **پاسخ ۹ (API یادداشت کرسری):** مقدار `{"last_id": N}` را با `base64.urlsafe_b64encode` کدگذاری می‌کند، `limit + 1` ردیف می‌خواند تا `has_more` مشخص شود و برای کرسر دستکاری‌شده خطای RFC 7807 با کد `400` می‌دهد.
- **پاسخ ۱۰ (`Idempotency-Key`):** بدنه JSON نرمال‌شده را با `sha256` هش می‌کند، جفت `(fingerprint, response_dict)` را به ازای هر `Idempotency-Key` نگه می‌دارد، درخواست تکراری یکسان را با `X-Idempotent-Replay: true` بازپخش می‌کند و در صورت تغییر بدنه خطای `409 Conflict` برمی‌گرداند. (در محیط چندکارگری پروداکشن این جدول را با قید `UNIQUE(idempotency_key)` در PostgreSQL یا Redis نگهداری کنید.)
- **پاسخ ۱۱ (گیرنده Webhook):** هدر `X-Webhook-Secret` را با `hmac.compare_digest` بررسی کرده و با `SlidingWindowLimiter` در حالت مجاز `202 Accepted` و هنگام عبور از سقف `429 Too Many Requests` + `Retry-After` برمی‌گرداند.

### پاسخ ۱۲ — مجموعه تست قطعی با `TestClient` و `dependency_overrides`

```python
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def isolated_client():
    fake_service = FakeExternalService()
    app.dependency_overrides[get_external_service] = lambda: fake_service
    try:
        with TestClient(app) as client:
            yield client, fake_service
    finally:
        app.dependency_overrides.clear()
```

---

## بخش ۳: اجرای فایل جامع پاسخ تمرین‌ها

اسکریپت مرجع را از ریشه مخزن (`c:\Users\Edris\MyProjects\Software_Engineer`) اجرا کنید:

- **فایل:** [`examples/001_exercise_solutions_api.py`](./examples/001_exercise_solutions_api.py)
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\016_Exercises_Solutions_and_Troubleshooting\examples\001_exercise_solutions_api.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 001_exercise_solutions_api verified notes cursor, idempotency, webhooks, and RFC 7807.
  ```
- **محدودیت‌ها:** برای اجرای مستقل بدون سرویس خارجی از دیکشنری و لیست درون‌حافظه‌ای استفاده شده است؛ در استقرار کلاستری آن را با PostgreSQL و Redis جایگزین کنید.

---

## بخش ۴: ماتریس جامع عیب‌یابی (Troubleshooting) در FastAPI

| شماره | نشانه یا خطا | علت ریشه‌ای | راه‌حل قطعی |
| :--- | :--- | :--- | :--- |
| ۱ | خطای `422 Unprocessable Entity` روی JSON ظاهراً سالم | عدم تطابق نوع داده، نبود هدر یا کوئری اجباری، یا وجود فیلد اضافه هنگام فعال بودن `extra="forbid"` | فیلدهای `loc` و `type` را در پاسخ `422` بخوانید و از ارسال هدر `Content-Type: application/json` مطمئن شوید |
| ۲ | `fastapi.exceptions.ResponseValidationError` (`500`) | خروجی دیکشنری یا مدل ORM با `response_model` همخوان نیست یا `ConfigDict(from_attributes=True)` فراموش شده | `model_config = ConfigDict(from_attributes=True)` را به اسکیمای خروجی Pydantic v2 اضافه کرده و فیلدهای اجباری را بررسی کنید |
| ۳ | `RuntimeError: Form data requires "python-multipart"...` | استفاده از `Form`، `File`، `UploadFile` یا `OAuth2PasswordRequestForm` بدون نصب `python-multipart` | پکیج `python-multipart` را نصب کنید یا از JSON / استریم خام `request.stream()` بهره ببرید |
| ۴ | `AttributeError: 'State' object has no attribute '...'` در تست | ساخت `TestClient(app)` بدون `with` باعث عدم اجرای `lifespan` شده است | همیشه از `with TestClient(app) as client:` (یا `async with lifespan(app):` برای `ASGITransport`) استفاده کنید |
| ۵ | تست‌ها به‌تنهایی پاس می‌شوند اما با هم خطا می‌دهند | نشت `app.dependency_overrides` یا پایگاه داده مشترک میان تست‌ها | در بلوک `finally` دستور `app.dependency_overrides.clear()` را اجرا کرده و با `create_app(database_url=...)` و `tmp_path` ایزوله کنید |
| ۶ | هنگ یا تایم‌اوت API زیر بار متوسط | اجرای کد هم‌زمان مسدودکننده (`requests.get`، `time.sleep`، DB هم‌زمان) داخل روت `async def` | به کتابخانه async (`httpx.AsyncClient`) مهاجرت کنید یا روت را به `def` معمولی تغییر دهید تا در Threadpool اجرا شود |
| ۷ | `sqlite3.ProgrammingError: SQLite objects created in a thread...` | اشتراک‌گذاری اتصال SQLite بین نخ‌های کارگر AnyIO | گزینه `connect_args={"check_same_thread": False}` (و `poolclass=StaticPool` برای `:memory:`) را به `create_engine` بدهید |
| ۸ | `sqlalchemy.orm.exc.DetachedInstanceError` | دسترسی به رابطه Lazy-loaded پس از بسته شدن `Session` (مثلاً در `BackgroundTasks`) | از `selectinload()` و `expire_on_commit=False` استفاده کرده و فقط شناسه (ID) را به `BackgroundTasks` پاس دهید |
| ۹ | `sqlalchemy.exc.MissingGreenlet` | تحریک بارگذاری تنبل (Lazy Load) روی مدل ORM در SQLAlchemy ناهم‌زمان | همیشه روابط را با `selectinload()` یا `joinedload()` در همان کوئری async بارگذاری کنید |
| ۱۰ | خطای CORS در مرورگر با وجود `CORSMiddleware` | ترکیب غیرمجاز `allow_credentials=True` با `allow_origins=["*"]` یا خطای `500` پیش از میان‌افزار | دامنه‌های مجاز را صریح تعریف کنید (`["https://app.example.com"]`) و `CORSMiddleware` را بیرونی‌ترین میان‌افزار قرار دهید |
| ۱۱ | خطای `401 Unauthorized` روی JWT معتبر در پروداکشن | هر کارگر کلید تصادفی جداگانه ساخته یا الگوریتم اشتباه / اختلاف ساعت وجود دارد | یک کلید مشترک از متغیر محیطی به همه کارگرها تزریق کرده و `algorithms=["HS256"]` را صریح بفرستید |
| ۱۲ | ریدایرکت `307` باعث حذف هدر `Authorization` می‌شود | عدم تطابق اسلش انتهایی (`/api/v1/projects/` در برابر `/api/v1/projects`) | قرارداد مسیرها را یکدست نگه دارید (بدون اسلش انتهایی) و کلاینت URL دقیق را صدا بزند |
| ۱۳ | فریز شدن SSE یا استریم پشت Nginx | بافرینگ پیش‌فرض Nginx تکه‌های کوچک را تا پر شدن ۴ تا ۸ کیلوبایت نگه می‌دارد | در Nginx گزینه `proxy_buffering off;` و در پاسخ FastAPI هدر `X-Accel-Buffering: no` را تنظیم کنید |
| ۱۴ | مسیر `/users/me` وارد `/users/{user_id}` شده و `422` می‌دهد | ثبت مسیر پویا *پیش از* مسیر ثابت | همیشه مسیرهای ثابت (`/users/me`) را *قبل از* مسیرهای پارامتردار (`/users/{user_id}`) تعریف کنید |
| ۱۵ | Rate Limiter همه کاربران را با IP `127.0.0.1` می‌بیند | نبود `--proxy-headers` در Uvicorn یا ارسال نشدن `X-Forwarded-For` از Nginx | پرچم‌های `--proxy-headers --forwarded-allow-ips="<proxy-cidr>"` را فعال کرده و `X-Forwarded-For` را در Nginx تنظیم کنید |

---

[بازگشت به صفحه اصلی دوره](../README_Persian.md)

</div>
