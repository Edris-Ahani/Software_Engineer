<div dir="rtl">

# فصل ۰۰۵: مدیریت خطا و سفارشی‌سازی اعتبارسنجی

[English](./005_Error_Handling_and_Validation_Customization_English.md) | [فهرست دوره](../README_Persian.md) | [→ قبلی: فصل ۰۰۴](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_Persian.md) | [بعدی: فصل ۰۰۶ — شیرجه عمیق در تزریق وابستگی (Dependency Injection) ←](../006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_Persian.md)

---

## ۱. قراردادهای یکپارچه خطا در APIهای محیط تولید

پاسخ‌های خطا دقیقاً به اندازه پاسخ‌های موفق `200 OK` بخشی از قرارداد عمومی API شما هستند. مدیریت ضعیف خطا باعث افشای Stack Trace، ناهماهنگی ساختار JSON در اندپوینت‌ها و وابستگی شدید منطق کسب‌وکار به کدهای وضعیت HTTP می‌شود.

FastAPI سه لایه تمیز و تدریجی برای مدیریت خطا در اختیار شما قرار می‌دهد:
1. **`HTTPException`**: خطاهای صریح HTTP در لایه وب، با پشتیبانی از `detail` ساخت‌یافته و هدرهای سفارشی (`WWW-Authenticate`، `Retry-After`، `X-Error-Code`).
2. **هندلرهای استثناهای دامنه (`@app.exception_handler`)**: رعایت کامل Clean Architecture؛ سرویس‌ها استثناهای خالص پایتونی (`EntityNotFoundError`، `InsufficientBalanceError`) پرتاب می‌کنند و FastAPI آن‌ها را به‌صورت متمرکز به پاسخ‌های HTTP نگاشت می‌دهد.
3. **بازنویسی هندلرهای فریم‌ورک**: بازنویسی `RequestValidationError` و `StarletteHTTPException` برای پیاده‌سازی استاندارد سازمانی **RFC 7807 / RFC 9457 Problem Details (`application/problem+json`)**.

---

## ۲. `HTTPException` و مستندسازی خطاها در OpenAPI

برخلاف `starlette.exceptions.HTTPException`، کلاس `fastapi.HTTPException` هر نوع داده قابل تبدیل به JSON را در `detail` (رشته، دیکشنری، لیست) و همچنین `headers` اختیاری می‌پذیرد.

FastAPI هنگام تولید `/openapi.json` دستورات `raise HTTPException(...)` داخل بدنه توابع را تحلیل نمی‌کند. برای اینکه قرارداد خطاهای `404`، `409` یا `403` در Swagger UI و SDKهای تولیدشده ثبت شود، پارامتر `responses={...}` را روی دکوراتور مسیر تنظیم کنید:

```python
@app.get(
    "/documents/{slug}",
    responses={
        404: {"model": ErrorDetail, "description": "Document slug does not exist"},
    },
)
def get_document(slug: str) -> dict[str, str]:
    ...
```

---

## ۳. معماری تمیز (Clean Architecture): استثناهای خالص دامنه

اگر کلاس `WalletService` شما `from fastapi import HTTPException` را ایمپورت کند، دیگر نمی‌توانید آن سرویس را تمیز در ابزارهای CLI، ورکرهای Celery/Kafka یا سرویس‌های gRPC استفاده کنید.

رویکرد استاندارد:
1. استثناهای کوچک و معنادار دامنه را با ارث‌بری از یک کلاس پایه `DomainError(Exception)` تعریف کنید.
2. آن‌ها را در سرویس‌ها و ریپازیتوری‌ها بدون هیچ اشاره‌ای به کدهای وضعیت HTTP پرتاب کنید.
3. در مرز اپلیکیشن FastAPI با `@app.exception_handler(EntityNotFoundError)` و `@app.exception_handler(InsufficientBalanceError)` آن‌ها را به پاسخ‌های `404` و `409` تبدیل کنید.

---

## ۴. بازنویسی `RequestValidationError` و `StarletteHTTPException` (استاندارد RFC 7807)

