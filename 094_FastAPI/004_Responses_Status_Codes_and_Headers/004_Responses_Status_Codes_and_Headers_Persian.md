<div dir="rtl">

# فصل ۰۰۴: پاسخ‌ها، کدهای وضعیت، هدرها، کوکی‌ها و استریم داده

[English](./004_Responses_Status_Codes_and_Headers_English.md) | [فهرست دوره](../README_Persian.md) | [→ قبلی: فصل ۰۰۳](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_Persian.md) | [بعدی: فصل ۰۰۵ — مدیریت خطا و سفارشی‌سازی اعتبارسنجی ←](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_Persian.md)

---

## ۱. مدل پاسخ (`response_model`) به عنوان مرز امنیتی

هرگز اشیای خام دیتابیس را بدون فیلتر به کلاینت برنگردانید. پارامتر `response_model` در FastAPI به‌صورت هم‌زمان سه نقش کلیدی ایفا می‌کند:

1. **فیلتر کردن داده (مرز امنیتی)**: حتی اگر اندپوینت شما یک شیء `UserInDB` شامل `hashed_password` یا فیلدهای داخلی را برگرداند، تنظیم `response_model=UserPublic` تضمین می‌کند که FastAPI پیش از ارسال پاسخ، تمام فیلدهای اعلام‌نشده را حذف می‌کند.
2. **اعتبارسنجی خروجی**: از شکستن ناخواسته قرارداد API جلوگیری کرده و باگ‌ها را در مرحله تست با `ResponseValidationError` آشکار می‌سازد.
3. **مستندسازی OpenAPI**: اسکیمای دقیق پاسخ‌های `200`/`201` را در `/openapi.json` تولید می‌کند.

### تفاوت `response_model` با نوع بازگشتی تابع (`->`)

- وقتی شیء داخلی دقیقاً هم‌نوع خروجی عمومی است، نوشتن `def get_user() -> UserPublic:` کافی است.
- وقتی شیء داخلی فیلدهای اضافه‌ای دارد که باید حذف شوند (برگرداندن `UserInDB` در حالی که خروجی عمومی `UserPublic` است)، صریحاً `response_model=UserPublic` را در دکوراتور تنظیم کنید تا هم تحلیل‌گرهای استاتیک (`mypy`/`pyright`) و هم FastAPI بدون خطا کار کنند.

### کنترل جزئیات سریال‌سازی خروجی

- `response_model_exclude_unset=True`: فیلدهایی که هنگام ساخت مدل مقداردهی نشده‌اند را حذف می‌کند (عالی برای پاسخ‌های تنظیمات و Feature Flag).
- `response_model_exclude_none=True`: تمام فیلدهای دارای مقدار `None` را حذف می‌کند.
- `response_model_by_alias=True` (پیش‌فرض): خروجی JSON را با نام مستعار (`camelCase`) تولید می‌کند.

---

## ۲. کدهای وضعیت استاندارد REST

همیشه به‌جای اعداد جادویی از ثابت‌های خوانای `fastapi.status` استفاده کنید:

| ثابت | کد | کاربرد رایج |
| :--- | :--- | :--- |
| `status.HTTP_200_OK` | `200` | موفقیت استاندارد برای `GET`، `PUT` و `PATCH` همراه با بدنه |
| `status.HTTP_201_CREATED` | `201` | ایجاد منبع جدید با `POST` |
| `status.HTTP_202_ACCEPTED` | `202` | پذیرش کار ناهمگام برای پردازش در پس‌زمینه |
| `status.HTTP_204_NO_CONTENT` | `204` | موفقیت `DELETE` یا تغییر وضعیت **بدون بدنه پاسخ** |
| `status.HTTP_307_TEMPORARY_REDIRECT` | `307` | ریدایرکت موقت با حفظ متد اصلی HTTP |

> **قانون مهم کد `204 No Content`**: پروتکل HTTP وجود هرگونه بدنه در پاسخ `204` را ممنوع کرده است. در FastAPI باید `Response(status_code=status.HTTP_204_NO_CONTENT)` برگردانید یا نوع خروجی تابع را `-> None` در کنار `status_code=status.HTTP_204_NO_CONTENT` بگذارید.

---

## ۳. هدرها، کوکی‌ها و تزریق شیء `Response`

### خواندن هدرها و کوکی‌های ورودی

