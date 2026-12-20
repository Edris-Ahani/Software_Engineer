<div dir="rtl">

[English](./007_Async_Background_Tasks_and_Lifespan_English.md) | [فهرست سرفصل‌ها](../README_Persian.md) | [فصل قبلی: فصل ۰۰۶ - تزریق وابستگی پیشرفته](../006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_Persian.md) | [فصل بعدی: فصل ۰۰۸ - پایگاه‌داده، SQLAlchemy 2 و مهاجرت‌ها](../008_Databases_SQLAlchemy_2_and_Migrations/008_Databases_SQLAlchemy_2_and_Migrations_Persian.md)

# فصل ۰۰۷: هم‌زمانی ناهمگام (Async)، وظایف پس‌زمینه (BackgroundTasks) و چرخه حیات برنامه (Lifespan)

فریم‌ورک FastAPI بر پایه Starlette و AnyIO ساخته شده است و اجرای ناهمگام (Asynchronous) یکی از مهم‌ترین نقاط قوت آن محسوب می‌شود. با این حال، نوشتن کورکورانه `async def` می‌تواند API شما را از کد همگام معمولی **کندتر** کند، به‌ویژه اگر به‌اشتباه حلقه رویداد (Event Loop) را مسدود (Block) کنید. همچنین درک تفاوت میان کارهای پس از پاسخ (`BackgroundTasks`) با صف‌های توزیع‌شده (مانند Celery، ARQ یا Dramatiq) و مدیریت صحیح منابع مشترک در چرخه حیات ASGI (`lifespan`) مرز میان یک نمونه آزمایشی و یک سرویس آماده تولید (Production) است.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. توضیح دهید FastAPI چگونه مسیرها و وابستگی‌های `async def` و `def` را بین حلقه رویداد `asyncio` و استخر تردهای کاری (Worker Thread Pool) کتابخانه AnyIO توزیع می‌کند.
2. با انتخاب امضای تابع مناسب یا انتقال فراخوانی‌های مسدودکننده با `asyncio.to_thread(...)` از قفل‌شدن حلقه رویداد (Event-Loop Starvation) جلوگیری کنید.
3. کارهای سبک پس از ارسال پاسخ را با `BackgroundTasks` (در مسیرها و وابستگی‌ها) زمان‌بندی کنید و بدانید چه زمانی باید به صف پیام خارجی مهاجرت کنید.
4. منابع سطح فرایند (مانند استخر اتصال، کلاینت HTTP، مدل‌های یادگیری ماشین و کش) را با `@asynccontextmanager async def lifespan(app)` و `app.state` ایمن مدیریت کنید.
5. برنامه‌های دارای `lifespan` را به‌درستی با `with TestClient(app) as client:` تست کنید.

---

## ۱. نحوه اجرای `async def` در برابر `def` در FastAPI

در لایه زیرین، یک سرور ASGI مانند Uvicorn برای هر فرایند کاری (Worker Process) یک **حلقه رویداد تک‌تردی (Single-Threaded Event Loop)** اجرا می‌کند. هنگام ورود یک درخواست HTTP، فریم‌ورک FastAPI بررسی می‌کند که تابع مسیر (و هر وابستگی آن) یک Coroutine (`async def`) است یا یک تابع معمولی (`def`):

```text
Incoming HTTP Request (Uvicorn / ASGI Event Loop Thread)
   │
   ├── Endpoint is `async def`
   │     └── Executed DIRECTLY on the main event loop thread.
   │         Must ONLY perform non-blocking `await` operations!
   │
   └── Endpoint is `def`
         └── Offloaded via AnyIO to the external worker thread pool
             (default capacity: 40 threads via CapacityLimiter).
             Safe for blocking I/O (sync SQLAlchemy, requests, file I/O).
```

### جدول تصمیم‌گیری: `def` در برابر `async def`