استاندارد **RFC 7807** (به‌روزرسانی‌شده در **RFC 9457**) یک ساختار استاندارد ماشین‌خوان برای خطاهای HTTP با نوع رسانه `application/problem+json` تعریف می‌کند:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request Validation Failed",
  "status": 422,
  "detail": "One or more request parameters failed validation.",
  "instance": "/tickets",
  "invalid_params": [
    {
      "location": "body.priority",
      "reason": "Input should be less than or equal to 5",
      "code": "less_than_equal"
    }
  ]
}
```

### نکته حیاتی: `StarletteHTTPException` را بازنویسی کنید، نه `fastapi.HTTPException`

کلاس `fastapi.HTTPException` از `starlette.exceptions.HTTPException` ارث می‌برد. خطاهای سطح روتر (مانند `404 Not Found` برای URL ناموجود یا `405 Method Not Allowed`) توسط Starlette به‌صورت `StarletteHTTPException` پرتاب می‌شوند.

- اگر فقط `@app.exception_handler(fastapi.HTTPException)` ثبت کنید، خطاهای `404`/`405` روتر از هندلر شما **عبور نمی‌کنند**!
- ثبت `@app.exception_handler(StarletteHTTPException)` **هر دو** دسته (خطاهای `fastapi.HTTPException` شما و خطاهای `404`/`405` روتر Starlette) را پوشش می‌دهد.

### هرگز جزئیات داخلی را در خطاهای `500` افشا نکنید

در محیط تولید، استثناهای پیش‌بینی‌نشده (`Exception`) باید با Stack Trace کامل و شناسه رهگیری (Correlation ID) در لاگ سرور ثبت شوند، اما به کلاینت فقط یک پیام عمومی `500 Internal Server Error` بدون کوئری‌های SQL یا مسیر فایل‌ها برگردانده شود.

---

## ۵. مثال‌های قابل اجرا

### مثال ۰۰۱: `HTTPException` و قراردادهای خطا در OpenAPI
- **فایل**: [examples/001_http_exceptions_and_error_contracts.py](./examples/001_http_exceptions_and_error_contracts.py)
- **هدف**: پرتاب `HTTPException` برای `404` و `409` با `detail` ساخت‌یافته و هدر `X-Error-Code`، مستندسازی با `responses={...}` و بررسی وجود آن‌ها در `/openapi.json`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples\001_http_exceptions_and_error_contracts.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/005_Error_Handling_and_Validation_Customization/examples/001_http_exceptions_and_error_contracts.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_http_exceptions_and_error_contracts:app --app-dir 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /documents/architecture-v1 -> 200 {'slug': 'architecture-v1', 'title': 'System Architecture v1'}
  GET /documents/missing-doc -> 404 {'detail': {'code': 'DOCUMENT_NOT_FOUND', 'message': "Document 'missing-doc' not found"}}
  POST /documents (conflict) -> 409 {'detail': {'code': 'SLUG_CONFLICT', 'message': "Slug 'architecture-v1' already exists"}}
  OpenAPI check -> 404 and 409 contracts present in /openapi.json
  All Chapter 005 Example 001 checks passed.
  ```
- **محدودیت‌ها**: از حافظه داخلی استفاده می‌کند؛ در دیتابیس واقعی باید خطای نقض قید یکتایی (Unique Constraint) را گرفته و به `409 Conflict` نگاشت دهید.