- `Header(...)` به‌طور خودکار زیرخط‌های پایتون را به خط تیره HTTP تبدیل می‌کند (`x_request_id` ↔ `X-Request-Id`) و بدون حساسیت به حروف بزرگ/کوچک تطبیق می‌دهد. در صورت نیاز به حفظ زیرخط واقعی، `convert_underscores=False` را تنظیم کنید.
- `Cookie(...)` کوکی‌های نام‌دار را از هدر `Cookie` استخراج کرده و با Pydantic اعتبارسنجی می‌کند.

### نوشتن هدرهای خروجی و کوکی‌های امن

برای اینکه هم‌زمان از سریال‌سازی خودکار و فیلترینگ `response_model` بهره ببرید و هدر یا کوکی سفارشی اضافه کنید، پارامتر `response: Response` را به امضای تابع تزریق کنید:

```python
@app.get("/trace")
def trace(response: Response) -> dict[str, str]:
    response.headers["X-Correlation-Id"] = "req-123"
    response.set_cookie(
        key="session_id",
        value="sess-abc-123",
        httponly=True,
        secure=True,      # Enable in HTTPS production deployments
        samesite="lax",
        max_age=3600,
    )
    return {"status": "traced"}
```

بهترین شیوه‌های امنیتی کوکی:
- برای کوکی‌های نشست/احراز هویت همیشه `httponly=True` بگذارید تا جاوااسکریپت از طریق `document.cookie` به آن دسترسی نداشته باشد (محافظت در برابر XSS).
- در محیط تولید HTTPS مقدار `secure=True` و همچنین `samesite="lax"` (یا `"strict"`) را فعال کنید تا در برابر CSRF محافظت شوید.

---

## ۴. کلاس‌های پاسخ سفارشی، استریم و ارسال فایل

FastAPI کلاس‌های تخصصی Starlette را برای پاسخ‌های غیرJSON در اختیار شما می‌گذارد:

- **`PlainTextResponse`**: نوع رسانه `text/plain; charset=utf-8` (مثلاً `/robots.txt` یا متریک‌های Prometheus).
- **`HTMLResponse`**: نوع رسانه `text/html; charset=utf-8`.
- **`RedirectResponse`**: ریدایرکت‌های `307`/`302`/`301` همراه با هدر `Location`.
- **`StreamingResponse`**: ارسال تکه‌تکه داده از یک ژنراتور (`Iterator[bytes | str]`) یا ژنراتور ناهمگام (`AsyncIterator`) با Chunked Transfer Encoding — ایده‌آل برای خروجی‌های CSV حجیم، NDJSON و Server-Sent Events (SSE) با **مصرف حافظه `O(1)`**.
- **`FileResponse`**: ارسال کارآمد و تکه‌تکه فایل از دیسک با تنظیم خودکار `Content-Length`، `ETag`، `Last-Modified` و هدر دانلود `Content-Disposition: attachment`.

> **محافظت در برابر Path Traversal**: هر زمان بر اساس پارامتر URL فایلی را از دیسک سرو می‌کنید، حتماً مسیر پایه و مسیر هدف را `resolve()` کرده و `target_path.is_relative_to(base_dir)` را بررسی کنید.

---

## ۵. مثال‌های قابل اجرا

### مثال ۰۰۱: مدل‌های پاسخ، حذف فیلد حساس و کدهای وضعیت
- **فایل**: [examples/001_response_models_and_status_codes.py](./examples/001_response_models_and_status_codes.py)
- **هدف**: حذف `hashed_password` با `response_model=UserPublic`، برگرداندن کدهای `201 Created` و `204 No Content` و نمایش `response_model_exclude_unset=True`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples\001_response_models_and_status_codes.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/004_Responses_Status_Codes_and_Headers/examples/001_response_models_and_status_codes.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_response_models_and_status_codes:app --app-dir 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  POST /users -> 201 {'id': 1, 'username': 'linus', 'email': 'linus@example.com', 'is_active': True}
  GET /settings/minimal -> 200 {'dark_mode': True}
  DELETE /users/1 -> 204 (empty body)
  DELETE /users/1 (again) -> 404 {'detail': 'User not found'}
  All Chapter 004 Example 001 checks passed.
  ```
- **محدودیت‌ها**: به‌جای هش واقعی از رشته نمایشی استفاده شده است؛ هش کردن واقعی با `bcrypt` در فصل احراز هویت و امنیت آموزش داده می‌شود.

### مثال ۰۰۲: هدرها، کوکی‌ها و پاسخ‌های سفارشی
- **فایل**: [examples/002_headers_cookies_and_custom_responses.py](./examples/002_headers_cookies_and_custom_responses.py)
- **هدف**: خواندن `Header` و `Cookie`، تزریق `Response` برای ثبت هدر سفارشی و کوکی `HttpOnly` و برگرداندن `PlainTextResponse`، `HTMLResponse` و `RedirectResponse`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples\002_headers_cookies_and_custom_responses.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/004_Responses_Status_Codes_and_Headers/examples/002_headers_cookies_and_custom_responses.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_headers_cookies_and_custom_responses:app --app-dir 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /trace -> 200 {'correlation_id': 'req-custom-99', 'received_session_cookie': None} | Cookie set with HttpOnly
  GET /trace (with cookie) -> 200 {'correlation_id': 'req-generated-001', 'received_session_cookie': 'sess-abc-123'}
  GET /robots.txt -> 200 text/plain; charset=utf-8
  GET /welcome -> 200 text/html; charset=utf-8
  GET /legacy-docs -> 307 Location: /docs
  All Chapter 004 Example 002 checks passed.
  ```
