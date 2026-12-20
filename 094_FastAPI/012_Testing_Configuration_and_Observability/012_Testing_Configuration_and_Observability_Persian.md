<div dir="rtl">

# فصل ۰۱۲: تست‌نویسی، پیکربندی (Configuration) و مشاهده‌پذیری (Observability)

[English](./012_Testing_Configuration_and_Observability_English.md) | [صفحه اصلی دوره](../README_Persian.md) | [فصل قبلی: ۰۱۱ - وب‌سوکت، SSE و استریمینگ](../011_WebSockets_SSE_and_Streaming/011_WebSockets_SSE_and_Streaming_Persian.md) | [فصل بعدی: ۰۱۳ - فایل‌ها، آپلود، فرم‌ها و قالب‌ها](../013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. تست‌های خودکار سریع، ایزوله و قطعی (Deterministic) برای سرویس‌های FastAPI با استفاده از `TestClient` و `pytest` بنویسید.
2. سرویس‌های خارجی، پایگاه داده و سیستم احراز هویت را با استفاده از `app.dependency_overrides` به‌صورت امن جایگزین کنید، بدون آنکه وضعیت بین تست‌ها نشت کند.
3. مسیرهای `async def`، رویدادهای `lifespan` و درخواست‌های هم‌زمان را با `httpx.AsyncClient` و `httpx.ASGITransport` تست کنید.
4. پیکربندی تایپ‌شده و سازگار با اصول Twelve-Factor را از متغیرهای محیطی پیاده‌سازی کنید (هم با `pydantic.BaseModel` خالص و هم با `pydantic-settings`).
5. اندپوینت‌های سلامت Liveness و Readiness (سازگار با Kubernetes)، لاگ‌های ساختاریافته JSON و متریک‌های Prometheus با کاردینالیتی کنترل‌شده (`/metrics`) بسازید.

---

## ۱. استراتژی تست‌نویسی در سرویس‌های FastAPI

به دلیل تفکیک تمیز بین منطق کسب‌وکار، اسکیماهای اعتبارسنجی Pydantic و تزریق وابستگی (Dependency Injection)، اپلیکیشن‌های FastAPI به شکل ایده‌آلی از هرم تست لایه‌بندی‌شده پشتیبانی می‌کنند:

| لایه تست | ابزارها | سرعت | چه چیزی را بررسی می‌کند؟ |
| :--- | :--- | :--- | :--- |
| **تست واحد (Unit)** | `pytest`، پایتون خالص | چند میلی‌ثانیه | قوانین دامنه، اعتبارسنجی Pydantic، هش رمز عبور، پارس کردن توکن و توابع خالص |
| **تست API / یکپارچه‌سازی (ASGI درون‌پردازشی)** | `TestClient` یا `httpx.AsyncClient` + `ASGITransport` | سریع (بدون سوکت TCP) | مسیریابی، کدهای وضعیت HTTP، تزریق وابستگی، سریال‌سازی، کوئری‌های DB و هدرهای احراز هویت |
| **تست سرتاسری (E2E)** | پردازش واقعی Uvicorn + پایگاه داده واقعی | کندتر | مرزهای شبکه، Reverse Proxy، CORS، TLS و اجرای کانتینر |

### ۱.۱ `TestClient` و اجرای رویدادهای `lifespan`

کلاس `fastapi.testclient.TestClient` روی `httpx.Client` ساخته شده است و اپلیکیشن ASGI شما را **درون همان پردازش** اجرا می‌کند—بدون اشغال پورت، بدون نیاز به اجرای Uvicorn در پس‌زمینه و بدون ناپایداری شبکه.

> **نکته حیاتی:** هر زمان اپلیکیشن شما دارای تابع `lifespan` باشد، حتماً `TestClient` را داخل بلوک `with` باز کنید (`with TestClient(app) as client:`). ساخت مستقیم `client = TestClient(app)` بدون `with` باعث می‌شود رویدادهای startup و shutdown اجرا نشوند!

```python
from fastapi.testclient import TestClient


def test_health_check(app) -> None:
    with TestClient(app) as client:
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "alive"
```

### ۱.۲ جایگزینی وابستگی‌ها با `app.dependency_overrides`

در تست‌های خودکار هرگز به درگاه پرداخت واقعی، سرویس ایمیل یا پایگاه داده پروداکشن متصل نشوید. از آنجا که FastAPI تمام `Depends(provider)`ها را از طریق دیکشنری مرکزی `app.dependency_overrides` حل می‌کند، می‌توانید هر وابستگی را با یک پیاده‌سازی ساختگی (Fake) یا نشست تست جایگزین نمایید:

```python
app.dependency_overrides[get_payment_gateway] = lambda: FakePaymentGateway()
try:
    with TestClient(app) as client:
        response = client.post("/api/v1/charges", json=...)
        assert response.status_code == 201
finally:
    app.dependency_overrides.clear()
```

#### چرا بلوک `try / finally` (یا Fixture مبتنی بر `yield` در `pytest`) الزامی است؟

`app.dependency_overrides` یک **دیکشنری سراسری و تغییرپذیر روی نمونه `FastAPI`** است. اگر یک تست، وابستگی `get_current_user` یا `get_db` را بازنویسی کند و پیش از پاک‌سازی با خطا متوقف شود، تمام تست‌های بعدی آن override کهنه را به ارث می‌برند و نتایج گمراه‌کننده تولید می‌کنند.

در `pytest` این الگو را در یک fixture با `yield` کپسوله کنید:

```python
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    fake_gateway = FakePaymentGateway()
    app.dependency_overrides[get_payment_gateway] = lambda: fake_gateway
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
```

بهتر از آن، ترکیب `dependency_overrides` با **الگوی کارخانه اپلیکیشن (Application Factory)** (`def create_app(settings=...) -> FastAPI`) است که برای هر تست یک نمونه تازه از `FastAPI` می‌سازد و احتمال آلودگی وضعیت میان تست‌ها را به صفر می‌رساند.

### ۱.۳ تست اندپوینت‌های Async با `httpx.AsyncClient` و `ASGITransport`

`TestClient` به‌صورت داخلی یک پورتال هم‌زمان AnyIO روی نخ جداگانه اجرا می‌کند. برای تست‌های واقعاً ناهم‌زمان—به‌ویژه هنگام بررسی `asyncio.Lock`، ارسال درخواست‌های هم‌زمان با `asyncio.gather`، استخرهای اتصال async یا پاسخ‌های استریمی—از `httpx.AsyncClient` همراه با `httpx.ASGITransport` استفاده کنید:

```python
import asyncio
import httpx


async def verify_concurrent_requests(app) -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        results = await asyncio.gather(
            client.post("/api/v1/jobs", json={"name": "job-a"}),
            client.post("/api/v1/jobs", json={"name": "job-b"}),
        )
        assert all(r.status_code == 201 for r in results)
```

> **نکته مهم درباره `ASGITransport` و `lifespan`:** برخلاف `TestClient`، کلاس `httpx.ASGITransport(app=app)` به‌طور خودکار رویدادهای `lifespan` را اجرا نمی‌کند. باید یا به‌صورت صریح وارد `async with lifespan(app):` شوید (همانند مثال 002) یا در تست‌های `pytest` از کتابخانه `asgi-lifespan` (`LifespanManager`) استفاده کنید.

---

## ۲. مدیریت پیکربندی بر اساس اصول Twelve-Factor

اصل سوم معماری Twelve-Factor تأکید دارد: **پیکربندی را در متغیرهای محیطی (Environment Variables) ذخیره کنید** و هرگز مقادیر حساس یا وابسته به محیط را درون کد منبع یا مخزن Git قرار ندهید.

### ۲.۱ پیکربندی تایپ‌شده با `pydantic.BaseModel` در برابر `pydantic-settings`

در پروژه‌های پروداکشن با وابستگی کامل، ابزار استاندارد اکوسیستم پایتون `pydantic-settings` است:

```python
# Requires: pip install pydantic-settings
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "inventory-api"
    environment: str = Field(default="development", pattern=r"^(development|staging|production)$")
    database_url: str
    jwt_secret_key: str = Field(min_length=32)


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

هنگامی که می‌خواهید وابستگی‌های خارجی را حداقل نگه دارید—یا در محیط‌هایی که `pydantic-settings` نصب نیست—می‌توانید دقیقاً همان **اعتبارسنجی سریع در زمان راه‌اندازی (Fail-Fast)** را با `pydantic.BaseModel` خالص و `os.environ` (و در صورت نیاز `load_dotenv()` از `python-dotenv`) پیاده‌سازی کنید:

```python
import os
from typing import Mapping
from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    app_name: str = Field(default="inventory-api", min_length=1)
    environment: str = Field(default="development", pattern=r"^(development|staging|production)$")
    max_page_size: int = Field(default=100, ge=1, le=1000)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AppSettings":
        source = os.environ if env is None else env
        return cls(
            app_name=source.get("APP_NAME", "inventory-api"),
            environment=source.get("APP_ENV", "development"),
            max_page_size=int(source.get("APP_MAX_PAGE_SIZE", "100")),
        )
```

### ۲.۲ بهترین شیوه‌های مدیریت تنظیمات

1. **خطای سریع در زمان شروع (Fail-Fast):** تمام متغیرهای ضروری را پیش از پذیرش اولین درخواست اعتبارسنجی کنید؛ کشف نبود `DATABASE_URL` چند ساعت پس از استقرار، فاجعه عملیاتی است.
2. **هرگز فایل `.env` حاوی کلیدهای واقعی را کامیت نکنید:** تنها `.env.example` با مقادیر نمونه را در Git قرار دهید و `.env` را به `.gitignore` اضافه کنید.
3. **تزریق تنظیمات با `Depends(get_settings)` یا `create_app(settings)`:** از خواندن مستقیم `os.environ[...]` داخل روت‌ها بپرهیزید تا تست‌نویسی شفاف بماند.
4. **عدم ثبت اسرار در لاگ‌ها:** توکن‌ها، رمزهای عبور و رشته‌های اتصال پایگاه داده را هرگز در لاگ یا پاسخ خطا چاپ نکنید.

---

## ۳. مشاهده‌پذیری (Observability) در پروداکشن: پروب‌های سلامت، لاگ ساختاریافته و متریک‌ها

مشاهده‌پذیری هنگام بروز مشکل در محیط تولید به سه پرسش کلیدی پاسخ می‌دهد:

1. **آیا سرویس زنده و آماده پاسخ‌دهی به ترافیک است؟** <- **پروب‌های سلامت (Health Probes)**
2. **سرعت و نرخ خطای سرویس در همین لحظه چگونه است؟** <- **متریک‌ها (Metrics)**
3. **دقیقاً چه زنجیره‌ای از رخدادها برای یک درخواست ناموفق اتفاق افتاد؟** <- **لاگ‌های ساختاریافته و ردیابی (Logs & Traces)**

### ۳.۱ تفاوت Liveness و Readiness

سامانه‌های ارکستراسیون مانند Kubernetes، ECS و Nomad دو مسیر سلامت مجزا را بررسی می‌کنند:

| نوع پروب | مسیر رایج | هدف | آیا باید به پایگاه داده کوئری بزند؟ | پیامد شکست |
| :--- | :--- | :--- | :--- | :--- |
| **Liveness** | `/health/live` | تأیید اینکه پردازش پایتون و حلقه رویداد قفل (Deadlock) نشده‌اند | **خیر!** (در غیر این صورت یک اختلال کوتاه DB تمام پادها را هم‌زمان ری‌استارت می‌کند) | کانتینر متوقف و مجدداً راه‌اندازی می‌شود |
| **Readiness** | `/health/ready` | تأیید آمادگی نمونه برای پذیرش ترافیک واقعی در لحظه | **بله** (بررسی سبک با تایم‌اوت کوتاه مانند `SELECT 1`) | نمونه با پاسخ `503 Service Unavailable` موقتاً از Load Balancer خارج می‌شود |

### ۳.۲ لاگ دسترسی ساختاریافته JSON

لاگ‌های متنی ساده (`GET /items/42 200 14ms`) در سامانه‌های جمع‌آوری لاگ (ELK، Datadog، Grafana Loki، CloudWatch) به‌سختی پارس می‌شوند. به‌جای آن، برای هر درخواست **یک آبجکت JSON در یک خط** شامل فیلدهای یکنواخت ثبت کنید:

- `timestamp` (فرمت ISO-8601 در منطقه زمانی UTC)
- `level` (`INFO`، `WARNING`، `ERROR`)
- `service` و `environment`
- `request_id` (شناسه همبستگی درخواست در سراسر میکروسرویس‌ها)
- `method`، `path` (الگوی مسیر)، `status_code` و `duration_ms`

### ۳.۳ متریک‌های Prometheus و تله کاردینالیتی بالا (High-Cardinality)

پرومتئوس مسیر `/metrics` را در قالب متنی استاندارد (`text/plain; version=0.0.4`) جمع‌آوری می‌کند. برای هر سرویس HTTP سیگنال‌های طلایی **RED** را اندازه بگیرید:

- **Rate (نرخ):** `http_requests_total{method, path, status}`
- **Errors (خطاها):** نسبت کدهای `5xx` به کل درخواست‌ها
- **Duration (مدت‌زمان):** `http_request_duration_seconds_bucket` / `_sum` / `_count`

> **تله بحرانی در پروداکشن — برچسب‌های با کاردینالیتی بالا:**
> هرگز مقدار خام `request.url.path` را به‌عنوان label در متریک Prometheus نگذارید! اگر مسیر شما `/api/v1/items/1` تا `/api/v1/items/9000000` باشد، میلیون‌ها سری زمانی ساخته می‌شود و حافظه Prometheus سرریز می‌گردد.
> به‌جای آن، الگوی مسیر تطبیق‌داده‌شده در FastAPI را از `request.scope.get("route")` استخراج کنید:
>
> ```python
> route = request.scope.get("route")
> route_path = getattr(route, "path", request.url.path)  # "/api/v1/items/{item_id}"
> ```

در محیط‌های واقعی پروداکشن از کتابخانه‌های `prometheus-client` یا `prometheus-fastapi-instrumentator` برای هیستوگرام‌ها و حالت چندپردازشی، و از **OpenTelemetry** (`opentelemetry-instrumentation-fastapi`) برای ردیابی توزیع‌شده (Distributed Tracing) بهره ببرید.

---

## ۴. مثال‌های قابل اجرا

تمامی مثال‌های این فصل مستقل هستند و مستقیماً با پایتون ۳.۱۲ از ریشه مخزن (`c:\Users\Edris\MyProjects\Software_Engineer`) اجرا می‌شوند.

### مثال ۰۰۱: `TestClient` و `app.dependency_overrides`

- **فایل:** [`examples/001_testclient_and_dependency_overrides.py`](./examples/001_testclient_and_dependency_overrides.py)
- **هدف:** نمایش تعریف پروتکل `PaymentGateway`، تزریق آن با `Depends`، جایگزینی با `FakePaymentGateway` در تست‌ها برای هر دو سناریوی موفق (`201`) و خطای سرویس بالادستی (`502`)، بررسی خطای اعتبارسنجی `422` و پاک‌سازی تضمینی با `try / finally`.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\012_Testing_Configuration_and_Observability\examples\001_testclient_and_dependency_overrides.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 001_testclient_and_dependency_overrides verified all assertions.
  ```
- **محدودیت‌ها:** از یک Fake درون‌حافظه‌ای به‌جای سرور شبیه‌ساز HTTP (مانند `respx`) استفاده می‌کند که برای تست‌های سریع لایه سرویس و API ایده‌آل است.

### مثال ۰۰۲: تست ناهم‌زمان با `httpx.AsyncClient` و `ASGITransport`

- **فایل:** [`examples/002_async_httpx_testing.py`](./examples/002_async_httpx_testing.py)
- **هدف:** نمایش تست یک اپلیکیشن ناهم‌زمان FastAPI دارای `lifespan` و `asyncio.Lock` با ارسال هم‌زمان چندین درخواست از طریق `asyncio.gather` و `httpx.ASGITransport(app=app)`.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\012_Testing_Configuration_and_Observability\examples\002_async_httpx_testing.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 002_async_httpx_testing verified concurrent ASGI requests.
  ```
- **محدودیت‌ها:** به‌دلیل آنکه `httpx.ASGITransport` رویدادهای `lifespan` را خودکار اجرا نمی‌کند، در این مثال به‌صورت دستی `async with lifespan(app):` فراخوانی شده است.

### مثال ۰۰۳: پیکربندی تایپ‌شده، پروب‌های سلامت، لاگ ساختاریافته و متریک‌های Prometheus

- **فایل:** [`examples/003_settings_health_probes_and_metrics.py`](./examples/003_settings_health_probes_and_metrics.py)
- **هدف:** ساخت یک کارخانه اپلیکیشن مشاهده‌پذیر شامل `AppSettings` خوانده‌شده از متغیرهای محیطی، مسیرهای `/health/live` و `/health/ready` (با تغییر وضعیت بین `200` و `503`)، ثبت لاگ دسترسی JSON و خروجی Prometheus در `/metrics` با برچسب‌های کم‌کاردینالیتی.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\012_Testing_Configuration_and_Observability\examples\003_settings_health_probes_and_metrics.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 003_settings_health_probes_and_metrics verified probes, logs, and Prometheus metrics.
  ```
- **محدودیت‌ها:** متریک‌ها در حافظه یک پردازش نگهداری می‌شوند؛ در استقرارهای چندکارگری (Multi-worker) باید از حالت چندپردازشی `prometheus_client` یا جمع‌آورنده OpenTelemetry استفاده کنید.

---

## ۵. اشتباهات رایج و دام‌های پروداکشن

1. **فراموش کردن `with TestClient(app) as client:`:** بدون بلوک `with`، رویدادهای `lifespan` اجرا نمی‌شوند و ویژگی‌های `app.state` مقداردهی نخواهند شد (`AttributeError`).
2. **نشت `app.dependency_overrides` بین تست‌ها:** همیشه پاک‌سازی را داخل `finally` یا teardown فیکسچر `pytest` قرار دهید.
3. **کوئری زدن به پایگاه داده در `/health/live`:** در زمان اختلال کوتاه پایگاه داده باعث ری‌استارت آبشاری تمام پادها می‌شود. بررسی پایگاه داده را فقط در `/health/ready` بگذارید.
4. **ثبت URL خام در labelهای Prometheus:** منجر به انفجار کاردینالیتی و کرش حافظه سرور مانیتورینگ می‌شود؛ همیشه از الگوی مسیر (`route.path`) استفاده کنید.
5. **کش کردن تنظیمات با `@lru_cache` و تغییر `os.environ` در تست بدون پاک‌سازی کش:** یا `get_settings.cache_clear()` را صدا بزنید یا تنظیمات را مستقیم به `create_app(settings)` پاس دهید.
6. **استفاده بی‌ملاحظه از `@app.middleware("http")` برای پاسخ‌های استریمی:** در سرویس‌های حساس به تأخیر یا دارای استریم، میان‌افزار خالص ASGI (فصل‌های ۰۱۴ و ۰۱۵) بسیار بهینه‌تر است.

---

## ۶. تمرین‌های عملی

1. **فیکسچر بازگشت تراکنش پایگاه داده:** یک فیکسچر `pytest` بنویسید که پیش از هر تست یک تراکنش SQLAlchemy باز کند، `get_db` را بازنویسی نماید و در پایان تست `rollback` کند تا بدون ساخت مجدد جدول‌ها، هر تست محیطی تمیز داشته باشد.
2. **تست بازنویسی احراز هویت:** یک وابستگی `X-API-Key` به مثال ۰۰۱ اضافه کنید و تست‌هایی برای نبود کلید (`401`)، کلید نامعتبر (`403`) و جایگزینی کاربر تستی (`201`) بنویسید.
3. **سطل‌های هیستوگرام تأخیر:** کلاس `MetricsRegistry` در مثال ۰۰۳ را توسعه دهید تا سطل‌های هیستوگرام Prometheus (`le="0.01"`، `le="0.05"`، `le="0.25"`، `le="+Inf"`) را برای محاسبه p95 و p99 تولید کند.
4. **نگهبان تایم‌اوت در Readiness:** مسیر `/health/ready` را طوری تغییر دهید که بررسی ناهم‌زمان پایگاه داده را با `asyncio.wait_for(..., timeout=1.0)` اجرا کند تا در صورت قفل شدن پایگاه داده، پروب سریعاً `503` برگرداند.

---

[فصل بعدی: ۰۱۳ - فایل‌ها، آپلود، فرم‌ها و قالب‌ها <-](../013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_Persian.md)

</div>