### مثال ۰۰۲: هندلرهای استثناهای دامنه (Clean Architecture)
- **فایل**: [examples/002_custom_domain_exception_handlers.py](./examples/002_custom_domain_exception_handlers.py)
- **هدف**: جداسازی کامل `WalletService` از HTTP با پرتاب `EntityNotFoundError` و `InsufficientBalanceError` و ترجمه متمرکز آن‌ها با `@app.exception_handler`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples\002_custom_domain_exception_handlers.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/005_Error_Handling_and_Validation_Customization/examples/002_custom_domain_exception_handlers.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_custom_domain_exception_handlers:app --app-dir 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  POST /accounts/acc-100/withdraw (1500) -> 200 {'account_id': 'acc-100', 'remaining_balance_cents': 3500}
  POST /accounts/acc-100/withdraw (9000) -> 409 {'error': 'INSUFFICIENT_BALANCE', 'account_id': 'acc-100', 'available_cents': 3500, 'requested_cents': 9000, 'path': '/accounts/acc-100/withdraw'}
  POST /accounts/acc-999/withdraw (100) -> 404 {'error': 'ENTITY_NOT_FOUND', 'entity': 'Account', 'identifier': 'acc-999', 'path': '/accounts/acc-999/withdraw'}
  All Chapter 005 Example 002 checks passed.
  ```
- **محدودیت‌ها**: برداشت موجودی درون‌حافظه‌ای و غیرتراکنشی است؛ در سیستم‌های مالی واقعی نیازمند قفل سطری (`SELECT ... FOR UPDATE`) یا کنترل همزمانی خوش‌بینانه هستید.

### مثال ۰۰۳: بازنویسی خطاهای اعتبارسنجی و HTTP با استاندارد RFC 7807
- **فایل**: [examples/003_rfc7807_validation_error_override.py](./examples/003_rfc7807_validation_error_override.py)
- **هدف**: بازنویسی `RequestValidationError` و `StarletteHTTPException` برای تولید پاسخ یکسان `application/problem+json` در خطاهای `422`، `404` و `405` روتر.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples\003_rfc7807_validation_error_override.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/005_Error_Handling_and_Validation_Customization/examples/003_rfc7807_validation_error_override.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_rfc7807_validation_error_override:app --app-dir 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  POST /tickets (invalid) -> 422 application/problem+json
    invalid_params: [{'location': 'body.subject', 'reason': 'String should have at least 5 characters', 'code': 'string_too_short'}, {'location': 'body.priority', 'reason': 'Input should be less than or equal to 5', 'code': 'less_than_equal'}]
  GET /tickets/404 -> 404 {'type': 'https://api.example.com/problems/http-404', 'title': 'HTTP Error', 'status': 404, 'detail': 'Ticket 404 does not exist', 'instance': '/tickets/404'}
  DELETE /tickets (router 405) -> 405 {'type': 'https://api.example.com/problems/http-405', 'title': 'HTTP Error', 'status': 405, 'detail': 'Method Not Allowed', 'instance': '/tickets'}
  All Chapter 005 Example 003 checks passed.
  ```
- **محدودیت‌ها**: بازنویسی `RequestValidationError` رفتار زمان اجرا را تغییر می‌دهد؛ برای همگام‌سازی اسکیمای `422` در `/openapi.json` نیز باید از `responses={422: {"model": ProblemDetails}}` یا سفارشی‌سازی `app.openapi` استفاده کنید.

---

## ۶. اشتباهات رایج و تله‌ها

1. **ثبت هندلر برای `fastapi.HTTPException` به‌جای `StarletteHTTPException`**: باعث می‌شود خطاهای `404` و `405` سطح روتر از قالب یکپارچه شما عبور نکنند.
2. **نوشتن `return HTTPException(...)` به‌جای `raise HTTPException(...)`**: برگرداندن نمونه استثنا بدون `raise` باعث تلاش برای سریال‌سازی آن به‌عنوان پاسخ `200 OK` و خطا می‌شود؛ همیشه از `raise` استفاده کنید.
3. **بازگرداندن فیلد خام `input` یا `exc.body` در پاسخ‌های `422`**: هرگز رمز عبور یا توکن‌های خام کاربر را در پیام خطای اعتبارسنجی یا لاگ برنگردانید.
4. **تست هندلر `500` بدون `raise_server_exceptions=False`**: به‌طور پیش‌فرض `TestClient(app)` استثناهای کنترل‌نشده سرور را مستقیماً در پایتون بازپرتاب می‌کند؛ هنگام تست هندلر `500` حتماً `TestClient(app, raise_server_exceptions=False)` بگذارید.

---

## ۷. تمرین‌های عملی

1. **افزودن هندلر سراسری `500`**: در مثال ۰۰۳ یک `@app.exception_handler(Exception)` اضافه کنید که یک شناسه خطای تصادفی بسازد و پاسخ RFC 7807 با وضعیت `500` بدون افشای جزئیات برگرداند، و آن را با `TestClient(app, raise_server_exceptions=False)` تست کنید.
2. **افزودن استثنای دامنه `RateLimitExceededError`**: مثال ۰۰۲ را با استثنای `RateLimitExceededError(retry_after_seconds: int)` گسترش دهید که به `429 Too Many Requests` همراه با هدر `Retry-After` نگاشت شود.
3. **همگام‌سازی OpenAPI برای `422`**: یک مدل Pydantic به نام `ProblemDetails` به مثال ۰۰۳ اضافه کنید و آن را با `responses={422: {"model": ProblemDetails}}` روی `/tickets` ثبت کرده و در `/openapi.json` بررسی کنید.

---

[→ قبلی: فصل ۰۰۴](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_Persian.md) | [بعدی: فصل ۰۰۶ — شیرجه عمیق در تزریق وابستگی (Dependency Injection) ←](../006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_Persian.md)

</div>
