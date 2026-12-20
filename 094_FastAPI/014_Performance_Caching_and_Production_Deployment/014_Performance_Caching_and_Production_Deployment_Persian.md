<div dir="rtl">

# فصل ۰۱۴: کارایی (Performance)، کشینگ (Caching) و استقرار در پروداکشن

[English](./014_Performance_Caching_and_Production_Deployment_English.md) | [صفحه اصلی دوره](../README_Persian.md) | [فصل قبلی: ۰۱۳ - فایل‌ها، آپلود، فرم‌ها و قالب‌ها](../013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_Persian.md) | [فصل بعدی: ۰۱۵ - پروژه جامع: API مدیریت وظایف](../015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. مهم‌ترین گلوگاه‌های کارایی در FastAPI را شناسایی و برطرف کنید: مسدود شدن Event Loop، کوئری‌های N+1، اسکن‌های کند `OFFSET` و ارسال تکراری پاسخ‌های حجیم.
2. کشینگ شرطی HTTP را با `Cache-Control`، `ETag` و `If-None-Match` (`304 Not Modified`) و همچنین صفحه‌بندی مبتنی بر کرسر (Keyset / Cursor Pagination) پیاده‌سازی کنید.
3. یک میان‌افزار خالص ASGI برای محدودسازی نرخ درخواست (Token-Bucket Rate Limiter) با هدرهای استاندارد `X-RateLimit-*` و `Retry-After` (`429 Too Many Requests`) بنویسید.
4. تعداد کارگرهای Uvicorn و Gunicorn را اصولی محاسبه کنید، `--proxy-headers` را ایمن تنظیم کنید، یک `Dockerfile` چندمرحله‌ای غیرروت (Non-Root) بنویسید و FastAPI را پشت Reverse Proxy قدرتمند Nginx مستقر نمایید.

---

## ۱. مبانی کارایی در FastAPI

FastAPI (بر پایه Starlette و موتور Rust در Pydantic v2) ذاتاً جزو سریع‌ترین فریم‌ورک‌های وب پایتون است. هر زمان یک سرویس FastAPI در پروداکشن کند می‌شود، ریشه مشکل معمولاً یکی از این پنج مورد است:

1. **مسدود کردن Event Loop ناهم‌زمان:** فراخوانی عملیات I/O هم‌زمان (`requests.get()`، `time.sleep()` یا درایورهای هم‌زمان پایگاه داده) درون یک روت `async def` تمام درخواست‌های هم‌زمان روی آن کارگر را متوقف می‌کند. یا از کتابخانه‌های async واقعی استفاده کنید (`httpx.AsyncClient`) یا روت را به‌صورت `def` عادی تعریف کنید تا FastAPI آن را در استخر نخ‌های AnyIO اجرا نماید.
2. **کوئری‌های N+1 و نبود ایندکس پایگاه داده:** همیشه برای روابط مجموعه از `selectinload()` یا `joinedload()` در SQLAlchemy استفاده کنید و ستون‌های پرکاربرد در `WHERE` و `ORDER BY` را ایندکس نمایید.
3. **صفحه‌بندی عمیق با `OFFSET`:** دستور `SELECT ... OFFSET 100000 LIMIT 20` پایگاه داده را مجبور به اسکن و دور ریختن ۱۰۰ هزار ردیف می‌کند (`O(N)`).
4. **سریال‌سازی و ارسال تکراری پاسخ‌های بدون تغییر:** ارسال مکرر JSONهای ۲۰۰ کیلوبایتی به‌جای بازگرداندن `304 Not Modified` یا فشرده‌سازی با `GZipMiddleware` / Nginx.
5. **کندی سریال‌سازی JSON در پاسخ‌های بزرگ:** نصب `orjson` و تنظیم `default_response_class=ORJSONResponse` سرعت سریال‌سازی پاسخ‌های بزرگ را به‌شدت افزایش می‌دهد.

---

## ۲. کشینگ HTTP (`ETag`، `If-None-Match` و `Cache-Control`)

پیش از افزودن Redis، از سازوکار استاندارد کشینگ HTTP که در مرورگرها، کلاینت‌های موبایل و CDNها (Cloudflare، CloudFront، Fastly) تعبیه شده است بهره ببرید:

- **`Cache-Control: public, max-age=60, stale-while-revalidate=30`** به کش‌های میانی و مرورگر اجازه می‌دهد تا ۶۰ ثانیه پاسخ را بدون تماس مجدد با API استفاده کنند.
- **`ETag` و `If-None-Match`:** سرور یک اثرانگشت (هش) کوتاه از بدنه پاسخ (مانند `"9f3a1c..."`) تولید کرده و در هدر `ETag` می‌فرستد. در درخواست بعدی، کلاینت هدر `If-None-Match: "9f3a1c..."` را ارسال می‌کند. اگر منبع تغییر نکرده باشد، سرور بلافاصله **`304 Not Modified`** با **بدنه خالی** برمی‌گرداند و در پهنای باند و CPU صرفه‌جویی می‌شود.
- **ETag قوی در برابر ضعیف (Strong vs. Weak):** برچسب قوی (`"abc"`) تطابق بایت‌به‌بایت و برچسب ضعیف (`W/"abc"`) تطابق معنایی را نشان می‌دهد (معمولاً پس از فشرده‌سازی در پراکسی). طبق RFC 9110 مقایسه `If-None-Match` از نوع ضعیف است؛ بنابراین پیشوند `W/` را هنگام مقایسه حذف کنید.

برای محاسبات سنگین مشترک بین کاربران، کشینگ HTTP را با الگوی **Cache-Aside روی Redis** ترکیب کنید (بررسی Redis -> در صورت نبود، کوئری از DB -> ذخیره در Redis با TTL و Jitter برای جلوگیری از Cache Stampede).

---

## ۳. صفحه‌بندی کرسری (Cursor / Keyset) در برابر صفحه‌بندی `OFFSET`

| روش صفحه‌بندی | الگوی SQL | پیچیدگی در صفحه ۵۰۰۰ | جابه‌جایی ردیف هنگام درج هم‌زمان؟ |
| :--- | :--- | :--- | :--- |
| **Offset (`?page=5000&limit=20`)** | `ORDER BY id LIMIT 20 OFFSET 99980` | `O(N)` — اسکن و دور ریختن ۹۹٬۹۸۰ ردیف | **بله** — ردیف‌ها تکراری یا جاافتاده می‌شوند |
| **Cursor / Keyset (`?cursor=eyJ...&limit=20`)** | `WHERE id > :last_id ORDER BY id LIMIT 21` | `O(log N)` — جستجوی مستقیم روی ایندکس B-tree | **خیر** — نقطه مرجع پایدار |

به ترفند `LIMIT 21` (`limit + 1`) توجه کنید: خواندن یک ردیف اضافه مشخص می‌کند که آیا صفحه بعدی وجود دارد (`has_more`) یا خیر، بدون آنکه نیاز به اجرای کوئری سنگین `SELECT COUNT(*)` باشد! کرسر را به‌صورت رشته base64url غیرشفاف (Opaque) کدگذاری کنید تا کلاینت‌ها به ساختار داخلی آن وابسته نشوند.

---

## ۴. محدودسازی نرخ درخواست (Rate Limiting) با میان‌افزار خالص ASGI

محدودسازی نرخ، API شما را در برابر سوءاستفاده، حملات حدس رمز و کاربران پرمصرف (Noisy Neighbors) محافظت می‌کند.

### ۴.۱ مقایسه الگوریتم‌ها

- **پنجره ثابت (Fixed Window):** شمارش درخواست در بازه دقیقه‌ای. ساده است اما در مرز دو پنجره (ثانیه ۵۹ و ثانیه ۶۱) اجازه جهش دو برابری می‌دهد.
- **سطل توکن (Token Bucket — پیاده‌سازی‌شده در مثال ۰۰۲):** هر کلاینت سطلی با ظرفیت $C$ دارد که به‌صورت پیوسته با نرخ $R$ توکن در ثانیه پر می‌شود. اجازه جهش کوتاه کنترل‌شده تا $C$ را می‌دهد و در عین حال میانگین بلندمدت $R$ را حفظ می‌کند.
- **پنجره لغزان (Sliding Window):** دقیق‌ترین کنترل در مرزها؛ در سیستم‌های توزیع‌شده معمولاً با اسکریپت Lua در Redis پیاده‌سازی می‌شود تا تمام کارگرها و پادها به یک شمارنده مشترک متصل باشند.

### ۴.۲ هدرهای استاندارد Rate Limit

در پاسخ‌های مجاز و همچنین هنگام رد درخواست با کد `429 Too Many Requests`، هدرهای زیر را ارسال کنید تا کلاینت‌ها به‌صورت هوشمند صبر کنند:

- `X-RateLimit-Limit`: سقف کل سطل یا پنجره
- `X-RateLimit-Remaining`: تعداد توکن‌های باقی‌مانده در این لحظه
- `X-RateLimit-Reset`: زمان (به ثانیه) تا پر شدن مجدد سطل
- `Retry-After`: حداقل ثانیه‌ای که کلاینت باید پیش از تلاش مجدد صبر کند (الزامی در پاسخ `429`)

> **چرا میان‌افزار خالص ASGI؟** کلاس `BaseHTTPMiddleware` در Starlette سربار اضافه ایجاد می‌کند و می‌تواند پاسخ‌های استریمی را بافر کند. نوشتن کلاس خالص ASGI (`async def __call__(self, scope, receive, send)`) هدرها را مستقیماً در پیام `http.response.start` تزریق می‌کند و هیچ اختلالی در SSE یا WebSocket ایجاد نمی‌نماید.

---

## ۵. معماری استقرار در محیط پروداکشن

### ۵.۱ کارگرهای Uvicorn در برابر Gunicorn + UvicornWorker

هرگز گزینه `--reload` را در پروداکشن فعال نکنید. یکی از دو مدل استاندارد زیر را انتخاب نمایید:

1. **کانتینر و Kubernetes (توصیه‌شده):** اجرای **۱ پردازش Uvicorn در هر کانتینر** (یا `--workers 2` در پادهای بزرگ‌تر) و مقیاس‌دهی افقی با Replicaها و HPA در Kubernetes. خود کانتینر نظارت بر پردازش، Health Check و ری‌استارت تمیز را برعهده می‌گیرد.
   ```bash
   uvicorn app.main:app \
     --host 0.0.0.0 \
     --port 8000 \
     --workers 4 \
     --proxy-headers \
     --forwarded-allow-ips="10.0.0.0/8,172.16.0.0/12" \
     --timeout-keep-alive 30
   ```
2. **سرور مجازی (VM) یا Bare Metal:** استفاده از Gunicorn به‌عنوان مدیر پردازش با کلاس `UvicornWorker`:
   ```bash
   gunicorn app.main:app \
     --worker-class uvicorn.workers.UvicornWorker \
     --workers 5 \
     --bind 0.0.0.0:8000 \
     --graceful-timeout 30 \
     --keep-alive 5
   ```

**فرمول تخمین تعداد کارگرها:**
- نقطه شروع روی یک VM اختصاصی: `workers = (2 * CPU_CORES) + 1` برای بارهای ترکیبی I/O، سپس تست بار واقعی (با Locust یا k6) با پایش مصرف RAM و سقف اتصالات پایگاه داده (`workers * pool_size <= DB max_connections`).
- **همیشه `--proxy-headers` را فعال و `--forwarded-allow-ips` را محدود کنید** به رنج IP پراکسی یا Load Balancer مورد اعتماد خود—هرگز `--forwarded-allow-ips="*"` را مستقیم به اینترنت باز نگذارید، وگرنه مهاجم با جعل `X-Forwarded-For` محدودیت IP را دور می‌زند!

### ۵.۲ فایل `Dockerfile` چندمرحله‌ای و غیرروت (Non-Root) برای پروداکشن

```dockerfile
# syntax=docker/dockerfile:1

# --- Stage 1: Build virtual environment with compiled wheels ---
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# --- Stage 2: Minimal non-root runtime image ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Create dedicated unprivileged user
RUN groupadd --system appgroup && useradd --system --gid appgroup --home /app appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appgroup ./app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=10.0.0.0/8,172.16.0.0/12"]
```

### ۵.۳ پیکربندی Reverse Proxy با Nginx در پروداکشن

Nginx (یا Envoy/ALB/Cloudflare) را جلوی Uvicorn قرار دهید تا خاتمه TLS، پشتیبانی HTTP/2، کش فایل‌های استاتیک، بافر کلاینت‌های کند و سقف حجم آپلود را مدیریت کند:

```nginx
upstream fastapi_backend {
    server 127.0.0.1:8000;
    keepalive 32;
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    ssl_certificate     /etc/letsencrypt/live/api.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.example.com/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    # Reject oversized bodies before they reach Python workers
    client_max_body_size 10m;

    # Security headers
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;

    location / {
        proxy_pass http://fastapi_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }

    # Dedicated location for Server-Sent Events / WebSockets (disable buffering)
    location /api/v1/stream/ {
        proxy_pass http://fastapi_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 3600s;
    }
}
```

---

## ۶. مثال‌های قابل اجرا

هر دو مثال را از ریشه مخزن (`c:\Users\Edris\MyProjects\Software_Engineer`) اجرا کنید.

### مثال ۰۰۱: کشینگ شرطی `ETag` و صفحه‌بندی کرسری (Cursor Pagination)

- **فایل:** [`examples/001_etag_caching_and_cursor_pagination.py`](./examples/001_etag_caching_and_cursor_pagination.py)
- **هدف:** محاسبه قطعی هدر `ETag`، پاسخ `304 Not Modified` در برابر `If-None-Match` (هم برچسب قوی و هم ضعیف)، تنظیم `Cache-Control` و پیمایش کامل ۲۵ رکورد در ۳ صفحه با کرسرهای base64url بدون `COUNT(*)` یا تکرار.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\014_Performance_Caching_and_Production_Deployment\examples\001_etag_caching_and_cursor_pagination.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 001_etag_caching_and_cursor_pagination verified 200/304 ETag and 3-page cursor walk.
  ```
- **محدودیت‌ها:** از لیست درون‌حافظه‌ای استفاده می‌کند؛ در پایگاه‌های داده SQL باید شرط `WHERE id > :last_id ORDER BY id ASC LIMIT :limit_plus_one` را با ایندکس مناسب اجرا کنید.

### مثال ۰۰۲: میان‌افزار خالص ASGI محدودسازی نرخ (Token-Bucket Rate Limiter)

- **فایل:** [`examples/002_in_memory_rate_limiter_middleware.py`](./examples/002_in_memory_rate_limiter_middleware.py)
- **هدف:** پیاده‌سازی میان‌افزار خالص ASGI بدون وابستگی اضافه برای محدودسازی هر کلاینت (`X-API-Key` یا IP)، افزودن هدرهای `X-RateLimit-Limit`، `X-RateLimit-Remaining`، `X-RateLimit-Reset` و بازگرداندن `429 Too Many Requests` به همراه `Retry-After`، با استثنا کردن مسیر `/health/live` و استفاده از ساعت تزریق‌پذیر برای تست قطعی.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\014_Performance_Caching_and_Production_Deployment\examples\002_in_memory_rate_limiter_middleware.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 002_in_memory_rate_limiter_middleware verified burst, 429, Retry-After, and refill.
  ```
- **محدودیت‌ها:** وضعیت سطل‌ها در حافظه یک پردازش ذخیره می‌شود؛ در کلاسترهای چندکارگری باید وضعیت را با TTL و اسکریپت اتمی Lua به Redis منتقل کنید.

---

## ۷. اشتباهات رایج و دام‌های پروداکشن

1. **اجرای Uvicorn با `--reload` در پروداکشن:** ناظر فایل CPU را هدر می‌دهد، خاموش شدن ایمن را مختل می‌کند و با حالت چندکارگری ناسازگار است.
2. **تنظیم بیش‌ازحد استخر اتصال SQLAlchemy در معماری چندکارگری:** ۸ کارگر ضرب‌در (`pool_size=20` + `max_overflow=20`) برابر ۳۲۰ اتصال به ازای هر کانتینر می‌شود! با ۵ کانتینر، PostgreSQL بلافاصله اتصالات جدید را رد می‌کند. استخر را متناسب با تعداد کارگرها کوچک کنید یا از PgBouncer بهره ببرید.
3. **قرار دادن `--forwarded-allow-ips="*"` روی سرور عمومی:** مهاجم می‌تواند روی هر درخواست هدر `X-Forwarded-For` جعلی بفرستد و Rate Limiter مبتنی بر IP را به‌کلی دور بزند.
4. **اجرای کانتینر با کاربر `root`:** در صورت وجود آسیب‌پذیری در کتابخانه‌ها، دسترسی root سطح نفوذ را بسیار خطرناک‌تر می‌کند؛ همیشه با `USER` غیرروت اجرا کنید.
5. **فراموش کردن `proxy_buffering off;` در Nginx برای مسیرهای SSE:** Nginx تکه‌های کوچک SSE را تا پر شدن بافر (۴ تا ۸ کیلوبایت) نگه می‌دارد و باعث می‌شود رویدادهای زنده دقیقهها نمایش داده نشوند.
6. **استفاده از کش یا Rate Limiter درون‌حافظه‌ای با چند کارگر بدون آگاهی از تفکیک حافظه:** با ۴ کارگر Gunicorn، محدودیت ۱۰ درخواست در دقیقه عملاً حدود ۴۰ درخواست خواهد شد مگر اینکه از Redis استفاده کنید.

---

## ۸. تمرین‌های عملی

1. **کرسر ترکیبی (Composite Cursor):** مثال ۰۰۱ را طوری اصلاح کنید که مقالات بر اساس `(created_at DESC, id DESC)` مرتب شوند و هر دو فیلد در کرسر ذخیره گردند تا زمان‌های برابر باعث جا افتادن رکورد نشوند.
2. **ابطال کش `ETag` پس از `PATCH`:** یک مسیر `PATCH /api/v1/articles/{article_id}` به مثال ۰۰۱ اضافه کنید که `version` را افزایش دهد و با assert تأیید کنید که پس از ویرایش، `ETag` قبلی به‌جای `304` پاسخ `200 OK` با `ETag` جدید برمی‌گرداند.
3. **حذف LRU برای Rate Limiter درون‌حافظه‌ای:** به `TokenBucketRateLimitMiddleware` در مثال ۰۰۲ یک سقف `max_clients` (مثلاً ۱۰٬۰۰۰) اضافه کنید تا سطل‌های قدیمی پاک شوند و در حملات DDoS با IPهای تصادفی حافظه پر نشود.
4. **محاسبه استخر اتصال پایگاه داده:** فرض کنید PostgreSQL حداکثر `max_connections = 200` دارد (۲۰ اتصال رزرو ادمین و مهاجرت) و شما ۳ پاد Kubernetes هرکدام با ۲ کارگر Uvicorn دارید. بیشینه مقدار ایمن `pool_size + max_overflow` برای هر موتور SQLAlchemy چقدر است؟

---

[فصل بعدی: ۰۱۵ - پروژه جامع: API مدیریت وظایف <-](../015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_Persian.md)

</div>