| سناریو | امضای پیشنهادی | دلیل فنی |
| :--- | :--- | :--- |
| استفاده از درایورهای ناهمگام (`httpx.AsyncClient`، `asyncpg`، `redis.asyncio`، `motor`) | `async def` | هنگام `await` بدون اشغال ترد معلق می‌شود و هزاران درخواست هم‌زمان را مدیریت می‌کند. |
| استفاده از درایورهای همگام مسدودکننده (`psycopg2`، `sqlalchemy` همگام، `requests`، `boto3`، فایل‌سیستم) | `def` | FastAPI آن را به‌صورت خودکار در استخر ترد AnyIO اجرا می‌کند تا حلقه رویداد آزاد بماند. |
| مسیر ترکیبی: بیشتر کد ناهمگام است اما یک تابع قدیمی مسدودکننده دارد | `async def` به همراه `await asyncio.to_thread(fn, ...)` | هماهنگی ناهمگام حفظ می‌شود و تنها همان فراخوانی مسدودکننده به ترد کاری منتقل می‌گردد. |
| بارهای پردازشی سنگین CPU (پردازش تصویر، استنتاج سنگین ML، هش‌کردن bcrypt) | انتقال به `ProcessPoolExecutor`، صف کارگر مجزا یا `asyncio.to_thread` (برای افزونه‌های C که GIL را آزاد می‌کنند) | قفل GIL پایتون اجازه اجرای موازی کد خالص پایتون در تردها را نمی‌دهد و اجرای آن روی Event Loop کل کاربران هم‌زمان را متوقف می‌کند. |

### رایج‌ترین ضدالگو در هم‌زمانی: مسدودسازی داخل `async def`

```python
import time
from fastapi import FastAPI

app = FastAPI()


# BAD: Blocks the single event loop thread for 2 seconds.
# Every other concurrent request on this worker process stalls!
@app.get("/bad-blocking-async")
async def bad_endpoint() -> dict[str, str]:
    time.sleep(2.0)
    return {"status": "stalled everyone"}


# GOOD Option A: Use a plain `def` so FastAPI uses the worker thread pool.
@app.get("/good-sync")
def good_sync_endpoint() -> dict[str, str]:
    time.sleep(2.0)
    return {"status": "ran on worker thread"}


# GOOD Option B: Use `asyncio.to_thread` inside `async def`.
@app.get("/good-offloaded")
async def good_offloaded_endpoint() -> dict[str, str]:
    import asyncio

    await asyncio.to_thread(time.sleep, 2.0)
    return {"status": "safely offloaded"}
```

> **نکته درباره اشباع استخر ترد (Thread Pool Saturation):** ظرفیت پیش‌فرض استخر ترد AnyIO برابر با `40` ترد برای هر Worker Process است. اگر ۴۰ درخواست هم‌زمان کند از نوع `def` به‌طور هم‌زمان مسدود شوند، درخواست ۴۱ام باید منتظر آزاد شدن ترد بماند—در حالی که مسیرهای `async def` همچنان بلافاصله اجرا می‌شوند. در صورت نیاز و پس از پروفایلینگ می‌توانید مقدار `anyio.to_thread.current_default_thread_limiter().total_tokens` را در شروع `lifespan` تنظیم کنید، اما مهاجرت عملیات I/O پرترافیک به درایورهای ناهمگام معمولاً راه‌حل تمیزتری است.

---

## ۲. اجرای کارهای پس از پاسخ با `BackgroundTasks`

بسیاری از اوقات یک Endpoint نیاز به اجرای اثرات جانبی (Side Effects) دارد—مانند ثبت لاگ ممیزی (Audit Log)، ارسال ایمیل تراکنشی، پاک‌سازی کش یا ارسال Webhook—بدون اینکه کاربر مجبور شود پیش از دریافت کد وضعیت HTTP منتظر اتمام آن کار ثانویه بماند.

FastAPI کلاس `BackgroundTasks` متعلق به Starlette را به‌عنوان یک پارامتر ویژه ارائه می‌دهد که می‌توان آن را هم در **مسیرها** و هم در **وابستگی‌ها (Dependencies)** تزریق کرد:

```python
from fastapi import BackgroundTasks, Depends, FastAPI, status

app = FastAPI()


def write_audit(event: str) -> None:
    print(f"Audit: {event}")


def add_request_audit(background_tasks: BackgroundTasks) -> None:
    background_tasks.add_task(write_audit, "route.called")


@app.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
async def submit_job(
    background_tasks: BackgroundTasks,
    _: None = Depends(add_request_audit),
) -> dict[str, str]:
    background_tasks.add_task(write_audit, "job.accepted")
    return {"status": "accepted"}
```

### جزئیات رفتاری کلیدی که باید بدانید

1. **اجرای ترتیبی (Sequential):** تمام وظایفی که به `BackgroundTasks` اضافه می‌شوند (چه در وابستگی‌ها و چه در خود مسیر) در یک لیست واحد ادغام شده و پس از آماده‌سازی پاسخ HTTP به‌صورت **ترتیبی (FIFO)** اجرا می‌شوند.
2. **قوانین یکسان Sync/Async:** وظیفه `def` در استخر ترد AnyIO اجرا می‌شود و وظیفه `async def` مستقیماً روی حلقه رویداد اجرا می‌گردد.
3. **اجرا در همان حافظه فرایند:** این وظایف درون **همان فرایند Uvicorn** که پاسخ را داده اجرا می‌شوند. در صورت ری‌استارت، کرش یا دریافت سیگنال `SIGKILL`، وظایف در صف **برای همیشه از دست می‌روند**.
4. **تله نشست پایگاه‌داده (DB Session Trap):** هرگز یک شیء `Session` وابسته به درخواست (تولیدشده با `yield`) را به وظیفه پس‌زمینه پاس ندهید! ممکن است هنگام اجرای وظیفه پس‌زمینه، نشست قبلاً بسته یا Commit شده باشد. به‌جای آن شناسه‌های ساده (مانند `order_id: int`) را پاس دهید و داخل وظیفه پس‌زمینه نشست تازه باز کنید.

### مقایسه `BackgroundTasks` با صف‌های وظایف توزیع‌شده

| معیار | FastAPI `BackgroundTasks` | Celery / ARQ / Dramatiq / Cloud Tasks |
| :--- | :--- | :--- |
| زیرساخت موردنیاز | بدون نیاز به سرویس اضافه | نیازمند Broker (Redis، RabbitMQ، SQS یا Postgres) و کارگرهای مجزا |
| ماندگاری و تلاش مجدد | ندارد (با کرش از بین می‌رود؛ Retry/DLQ داخلی ندارد) | صف ماندگار، تلاش مجدد با Exponential Backoff، صف پیام‌های ناموفق (DLQ) |
| بهترین کاربرد | اثرات جانبی سریع (کمتر از ۱–۲ ثانیه) و غیرحیاتی (لاگ ممیزی، متریک، وب‌هوک سبک) | کارهای سنگین و حیاتی (ساخت PDF/ویدیو، صورتحساب، ایمیل انبوه، تحویل تضمینی) |
| مقیاس‌پذیری | منابع CPU/RAM را با کارگرهای وب شریک می‌شود | ناوگان کارگرهای پس‌زمینه به‌طور مستقل مقیاس‌پذیر است |

---

## ۳. چرخه حیات برنامه (`@asynccontextmanager` Lifespan)

در نسخه‌های قدیمی‌تر FastAPI از دکوراتورهای `@app.on_event("startup")` و `@app.on_event("shutdown")` استفاده می‌شد. هر دو اکنون **منسوخ (Deprecated)** شده‌اند و جایگزین رسمی آن‌ها مدیر زمینه ناهمگام `lifespan` در ASGI است.

### چرا `lifespan` برتری دارد؟