- **محدودیت‌ها**: روی کوکی نمایشی `secure=True` تنظیم نشده تا کلاینت محلی HTTP در `TestClient` بتواند کوکی را در درخواست دوم برگرداند.

### مثال ۰۰۳: استریم CSV و دانلود ایمن فایل
- **فایل**: [examples/003_streaming_and_file_responses.py](./examples/003_streaming_and_file_responses.py)
- **هدف**: استریم ردیف‌های CSV با `StreamingResponse` و سرو ایمن فایل گزارش با `FileResponse` همراه با محافظت `Path.resolve().is_relative_to(...)`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples\003_streaming_and_file_responses.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/004_Responses_Status_Codes_and_Headers/examples/003_streaming_and_file_responses.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_streaming_and_file_responses:app --app-dir 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /exports/sales.csv?rows=3 -> 200 4 CSV lines streamed
  GET /reports/summary.txt -> 200 'FastAPI Quarterly Report\nStatus: Healthy'
  GET /reports/does_not_exist.txt -> 404 {'detail': 'Report not found'}
  All Chapter 004 Example 003 checks passed.
  ```
- **محدودیت‌ها**: فایل گزارش نمونه را در پوشه موقت سیستم (`tempfile.gettempdir()`) می‌سازد؛ در سرویس‌های واقعی معمولاً از Object Storage و لینک‌های امضاشده استفاده می‌شود.

---

## ۶. اشتباهات رایج و تله‌ها

1. **برگرداندن مستقیم `JSONResponse` به امید اعمال `response_model`**: اگر مستقیماً یک زیرکلاس `Response` برگردانید، FastAPI اعتبارسنجی و فیلترینگ `response_model` را **دور می‌زند**! برای افزودن هدر در کنار حفظ `response_model`، همیشه `response: Response` را تزریق کنید.
2. **ارسال بدنه همراه با `204 No Content`**: برگرداندن بدنه در پاسخ `204` نقض RFC 9110 است و در Uvicorn خطای پروتکل ایجاد می‌کند.
3. **بافر کردن کل استریم پیش از ارسال به `StreamingResponse`**: نوشتن `list(generate_rows())` کل داده را در RAM بارگذاری می‌کند و مزیت استریم را از بین می‌برد؛ خود ژنراتور را پاس دهید.
4. **فراموش کردن `follow_redirects=False` هنگام تست ریدایرکت**: `TestClient` به‌طور پیش‌فرض ریدایرکت‌ها را دنبال می‌کند مگر اینکه `follow_redirects=False` بگذارید.

---

## ۷. تمرین‌های عملی

1. **افزودن هدر `Location` به پاسخ `201 Created`**: تابع `create_user` در مثال ۰۰۱ را طوری اصلاح کنید که `response: Response` بگیرد، هدر `response.headers["Location"] = f"/users/{user.id}"` را تنظیم کند و آن را با `TestClient` تست کنید.
2. **اندپوینت استریم NDJSON**: مسیر `GET /exports/sales.ndjson` را به مثال ۰۰۳ اضافه کنید که رکوردها را خط‌به‌خط با `application/x-ndjson` استریم کند.
3. **تست امنیتی Path Traversal**: در مثال ۰۰۳ تستی اضافه کنید که درخواست مسیرهای خروج از پوشه مثل `/reports/..%2F..%2Fwindows%2Fwin.ini` حتماً کد `404` برگرداند.

---

[→ قبلی: فصل ۰۰۳](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_Persian.md) | [بعدی: فصل ۰۰۵ — مدیریت خطا و سفارشی‌سازی اعتبارسنجی ←](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_Persian.md)

</div>
