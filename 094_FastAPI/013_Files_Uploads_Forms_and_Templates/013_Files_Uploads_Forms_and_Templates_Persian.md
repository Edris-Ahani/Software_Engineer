<div dir="rtl">

# فصل ۰۱۳: فایل‌ها، آپلود، فرم‌ها و قالب‌های HTML

[English](./013_Files_Uploads_Forms_and_Templates_English.md) | [صفحه اصلی دوره](../README_Persian.md) | [فصل قبلی: ۰۱۲ - تست‌نویسی، پیکربندی و مشاهده‌پذیری](../012_Testing_Configuration_and_Observability/012_Testing_Configuration_and_Observability_Persian.md) | [فصل بعدی: ۰۱۴ - کارایی، کشینگ و استقرار در پروداکشن](../014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. نحوه مدیریت فرم‌های HTML (`Form`) و آپلودهای چندبخشی (`File` در برابر `UploadFile`) در FastAPI و علت نیاز به `python-multipart` را درک کنید.
2. آپلود باینری استریمی و ایمن از نظر حافظه را با `Request.stream()` بسازید که محدودیت حجم را بلافاصله با کد `413 Payload Too Large` اعمال کند.
3. در برابر آسیب‌پذیری‌های آپلود فایل دفاع کنید: جعل MIME (با بررسی Magic Bytes)، پیمایش مسیر (`../`)، نشت فایل‌های نیمه‌کاره و تداخل نام فایل‌ها.
4. فایل‌های قابل دانلود را به‌صورت ایمن با `FileResponse` سرو کنید و گزارش‌های CSV حجیم را با حافظه ثابت از طریق `StreamingResponse` و هدر `Content-Disposition: attachment` خروجی بگیرید.
5. فایل‌های ایستا (`StaticFiles`) را متصل کرده و صفحات HTML سمت سرور را با `Jinja2Templates` (از جمله الگوهای مدرن HTMX) رندر کنید.

---

## ۱. فرم‌های HTML و آپلودهای Multipart (`Form`، `File` و `UploadFile`)

هر زمان مرورگر یک `<input type="file">` یا `<form method="POST">` استاندارد را ارسال کند، بدنه درخواست به‌جای JSON با فرمت `application/x-www-form-urlencoded` یا `multipart/form-data` ارسال می‌شود.

برای تجزیه این فرمت‌ها، FastAPI به پکیج اختیاری `python-multipart` نیاز دارد:

```powershell
cmd /c py -3.12 -m pip install python-multipart
```

> **نکته:** در مثال‌های قابل اجرای این فصل (`examples/001_*.py` و `examples/002_*.py`)، برای اجرای مستقل بدون نیاز به `python-multipart` از استریمینگ خام ASGI (`request.stream()`)، `FileResponse` و `StreamingResponse` استفاده کرده‌ایم—الگوهایی که در سرویس‌های آپلود پرترافیک نیز ترجیح داده می‌شوند.

### ۱.۱ مقایسه `File(bytes)` و `UploadFile`

| ویژگی | `file: bytes = File(...)` | `file: UploadFile = File(...)` |
| :--- | :--- | :--- |
| **مصرف حافظه** | کل فایل را فوراً در RAM بارگذاری می‌کند | از `SpooledTemporaryFile` استفاده می‌کند (تا حدود ۱ مگابایت در RAM و سپس روی دیسک) |
| **فراداده (Metadata)** | فقط بایت‌های خام | شامل `.filename`، `.content_type`، `.size` و `.headers` |
| **رابط ناهم‌زمان** | ندارد | `await file.read(chunk_size)`، `await file.seek(0)` و `await file.close()` |
| **کاربرد مناسب** | فایل‌های بسیار کوچک (مثلاً زیر ۶۴ کیلوبایت) | آپلودهای عمومی چندبخشی (Multipart) |

```python
# Requires: pip install python-multipart
from typing import Annotated
from fastapi import FastAPI, File, Form, UploadFile

app = FastAPI()


@app.post("/api/v1/documents")
async def upload_document(
    title: Annotated[str, Form(min_length=2, max_length=120)],
    document: Annotated[UploadFile, File(...)],
) -> dict[str, str | int]:
    total = 0
    while chunk := await document.read(64 * 1024):
        total += len(chunk)
    await document.close()
    return {
        "title": title,
        "original_filename": document.filename or "unknown",
        "size_bytes": total,
    }
```

> **قانون مهم:** نمی‌توانید هم‌زمان فیلدهای `Form(...)` و یک بدنه JSON (`BaseModel`) را در یک اندپوینت ترکیب کنید، زیرا هر درخواست HTTP فقط یک هدر `Content-Type` دارد. اگر کنار فایل به داده ساختاریافته نیاز دارید، یا JSON را در یک فیلد رشته‌ای فرم بفرستید و با `Model.model_validate_json(raw)` اعتبارسنجی کنید، یا از آپلود دومرحله‌ای (ثبت متادیتا + آپلود باینری یا Presigned URL) استفاده نمایید.

---

## ۲. آپلود باینری استریمی ایمن برای پروداکشن (`Request.stream()`)

حتی `UploadFile` پیش از ورود به کد روت شما، بدنه multipart را روی دیسک موقت سرور بافر می‌کند؛ بنابراین اگر Reverse Proxy مقدار `client_max_body_size` را محدود نکرده باشد، مهاجم می‌تواند دیسک سرور را پر کند.

در اندپوینت‌های آپلود باینری خام (`Content-Type: application/octet-stream`)، متد `request.stream()` اجازه می‌دهد تکه‌های داده را مستقیم از کانال ASGI بخوانید و به‌محض عبور از سقف مجاز، **درجا درخواست را قطع کنید**:

```python
total_bytes = 0
async for chunk in request.stream():
    total_bytes += len(chunk)
    if total_bytes > max_upload_bytes:
        raise HTTPException(status_code=413, detail="Payload too large")
```

### ۲.۱ چهار کنترل امنیتی اجباری برای هر سیستم آپلود فایل

1. **اعمال سقف حجم در هر دو لایه پراکسی و اپلیکیشن:** هم در Nginx (`client_max_body_size 10m;`) و هم درون حلقه استریم (`413 Payload Too Large`) مجموع بایت‌ها را کنترل کنید.
2. **هرگز به `Content-Type` یا پسوند فایل اعتماد نکنید:** مهاجم به‌سادگی یک فایل اجرایی ELF یا اسکریپت مخرب را با نام `photo.png` و هدر `image/png` ارسال می‌کند. همیشه **Magic Bytes** ابتدای فایل را بررسی کنید (مثلاً `\x89PNG\r\n\x1a\n` برای PNG، `%PDF-` برای PDF و `\xff\xd8\xff` برای JPEG).
3. **هرگز نام فایل ارسالی کاربر را به‌عنوان مسیر ذخیره‌سازی نپذیرید:** نامی مانند `../../etc/cron.d/pwn` می‌تواند از پوشه آپلود خارج شود یا فایل‌های سیستم را بازنویسی کند. همیشه نام فایل را سمت سرور با `uuid4().hex` و پسوند مجاز بسازید و نام اصلی کاربر را فقط در پایگاه داده نگه دارید.
4. **نوشتن اتمی و پاک‌سازی در زمان خطا:** ابتدا داده را در فایل موقت `.part_<uuid>` بنویسید و تنها پس از موفقیت تمام بررسی‌ها با `temp_path.replace(final_path)` منتقل کنید. در بلوک `except` فایل موقت را حذف کنید تا آپلودهای ناموفق دیسک را پر نکنند.

> **نکته مقیاس‌پذیری برای فایل‌های حجیم (بالای ۵۰ مگابایت):** در محیط‌های ابری (AWS S3، GCS، MinIO)، فایل‌های چندگیگابایتی را از پردازش‌های پایتون عبور ندهید. FastAPI فقط احراز هویت و اعتبارسنجی متادیتا را انجام دهد و یک **Presigned Upload URL** کوتاه‌عمر برگرداند تا کلاینت مستقیم به Object Storage آپلود کند.

---

## ۳. دانلود ایمن فایل‌ها و خروجی CSV با حافظه ثابت

### ۳.۱ جلوگیری از پیمایش مسیر (Path Traversal) در `FileResponse`

`FileResponse` فایل‌ها را به‌صورت استریمی و ناهم‌زمان از دیسک می‌خواند و هدرهای `Content-Length`، `Last-Modified` و `ETag` را خودکار تنظیم می‌کند. اما پذیرش مستقیم پارامتر `{file_path:path}` بدون بررسی، آسیب‌پذیری کلاسیک **Path Traversal** (`GET /files/..%2F..%2F.env`) ایجاد می‌کند.

همیشه هم ریشه مجاز و هم مسیر درخواستی را با `.resolve()` نرمال‌سازی کرده و سپس با `Path.is_relative_to()` (پایتون ۳.۹ به بالا) قرار گرفتن داخل سندباکس را بررسی کنید:

```python
root = base_dir.resolve()
candidate = (root / requested_path).resolve()

if not candidate.is_relative_to(root) or candidate == root:
    raise HTTPException(status_code=403, detail="Path traversal attempt blocked.")
```

### ۳.۲ خروجی استریمی گزارش‌های بزرگ (`StreamingResponse`)

هرگز یک فایل CSV با ۵۰۰ هزار ردیف را کامل در حافظه نسازید (`"\n".join(rows)`). به‌جای آن، هر ردیف را در یک `io.StringIO()` قابل استفاده مجدد بنویسید، با `yield` بفرستید، بافر را خالی کنید و ژنراتور را به `StreamingResponse` بدهید:

- مقدار `media_type="text/csv; charset=utf-8"` را تنظیم کنید.
- هدر `Content-Disposition: attachment; filename="orders_report.csv"` را بگذارید تا مرورگر پنجره دانلود باز کند.
- هدر `X-Content-Type-Options: nosniff` را بیفزایید تا مرورگر محتوای دانلودی را به‌اشتباه به عنوان HTML/JS تفسیر نکند.

---

## ۴. فایل‌های ایستا (`StaticFiles`) و قالب‌های سمت سرور (`Jinja2Templates`)

هرچند شهرت اصلی FastAPI در ساخت APIهای JSON است، Starlette پشتیبانی درجه‌یک از فایل‌های استاتیک و رندر HTML ارائه می‌دهد که برای پنل‌های ادمین داخلی و اپلیکیشن‌های **FastAPI + HTMX** بسیار پرکاربرد است.

### ۴.۱ اتصال فایل‌های ایستا

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
```

> **نکته پروداکشن:** در ترافیک بالا، سرو کردن پوشه `/static` را به Nginx، Cloudflare یا CDN بسپارید تا کارگرهای پایتون درگیر فایل‌های CSS و تصویر نشوند.

### ۴.۲ رندر HTML با `Jinja2Templates`

پس از نصب `jinja2` (`pip install jinja2`)، فایل‌های قالب را در پوشه `templates/` بگذارید و `TemplateResponse` برگردانید:

```python
# Requires: pip install jinja2
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

app = FastAPI()
templates = Jinja2Templates(directory="templates")


@app.get("/dashboard", response_class=HTMLResponse)
def render_dashboard(request: Request) -> HTMLResponse:
    # Modern Starlette/FastAPI signature: request first, then template name and context
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"title": "Operations Dashboard", "active_jobs": 12},
    )
