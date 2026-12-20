<div dir="rtl">

# فصل ۰۰۱: معرفی FastAPI، معماری ASGI و نصب

[English](./001_Introduction_ASGI_and_Installation_English.md) | [فهرست دوره](../README_Persian.md) | [بعدی: فصل ۰۰۲ — مسیریابی، پارامترهای مسیر و کوئری ←](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_Persian.md)

---

## ۱. FastAPI چیست و چرا در مهندسی نرم‌افزار اهمیت دارد؟

**FastAPI** یک فریم‌ورک مدرن و فوق‌العاده سریع پایتون برای ساخت APIهای HTTP، میکروسرویس‌ها و بک‌اندهای بلادرنگ است که کاملاً بر پایه **Type Hints استاندارد پایتون** طراحی شده است. برخلاف فریم‌ورک‌های قدیمی‌تر که برای اعتبارسنجی داده، مستندسازی OpenAPI و سریال‌سازی نیازمند چندین کتابخانه جداگانه هستند، FastAPI همه این قابلیت‌ها را در یک طراحی یکپارچه روی دو ستون بسیار پایدار ترکیب می‌کند:

1. **[Starlette](https://www.starlette.io/)**: لایه وب و ASGI را مدیریت می‌کند — شامل مسیریابی (Routing)، میان‌افزارها (Middleware)، وب‌سوکت‌ها (WebSockets)، تسک‌های پس‌زمینه، استریم پاسخ و رویدادهای چرخه حیات (Lifespan).
2. **[Pydantic v2](https://docs.pydantic.dev/latest/)**: تجزیه داده، اعتبارسنجی، سریال‌سازی و تولید JSON Schema را با هسته کامپایل‌شده Rust (`pydantic-core`) انجام می‌دهد.

### نقاط قوت معماری

- **منبع واحد حقیقت (Single Source of Truth)**: تعریف یک‌باره تایپ‌ها به‌صورت هم‌زمان اعتبارسنجی درخواست، تبدیل نوع، سریال‌سازی پاسخ، تکمیل خودکار IDE، تحلیل استاتیک (`mypy`/`pyright`) و مستندات OpenAPI 3.1 را تولید می‌کند.
- **اجرای هم‌زمان ناهمگام (Async) و ایمن همگام (Sync)**: هم از توابع `async def` روی Event Loop پشتیبانی می‌کند و هم توابع معمولی `def` را به‌صورت خودکار در Threadpool کتابخانه AnyIO اجرا می‌کند تا عملیات I/O مسدودکننده کل سرور را قفل نکند.
- **تزریق وابستگی داخلی (Dependency Injection)**: سیستم گراف وابستگی بسیار تمیز که وضعیت سراسری (Global State) را حذف کرده و تست‌نویسی را فوق‌العاده ساده می‌کند.
- **مستندسازی تعاملی خودکار**: هر اپلیکیشن بدون نوشتن حتی یک خط YAML، مسیرهای `/openapi.json`، رابط Swagger UI در `/docs` و ReDoc در `/redoc` را ارائه می‌دهد.

---

## ۲. مقایسه WSGI و ASGI: درک لایه زیرین اجرا

برای طراحی سرویس‌های پایدار با FastAPI، شناخت پروتکل بین سرور شبکه و کد پایتون ضروری است.

| ویژگی | WSGI (PEP 3333) | ASGI (Asynchronous Server Gateway Interface) |
| :--- | :--- | :--- |
| **مدل اجرا** | تابع همگام `(environ, start_response)` | کوروتین ناهمگام `async def app(scope, receive, send)` |
| **همزمانی (Concurrency)** | یک ترد یا پردازش به ازای هر درخواست | Event Loop غیرمسدودکننده (`asyncio` / `uvloop`) + Threadpool برای کد همگام |
| **پروتکل‌ها** | فقط درخواست-پاسخ HTTP/1.x | HTTP/1.1، HTTP/2، WebSockets، Lifespan (`startup`/`shutdown`)، SSE |
| **سرورها** | Gunicorn (ورکر همگام)، Waitress، uWSGI | **Uvicorn**، Hypercorn، Daphne، Granian |
| **فریم‌ورک‌ها** | Flask (کلاسیک)، Django (کلاسیک) | **FastAPI**، Starlette، Litestar، Django ASGI |

### ASGI در زیر کاپوت چگونه کار می‌کند؟

یک اپلیکیشن ASGI 3.0 در ساده ترین حالت صرفاً یک تابع ناهمگام با سه پارامتر است:

1. **`scope: dict[str, Any]`**: فراداده اتصال (مثلاً `type="http"`، `method="GET"`، `path="/ping"` و هدرها به‌صورت تاپل بایتی).
2. **`receive: Callable[[], Awaitable[dict]]`**: تابع ناهمگام برای دریافت رویدادهای ورودی مثل تکه‌های بدنه `http.request` یا قطع اتصال `http.disconnect`.
3. **`send: Callable[[dict], Awaitable[None]]`**: تابع ناهمگام برای ارسال رویدادهای پاسخ: ابتدا `http.response.start` (کد وضعیت و هدرهای بایتی) و سپس یک یا چند پیام `http.response.body`.

وقتی در FastAPI می‌نویسید `app = FastAPI()`، خود `app` یک شیء فراخوانی‌شدنی ASGI است. سرور Uvicorn اتصالات TCP را می‌پذیرد، بایت‌های HTTP را به رویدادهای ASGI تبدیل می‌کند، `await app(scope, receive, send)` را صدا می‌زند و Starlette و FastAPI مسیریابی، اعتبارسنجی Pydantic، حل وابستگی‌ها، کدگذاری JSON و مدیریت خطا را بر عهده می‌گیرند.

### چرخه حیات یک درخواست در FastAPI

```text
Client HTTP Request
   -> Uvicorn (ASGI Server: TCP + HTTP parsing -> scope/receive/send)
      -> Starlette Middleware Stack (CORS, GZip, TrustedHost, Custom)
         -> FastAPI Router (Matches path + HTTP method)
            -> Dependency Injection Solver (Resolves sub-dependencies)
               -> Pydantic v2 Validation (Path, Query, Header, Cookie, Body)
                  -> Endpoint Execution (async def on loop OR def in threadpool)
                     -> Response Serialization & Filtering (response_model)
   <- Client HTTP Response (JSON / Stream / File / Error)
```

---

## ۳. راهنمای نصب رسمی (ویندوز، لینوکس، مک‌اواس)

برای آخرین نسخه‌ها و نکات پلتفرم‌ها همیشه به مستندات رسمی مراجعه کنید:
- **مستندات رسمی FastAPI**: https://fastapi.tiangolo.com/
- **مستندات رسمی Pydantic v2**: https://docs.pydantic.dev/latest/
- **مستندات رسمی Uvicorn**: https://www.uvicorn.org/
- **مستندات رسمی مدیر بسته uv**: https://docs.astral.sh/uv/

پکیج اکسترای `"fastapi[standard]"` به‌صورت یکجا `fastapi`، `uvicorn[standard]`، `fastapi-cli`، `httpx`، `jinja2`، `python-multipart`، `email-validator` و `pydantic` را نصب می‌کند.

### روش اول (پیشنهادی): استفاده از `uv` (سریع و تکرارپذیر)

#### ویندوز (PowerShell / Command Prompt)

```powershell
# Install uv (official installer)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Initialize a project and add FastAPI with standard extras
cmd /c uv init my-fastapi-app
cmd /c "cd my-fastapi-app && uv add \"fastapi[standard]\""
cmd /c "cd my-fastapi-app && uv run fastapi dev main.py"
```

#### لینوکس و مک‌اواس

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Initialize a project and add FastAPI with standard extras
uv init my-fastapi-app
cd my-fastapi-app
uv add "fastapi[standard]"
uv run fastapi dev main.py
```

### روش دوم: محیط مجازی استاندارد `venv` + `pip`

#### ویندوز (Command Prompt با `cmd /c`)

```bat
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\pip install --upgrade pip
cmd /c .venv\Scripts\pip install "fastapi[standard]"
cmd /c .venv\Scripts\uvicorn main:app --reload
```

#### لینوکس و مک‌اواس

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install "fastapi[standard]"
uvicorn main:app --reload
```

### آشنایی با بسته‌های اختیاری اکوسیستم

بسته به نیاز پروژه ممکن است به این بسته‌ها نیز نیاز پیدا کنید:
- `python-multipart`: فقط هنگام دریافت فرم‌های HTML (`Form(...)`) یا آپلود فایل (`UploadFile`) لازم است.
- `email-validator`: فقط برای استفاده از تایپ `EmailStr` در Pydantic لازم است.
- `pydantic-settings`: برای مدیریت تایپ‌شده تنظیمات و فایل `.env` با `BaseSettings` توصیه می‌شود.
- `pytest` + `httpx`: برای اجرای تست‌های خودکار با `TestClient` و `AsyncClient`.

> **نکته محیطی این دوره**: تمام فایل‌های `.py` قابل اجرا در فصل‌های ۰۰۱ تا ۰۰۶ فقط با هسته `fastapi`، `pydantic`، `starlette`، `uvicorn` و `httpx` اجرا می‌شوند و نیازی به نصب بسته‌های اختیاری اضافی ندارند.

---

## ۴. دستورات اجرا در محیط توسعه در برابر محیط تولید (Production)

| حالت | دستور | رفتار |
| :--- | :--- | :--- |
| **توسعه (`fastapi-cli`)** | `fastapi dev main.py` | بارگذاری خودکار فعال، اتصال به `127.0.0.1:8000` |
| **توسعه (`uvicorn`)** | `uvicorn main:app --reload --host 127.0.0.1 --port 8000` | آدرس دقیق ماژول:شیء، ری‌لود هنگام ذخیره فایل |
| **تولید (`fastapi-cli`)** | `fastapi run main.py --workers 4` | بدون ری‌لود، اتصال به `0.0.0.0:8000`، چند پردازشی |
| **تولید (`uvicorn`)** | `uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4` | اجرای مستقیم پشت Nginx/Envoy/ALB |

هرگز در محیط تولید گزینه `--reload` را فعال نکنید؛ ناظر فایل هم CPU مصرف می‌کند و هم با `--workers > 1` ناسازگار است.

---

## ۵. OpenAPI 3.1 و مستندات تعاملی خودکار

FastAPI تمامی دکوراتورهای مسیر، تایپ پارامترها، `response_model`، کدهای وضعیت و داک‌استرینگ‌ها را بررسی کرده و در اولین درخواست یک سند **OpenAPI 3.1** تولید و در `app.openapi_schema` کش می‌کند:

- `GET /openapi.json`: اسکیمای خام قابل خواندن توسط ماشین (مناسب تولید کلاینت TypeScript، ابزار Postman و API Gateway).
- `GET /docs`: رابط تعاملی Swagger UI برای تست مستقیم اندپوینت‌ها در مرورگر.
- `GET /redoc`: مستندات مرجع سه‌ستونه و خوانا.

در سرویس‌های حساس تولیدی که نمی‌خواهید فهرست API به‌صورت عمومی قابل کشف باشد، می‌توانید مستندات را با `FastAPI(docs_url=None, redoc_url=None, openapi_url=None)` غیرفعال کرده یا پشت VPN/احراز هویت قرار دهید.

---

## ۶. کاربردهای واقعی در صنعت

- **میکروسرویس‌های پرترافیک و BFF**: تجمیع هم‌زمان چندین درخواست HTTP/gRPC به سرویس‌های داخلی با `asyncio.gather`.
- **سرو مدل‌های ML / هوش مصنوعی و LLM Gateway**: استریم توکن‌ها با Server-Sent Events (SSE) و اعتبارسنجی دقیق قرارداد JSON استنتاج.
- **APIهای پلتفرمی سازمانی**: تولید خودکار SDK تایپ‌شده برای تیم‌های فرانت‌اند و موبایل مستقیماً از `/openapi.json`.
- **داشبوردهای بلادرنگ و ابزارهای همکاری**: اجرای هم‌زمان WebSocket و REST در یک اپلیکیشن ASGI.

---

## ۷. مثال‌های قابل اجرا

### مثال ۰۰۱: اولین برنامه FastAPI و بررسی OpenAPI
- **فایل**: [examples/001_hello_fastapi_and_openapi.py](./examples/001_hello_fastapi_and_openapi.py)
- **هدف**: ساخت یک سرویس FastAPI تایپ‌شده با مسیرهای `/` و `/health`، بررسی خروجی JSON، تحلیل مسیرهای `/openapi.json` و تأیید بارگذاری Swagger UI در `/docs`.
- **دایرکتوری کاری**: ریشه مخزن یا `094_FastAPI/001_Introduction_ASGI_and_Installation`
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\001_Introduction_ASGI_and_Installation\examples\001_hello_fastapi_and_openapi.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/001_Introduction_ASGI_and_Installation/examples/001_hello_fastapi_and_openapi.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_hello_fastapi_and_openapi:app --app-dir 094_FastAPI\001_Introduction_ASGI_and_Installation\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET / -> 200 {'service': 'fastapi-foundations', 'message': 'Welcome to FastAPI'}
  GET /health -> 200 {'status': 'ok'}
  GET /openapi.json -> 200 openapi: 3.1.0 paths: ['/', '/health']
  GET /docs -> 200 Swagger UI HTML loaded
  All Chapter 001 Example 001 checks passed.
  ```
- **محدودیت‌ها**: از `TestClient` درون‌حافظه‌ای استفاده می‌کند و تا زمانی که با `uvicorn` اجرا نشود پورت TCP باز نمی‌کند.

### مثال ۰۰۲: مقایسه ASGI خام با FastAPI
- **فایل**: [examples/002_asgi_raw_vs_fastapi.py](./examples/002_asgi_raw_vs_fastapi.py)
- **هدف**: پیاده‌سازی یک کوروتین خام ASGI 3.0 با `(scope, receive, send)`، تست مستقیم آن با `httpx.AsyncClient(transport=ASGITransport(...))` و مقایسه آن با نسخه معادل در FastAPI.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\001_Introduction_ASGI_and_Installation\examples\002_asgi_raw_vs_fastapi.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/001_Introduction_ASGI_and_Installation/examples/002_asgi_raw_vs_fastapi.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_asgi_raw_vs_fastapi:app --app-dir 094_FastAPI\001_Introduction_ASGI_and_Installation\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  Raw ASGI GET /ping -> 200 {'engine': 'raw-asgi', 'pong': True, 'path': '/ping'}
  Raw ASGI GET /unknown -> 404 {'detail': 'Not Found'}
  FastAPI  GET /ping -> 200 {'engine': 'fastapi', 'pong': True, 'path': '/ping'}
  FastAPI  GET /unknown -> 404 {'detail': 'Not Found'}
  All Chapter 001 Example 002 checks passed.
  ```
- **محدودیت‌ها**: اپلیکیشن ASGI خام برای سادگی فقط رویداد `http` را پردازش می‌کند و رویدادهای `lifespan` و `websocket` را نادیده می‌گیرد.

---

## ۸. اشتباهات رایج و تله‌ها

1. **مسدود کردن Event Loop داخل `async def`**: فراخوانی کدهای همگام مسدودکننده مانند `time.sleep()` یا `requests.get()` یا درایور دیتابیس همگام در یک اندپوینت `async def`، تمامی درخواست‌های هم‌زمان روی آن ورکر را قفل می‌کند. یا از کتابخانه‌های async (`httpx.AsyncClient`، `asyncio.sleep`) استفاده کنید یا اندپوینت را با `def` ساده تعریف کنید تا در Threadpool اجرا شود.
2. **نام‌گذاری فایل پروژه به نام `fastapi.py`**: ساخت فایلی با نام `fastapi.py` باعث سایه‌اندازی (Shadowing) روی پکیج نصب‌شده و خطای `ImportError: cannot import name 'FastAPI'` می‌شود.
3. **قرار ندادن `app` در سطح ماژول**: اگر `FastAPI()` فقط داخل `if __name__ == "__main__":` ساخته شود، دستور `uvicorn main:app` آن را پیدا نمی‌کند. همیشه `app = FastAPI(...)` (یا تابع `--factory`) را در سطح ماژول تعریف کنید.
4. **فرض آفلاین بودن Swagger UI**: به‌طور پیش‌فرض `/docs` فایل‌های CSS/JS خود را از CDN عمومی بارگذاری می‌کند؛ در شبکه‌های ایزوله باید فایل‌های استاتیک Swagger را به‌صورت محلی میزبانی کنید.

---

## ۹. تمرین‌های عملی

1. **گسترش فراداده و مسیر آماده‌باش**: مثال ۰۰۱ را کپی کنید و مسیر `/ready` را با خروجی `{"ready": True, "version": app.version}` اضافه کنید. همچنین فراداده‌های `contact` و `license_info` را در `FastAPI(...)` تنظیم کرده و وجود آن‌ها را در `/openapi.json` با `TestClient` بررسی کنید.
2. **افزودن مسیر به ASGI خام**: تابع `raw_asgi_app` در مثال ۰۰۲ را طوری توسعه دهید که برای `GET /headers` مقدار هدر `user-agent` را از `scope["headers"]` دیکد کرده و برگرداند تا تفاوت حجم کدنویسی با FastAPI را لمس کنید.
3. **غیرفعال‌سازی شرطی مستندات**: تابعی با نام `create_app(env: str) -> FastAPI` بنویسید که وقتی `env == "production"` است، مسیرهای `/docs`، `/redoc` و `/openapi.json` را غیرفعال کند و با `TestClient` دریافت کد `404` روی `/docs` را تست کنید.

---

[بعدی: فصل ۰۰۲ — مسیریابی، پارامترهای مسیر و کوئری ←](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_Persian.md)

</div>