- **حوزه متغیر واحد (Single Lexical Scope):** منابعی که در زمان راه‌اندازی ساخته می‌شوند، به‌طور طبیعی در همان تابع برای پاک‌سازی زمان خاموش‌شدن در دسترس هستند—بدون نیاز به متغیرهای سراسری ناامن.
- **پاک‌سازی تضمینی:** قرار دادن `yield` درون بلوک `try ... finally` تضمین می‌کند استخرهای اتصال، کلاینت‌های HTTP و فایل‌ها حتی هنگام وقوع خطا به‌شکل تمیز بسته شوند.
- **اشتراک‌گذاری وضعیت با `app.state`:** نمونه‌های ماندگار (`httpx.AsyncClient`، موتور `AsyncEngine` در SQLAlchemy، استخر Redis یا مدل ML بارگذاری‌شده) را روی `app.state` ذخیره کنید و از طریق وابستگی‌ها با خواندن `request.app.state` در اختیار مسیرها قرار دهید.

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 1. Startup phase (runs BEFORE accepting any HTTP traffic)
    client = create_shared_http_client()
    app.state.http_client = client
    try:
        yield
    finally:
        # 2. Shutdown phase (runs AFTER in-flight requests drain)
        await client.aclose()


app = FastAPI(lifespan=lifespan)


def get_http_client(request: Request):
    return request.app.state.http_client