```

موتور Jinja2 به‌طور پیش‌فرض متغیرها (`{{ user_input }}`) را HTML-escape می‌کند تا از حملات XSS جلوگیری شود. هرگز فیلتر `| safe` را روی ورودی‌های غیرقابل اعتماد کاربر اعمال نکنید.

---

## ۵. مثال‌های قابل اجرا

هر دو مثال را از ریشه مخزن (`c:\Users\Edris\MyProjects\Software_Engineer`) اجرا کنید. هر اسکریپت از `tempfile.TemporaryDirectory` استفاده می‌کند و پس از اتمام، فایل‌های موقت خود را پاک می‌نماید.

### مثال ۰۰۱: آپلود باینری استریمی ایمن با سقف حجم و اعتبارسنجی Magic Bytes

- **فایل:** [`examples/001_streaming_binary_upload_with_limits.py`](./examples/001_streaming_binary_upload_with_limits.py)
- **هدف:** استریم مستقیم ورودی با `request.stream()`، اعمال `max_upload_bytes` (`413`)، تشخیص امضای واقعی PNG و متن UTF-8 (رد باینری جعلی ELF با کد `415`)، خنثی‌سازی هدر مخرب `../../etc/passwd.png` با نام‌گذاری UUID و پاک‌سازی فایل‌های موقت `.part_` هنگام خطا.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\013_Files_Uploads_Forms_and_Templates\examples\001_streaming_binary_upload_with_limits.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 001_streaming_binary_upload_with_limits verified 201, 415, 413, and path safety.
  ```