```

> **تله مهم در تست با `TestClient`:** ساختن `client = TestClient(app)` **بدون** بلوک `with` رویدادهای `lifespan` را اجرا **نمی‌کند**! همیشه به شکل زیر بنویسید:
> ```python
> with TestClient(app) as client:
>     response = client.get("/health")
> ```

---

## ۴. مثال‌های قابل اجرا

تمامی مثال‌های این فصل مستقل هستند و بخش خودآزمایی خودکار در `if __name__ == "__main__":` دارند.

| شماره | فایل | موضوع و هدف مثال | دستور اجرا (ویندوز) |
| :--- | :--- | :--- | :--- |
| ۰۰۱ | [`001_sync_vs_async_and_threadpool.py`](./examples/001_sync_vs_async_and_threadpool.py) | مقایسه شناسه ترد (Thread ID) در مسیرهای `async def`، `def` (استخر ترد AnyIO) و انتقال با `asyncio.to_thread`. | `cmd /c py -3.12 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples/001_sync_vs_async_and_threadpool.py` |
| ۰۰۲ | [`002_background_tasks_audit_and_emails.py`](./examples/002_background_tasks_audit_and_emails.py) | ترکیب وظایف پس‌زمینه ثبت‌شده در وابستگی و مسیر (هر دو نوع sync و async) برای ثبت لاگ ممیزی و ارسال اعلان. | `cmd /c py -3.12 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples/002_background_tasks_audit_and_emails.py` |
| ۰۰۳ | [`003_lifespan_state_and_resource_cleanup.py`](./examples/003_lifespan_state_and_resource_cleanup.py) | راه‌اندازی یک `ResourcePool` مشترک در `@asynccontextmanager async def lifespan`، تزریق آن از طریق `app.state` و بررسی پاک‌سازی در زمان خروج. | `cmd /c py -3.12 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples/003_lifespan_state_and_resource_cleanup.py` |

### خروجی مورد انتظار و محدودیت‌ها

- **خروجی مورد انتظار:** هر اسکریپت پاسخ‌های JSON دریافتی از `TestClient` را چاپ می‌کند، جداسازی تردها / اجرای وظایف پس‌زمینه / گذارهای چرخه حیات را با `assert` بررسی می‌نماید و در نهایت پیام `All ... assertions passed.` را با کد خروج `0` نمایش می‌دهد.
- **اجرا به‌عنوان سرور زنده:** از آنجا که هر فایل یک متغیر `app` در سطح ماژول دارد، می‌توانید هر مثال را با Uvicorn به‌صورت تعاملی اجرا کنید:
  ```powershell
  cmd /c py -3.12 -m uvicorn 001_sync_vs_async_and_threadpool:app --app-dir 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples --reload
  ```
- **محدودیت‌ها:** مثال ۰۰۲ برای اجرا بدون نیاز به شبکه و سرویس جانبی از لیست‌های داخل حافظه (`AUDIT_LOG` و `SENT_NOTIFICATIONS`) به‌جای سرور SMTP یا پایگاه‌داده واقعی استفاده می‌کند. مثال ۰۰۳ نیز استخر اتصال را شبیه‌سازی می‌کند و سوکت واقعی به Redis/PostgreSQL باز نمی‌نماید.

---

## ۵. اشتباهات رایج و تله‌ها

1. **فراخوانی `requests.get()` یا `time.sleep()` داخل `async def`:** کل حلقه رویداد را برای تمامی کاربران هم‌زمان متوقف می‌کند. به `httpx.AsyncClient` / `asyncio.sleep` مهاجرت کنید، مسیر را به `def` تغییر دهید یا فراخوانی مسدودکننده را با `await asyncio.to_thread(...)` پوشش دهید.
2. **ساختن `httpx.AsyncClient` یا Engine پایگاه‌داده جدید در هر درخواست:** باعث نشت سوکت (Socket Leak) و از دست رفتن اتصال‌های پایدار TCP/TLS می‌شود. کلاینت‌های مشترک را یک بار در `lifespan` بسازید و در `finally` ببندید.
3. **ارسال نشست پایگاه‌داده وابسته به درخواست به `BackgroundTasks`:** موجب خطای `DetachedInstanceError` یا نشست بسته‌شده می‌شود. شناسه‌های ساده را ارسال کنید و داخل وظیفه پس‌زمینه نشست تازه بسازید.
4. **فرض ماندگاری `BackgroundTasks` پس از ری‌استارت:** وظایف درون‌فرایندی هیچ تضمینی برای تحویل ندارند. برای فرایندهای حیاتی کسب‌وکار از Broker ماندگار (Celery، ARQ، Dramatiq یا الگوی Transactional Outbox) استفاده کنید.
5. **فراموش کردن `with TestClient(app) as client:` در تست‌ها:** منجر به خطای `AttributeError: 'State' object has no attribute '...'` می‌شود، زیرا تابع `lifespan` هرگز اجرا نشده است.
6. **ترکیب هم‌زمان `@app.on_event` و `lifespan=`:** در FastAPI اگر پارامتر `lifespan=` را به `FastAPI(...)` بدهید، هندلرهای قدیمی `@app.on_event("startup")` نادیده گرفته می‌شوند. تمام منطق را به `lifespan` منتقل کنید.

---

## ۶. تمرین‌های عملی

1. **بنچمارک هم‌زمانی استخر ترد:** فایل `001_sync_vs_async_and_threadpool.py` را با یک مسیر `/cpu-heavy` گسترش دهید که مجموع مربعات اعداد را در یک حلقه محاسبه کند. تأثیر تأخیر آن را روی `/async-native` در سه حالت مقایسه کنید: اجرای مستقیم در `async def`، انتقال با `asyncio.to_thread` و انتقال به `ProcessPoolExecutor`.
2. **وب‌هوک پس‌زمینه مقاوم در برابر خطا:** فایل `002_background_tasks_audit_and_emails.py` را طوری تغییر دهید که `dispatch_order_notification` در اولین تلاش یک خطای موقت شبیه‌سازی کند و به‌جای پرتاب استثنای کنترل‌نشده، خطا را با جزئیات ساختاریافته در لیستی به نام `FAILED_NOTIFICATIONS` ثبت کند.
3. **مسیر آمادگی سرویس (Readiness Probe):** فایل `003_lifespan_state_and_resource_cleanup.py` را گسترش دهید تا پرچم `app.state.is_ready = False` را در ابتدای شروع تنظیم کرده، تنها پس از باز شدن استخر آن را `True` کند و مسیر `/ready` را طوری پیاده‌سازی کنید که در صورت آماده نبودن یا بسته‌بودن استخر، کد `503 Service Unavailable` برگرداند.

---

## منابع رسمی

- [مستندات رسمی FastAPI درباره هم‌زمانی و async / await](https://fastapi.tiangolo.com/async/)
- [مستندات رسمی FastAPI درباره Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [مستندات رسمی FastAPI درباره Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
- [مستندات Starlette درباره Lifespan](https://www.starlette.io/lifespan/)

</div>