- **محدودیت‌ها:** به‌جای `multipart/form-data` از استریم باینری خام استفاده می‌کند تا بدون هیچ وابستگی اضافه‌ای فراتر از FastAPI/Starlette قابل اجرا باشد.

### مثال ۰۰۲: دانلود ایمن با `FileResponse` و خروجی استریمی CSV

- **فایل:** [`examples/002_safe_file_download_and_csv_export.py`](./examples/002_safe_file_download_and_csv_export.py)
- **هدف:** سرو فایل از پوشه ایزوله با `FileResponse`، مسدودسازی تلاش پیمایش مسیر کدگذاری‌شده (`..%2Fsecret.txt` با پاسخ `403`)، بازگرداندن `404` برای فایل ناموجود و تولید خروجی CSV استریمی با `StreamingResponse` و هدر `Content-Disposition: attachment`.
- **دستور اجرا:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\013_Files_Uploads_Forms_and_Templates\examples\002_safe_file_download_and_csv_export.py
  ```
- **خروجی مورد انتظار:**
  ```text
  [PASS] 002_safe_file_download_and_csv_export verified FileResponse, traversal block, and CSV stream.
  ```
- **محدودیت‌ها:** داده‌های نمونه درون‌حافظه‌ای را خروجی می‌دهد؛ در محیط تولید ردیف‌ها را از کرسر پایگاه داده (مانند `yield_per(1000)` در SQLAlchemy) استریم کنید.

---

## ۶. اشتباهات رایج و دام‌های پروداکشن

1. **فراخوانی `await file.read()` بدون محدودیت اندازه روی آپلود کاربران:** یک آپلود ۲ گیگابایتی بلافاصله باعث کشته شدن کانتینر با خطای OOM می‌شود. همیشه قطعه‌به‌قطعه (مثلاً `64 KiB`) بخوانید و جمع بایت‌ها را کنترل کنید.
2. **اعتماد به `file.content_type` یا پسوند `Path(file.filename).suffix`:** هر دو کاملاً در کنترل مهاجم هستند؛ همیشه محتوای واقعی بایت‌های فایل را بررسی نمایید.
3. **استفاده از `str.startswith()` برای جلوگیری از Path Traversal:** اگر `root` برابر `/var/uploads` باشد، مسیر `/var/uploads_secret/key.txt` نیز شرط `startswith` را پاس می‌کند! همیشه از `Path.resolve().is_relative_to(root)` استفاده کنید.
4. **نادیده گرفتن تزریق فرمول CSV (CSV Formula Injection):** اگر کاربری نام خود را `=CMD|' /C calc'!A0` ثبت کند، هنگام باز کردن فایل CSV در Excel ممکن است فرمول اجرا شود. پیش از مقادیر غیرقابل اعتمادی که با `=`، `+`، `-` یا `@` شروع می‌شوند، یک علامت نقل‌قول تکی (`'`) قرار دهید.
5. **سرو کردن فایل‌های HTML/SVG آپلودی روی دامنه اصلی API:** یک فایل `.svg` حاوی تگ `<script>` در صورت نمایش inline روی دامنه اصلی باعث Stored XSS می‌شود! فایل‌های کاربری را از دامنه سندباکس جداگانه یا با `Content-Disposition: attachment` و `X-Content-Type-Options: nosniff` سرو کنید.

---

## ۷. تمرین‌های عملی

1. **افزودن امضای JPEG و PDF:** تابع `detect_allowed_file_type` در مثال ۰۰۱ را طوری گسترش دهید که Magic Bytes فرمت‌های JPEG (`\xff\xd8\xff`) و PDF (`%PDF-`) را با پسوندهای `.jpg` و `.pdf` بپذیرد.
2. **حذف تکرار با SHA-256:** مثال ۰۰۱ را طوری اصلاح کنید که اگر فایلی با همان هش `sha256` قبلاً ذخیره شده باشد، فایل موقت حذف شده و پاسخ `200 OK` با نام فایل موجود برگردانده شود.
3. **پاک‌سازی فرمول در CSV:** تابع کمکی `sanitize_csv_cell(value: str) -> str` را به مثال ۰۰۲ اضافه کنید تا کاراکترهای آغازین `=`، `+`، `-`، `@`، `\t` و `\r` خنثی شوند و آن را در `run_self_test()` با assert تست کنید.
4. **اندپوینت Multipart همراه با متادیتای JSON (مفهومی / با نصب `python-multipart`):** اندپوینتی طراحی کنید که `metadata_json: Annotated[str, Form()]` و `attachment: UploadFile` بگیرد، متادیتا را با یک مدل Pydantic اعتبارسنجی کند و در صورت JSON نامعتبر کد `422` برگرداند.

---

[فصل بعدی: ۰۱۴ - کارایی، کشینگ و استقرار در پروداکشن <-](../014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_Persian.md)

</div>
