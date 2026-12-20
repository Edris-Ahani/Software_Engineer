<div dir="rtl">

# فصل ۰۰۲: مسیریابی، پارامترهای مسیر (Path) و پارامترهای کوئری (Query)

[English](./002_Routing_Path_and_Query_Parameters_English.md) | [فهرست دوره](../README_Persian.md) | [→ قبلی: فصل ۰۰۱](../001_Introduction_ASGI_and_Installation/001_Introduction_ASGI_and_Installation_Persian.md) | [بعدی: فصل ۰۰۳ — بدنه درخواست و Pydantic v2 ←](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_Persian.md)

---

## ۱. مسیریابی در FastAPI چگونه کار می‌کند؟

FastAPI مسیریابی URL را به **روتر Starlette** می‌سپارد و متدهای HTTP (`GET`، `POST`، `PUT`، `PATCH`، `DELETE`، `OPTIONS`، `HEAD`) و الگوهای مسیر را به توابع پایتون متصل می‌کند. FastAPI تمام پارامترهای امضای تابع را بررسی کرده و منبع هرکدام را به‌طور خودکار تشخیص می‌دهد:

1. **پارامتر مسیر (Path Parameter)**: نام پارامتر دقیقاً با یکی از `{placeholder}`های الگوی مسیر مطابقت دارد.
2. **پارامتر بدنه (Body Parameter)**: نوع پارامتر یک `BaseModel` از Pydantic باشد (یا صریحاً با `Body(...)` مشخص شود).
3. **هدر / کوکی / وابستگی**: صریحاً با `Header()`، `Cookie()` یا `Depends()` مشخص شده باشد.
4. **پارامتر کوئری (Query Parameter)**: سایر پارامترهای ساده یا لیستی (یا مدل Pydantic داخل `Annotated[Model, Query()]`).

### ترتیب قطعی ثبت مسیرها (Route Ordering)

Starlette مسیرها را **از بالا به پایین و دقیقاً به ترتیب ثبت** تطبیق می‌دهد. اگر مسیر `/users/{user_id}` را *قبل از* `/users/me` تعریف کنید، درخواست `GET /users/me` با `/users/{user_id}` تطبیق می‌خورد و مقدار `"me"` به `user_id: int` می‌رود که منجر به خطای `422 Unprocessable Entity` می‌شود (یا اگر `str` باشد، هندلر اشتباهی اجرا می‌شود).

**قانون طلایی تولید**: همیشه **مسیرهای ثابت و خاص‌تر را قبل از مسیرهای پارامتریک** با پیشوند مشترک ثبت کنید:

```python
@app.get("/users/me")
def get_current_user() -> dict[str, str]:
    return {"user": "me"}


@app.get("/users/{user_id}")
def get_user_by_id(user_id: int) -> dict[str, int]:
    return {"user_id": user_id}
```

---

## ۲. پارامترهای مسیر، Enumها و مبدل‌های مسیر

### تبدیل نوع و اعتبارسنجی خودکار

وقتی `user_id: int` می‌نویسید، FastAPI رشته استخراج‌شده از URL را با Pydantic v2 تجزیه و اعتبارسنجی می‌کند. در صورت نامعتبر بودن نوع یا محدودیت‌های عددی، پیش از اجرای بدنه اندپوینت پاسخ `422` همراه با آرایه ساخت‌یافته خطاها (`loc`، `msg`، `type`، `input`) برگردانده می‌شود.

### محدود کردن مقادیر با `str, Enum`

ارث‌بری هم‌زمان از `str` و `Enum` (یا `StrEnum` در پایتون ۳.۱۱ به بالا) مقادیر مجاز مسیر را محدود می‌کند و در Swagger UI منوی کشویی و در OpenAPI 3.1 لیست `"enum"` می‌سازد:

```python
from enum import Enum

class EnvironmentName(str, Enum):
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"
```

### مبدل `:path` برای مسیرهای شامل `/`

به‌صورت پیش‌فرض `{name}` با دیدن `/` متوقف می‌شود. اگر می‌خواهید کلیدهای چندبخشی (مانند کلیدهای Object Storage) را دریافت کنید، از مبدل `:path` در Starlette استفاده کنید:

```python
@app.get("/files/{file_path:path}")
def read_file_key(file_path: str) -> dict[str, str]:
    return {"key": file_path}
```

> **هشدار امنیتی**: هرگز مقدار `{file_path:path}` را بدون نرمال‌سازی و بررسی قرار داشتن درون پوشه مجاز (`Path.resolve().is_relative_to(...)`) به مسیر فایل‌سیستم نچسبانید؛ در غیر این صورت آسیب‌پذیری Path Traversal (`../../etc/passwd`) ایجاد می‌شود.

---

## ۳. پارامترهای کوئری: اجباری، اختیاری، بولین و لیست‌ها

- **پارامتر کوئری اجباری**: بدون مقدار پیش‌فرض (`keyword: str`). ارسال نکردن `?keyword=...` خطای `422` می‌دهد.
- **پارامتر کوئری اختیاری**: دارای مقدار پیش‌فرض (`q: str | None = None` یا `limit: int = 10`).
- **تبدیل بولین**: FastAPI مقادیر `true`، `1`، `yes`، `on`، `t` را به `True` و `false`، `0`، `no`، `off`، `f` را به `False` تبدیل می‌کند (بدون حساسیت به بزرگی/کوچکی حروف).
- **لیست‌های تکراری در کوئری**: نوشتن `tag: Annotated[list[str] | None, Query()] = None` کوئری‌هایی مثل `?tag=python&tag=async` را به `["python", "async"]` تبدیل می‌کند. بدون `Query()`، FastAPI نوع `list[str]` را به عنوان بدنه JSON تفسیر می‌کند!

### طراحی استاندارد صفحه‌بندی (Pagination) و فیلتر در محیط تولید

1. همیشه برای `limit` سقف مشخص بگذارید (مثلاً `le=100`) تا از تخلیه ناخواسته یا مخرب کل جدول جلوگیری شود.
2. فیلدهای `sort_by` و `order` را با `Literal[...]` یا `Enum` محدود کنید تا ورودی کاربر هرگز مستقیماً وارد بند `ORDER BY` در SQL نشود.
3. فراداده صفحه‌بندی (`total`، `offset`، `limit`، `items`) را برگردانید و برای دیتاست‌های بسیار بزرگ (که `OFFSET` بالا کند می‌شود) به سراغ Cursor Pagination بروید.

---

## ۴. سبک مدرن `Annotated` و مدل‌های کوئری Pydantic

FastAPI سبک `typing.Annotated` را به قرار دادن `Query(...)` یا `Path(...)` به عنوان مقدار پیش‌فرض ترجیح می‌دهد:

```python
# Recommended (FastAPI 0.95+ / Pydantic v2)
def get_item(
    item_id: Annotated[int, Path(gt=0)],
    q: Annotated[str | None, Query(min_length=2, max_length=50)] = None,
) -> dict[str, object]:
    ...
```

مزایای استفاده از `Annotated`:
- در تست واحد هنگام فراخوانی مستقیم تابع پایتون، مقدار پیش‌فرض واقعی (نه شیء `QueryInfo`) استفاده می‌شود.
- امکان ساخت تایپ‌های قابل استفاده مجدد مانند `SkuQuery = Annotated[str, Query(alias="sku-code", pattern=r"^[A-Z]{3}-\d{4}$")]` را فراهم می‌کند.
- مشکلات ترتیب پارامترهای اجباری و اختیاری را از بین می‌برد و کاملاً با `mypy`/`pyright` سازگار است.

### مدل‌های پارامتر کوئری با Pydantic (از FastAPI 0.115 به بعد)

هنگامی که یک اندپوینت بیش از ۴–۵ پارامتر کوئری مرتبط دارد، آن‌ها را در یک `BaseModel` گروه‌بندی کرده و با `Annotated[ProductFilterParams, Query()]` دریافت کنید:

```python
class ProductFilterParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, gt=0, le=100)
    offset: int = Field(default=0, ge=0)
    order_by: Literal["created_at", "updated_at", "price"] = "created_at"
    tags: list[str] = Field(default_factory=list)


@app.get("/products")
def list_products(filters: Annotated[ProductFilterParams, Query()]) -> dict[str, object]:
    return {"applied_filters": filters.model_dump()}
```

تنظیم `ConfigDict(extra="forbid")` یکی از بهترین تکنیک‌های سلامت API است: اگر کلاینت به‌اشتباه `?limt=5` بفرستد، به‌جای نادیده‌گرفته‌شدن بی‌سروصدا، فوراً خطای `422` دریافت می‌کند.

---

## ۵. نکات نمایش در OpenAPI

- فراداده‌های `Path(...)` و `Query(...)` شامل `title`، `description`، `examples` و `deprecated=True` مستقیماً در آرایه `parameters` سند OpenAPI 3.1 ثبت می‌شوند.
- نام مستعارهایی مانند `alias="sku-code"` اجازه می‌دهند در URL از خط تیره استفاده شود و در کد پایتون نام استاندارد `sku` حفظ گردد.
- تایپ‌های `Literal` و `Enum` به آرایه دقیق `enum` در JSON Schema تبدیل می‌شوند که ابزارهای تولید SDK آن‌ها را به Union Type تبدیل می‌کنند.

---

## ۶. مثال‌های قابل اجرا

### مثال ۰۰۱: پارامترهای مسیر، Enum و ترتیب ثبت مسیرها
- **فایل**: [examples/001_path_params_enums_and_ordering.py](./examples/001_path_params_enums_and_ordering.py)
- **هدف**: نمایش تقدم مسیر ثابت (`/users/me` قبل از `/users/{user_id}`)، اعتبارسنجی مسیر با `Enum`، قید عددی `Path(gt=0, le=1_000_000)` و مقایسه پاسخ‌های `200` و `422`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples\001_path_params_enums_and_ordering.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/002_Routing_Path_and_Query_Parameters/examples/001_path_params_enums_and_ordering.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_path_params_enums_and_ordering:app --app-dir 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /users/me -> 200 {'user': 'current_authenticated_user', 'role': 'engineer'}
  GET /users/42 -> 200 {'user_id': 42, 'profile': 'user-42'}
  GET /users/0 -> 422 greater_than
  GET /users/alice -> 422 int_parsing
  GET /deployments/staging -> 200 {'environment': 'staging', 'debug_enabled': False}
  GET /deployments/qa -> 422 enum
  All Chapter 002 Example 001 checks passed.
  ```
- **محدودیت‌ها**: از داده‌های نمایشی ثابت استفاده می‌کند؛ احراز هویت واقعی مسیر `/users/me` در فصل‌های امنیت بررسی می‌شود.

### مثال ۰۰۲: فیلترینگ کوئری، برچسب‌های تکراری، مرتب‌سازی و صفحه‌بندی
- **فایل**: [examples/002_query_params_filtering_and_pagination.py](./examples/002_query_params_filtering_and_pagination.py)
- **هدف**: نمایش پارامترهای کوئری اجباری و اختیاری، پردازش لیست تکراری `?tag=python&tag=async`، اعتبارسنجی مرتب‌سازی با `Literal` و صفحه‌بندی `offset`/`limit`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples\002_query_params_filtering_and_pagination.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/002_Routing_Path_and_Query_Parameters/examples/002_query_params_filtering_and_pagination.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_query_params_filtering_and_pagination:app --app-dir 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /books?tag=python&tag=async -> 200 2 matches
  GET /books (paginated) -> 200 [55, 45]
  GET /books/search?keyword=python -> 200 1
  GET /books/search (missing keyword) -> 422 missing
  All Chapter 002 Example 002 checks passed.
  ```
- **محدودیت‌ها**: فیلتر کردن روی لیست درون‌حافظه‌ای انجام می‌شود؛ در سیستم‌های واقعی این عملیات باید به دیتابیس یا موتور جست‌وجو منتقل شود.

### مثال ۰۰۳: محدودیت‌های `Annotated` و مدل‌های کوئری Pydantic
- **فایل**: [examples/003_annotated_constraints_and_models.py](./examples/003_annotated_constraints_and_models.py)
- **هدف**: استفاده از تایپ‌های مستعار `Annotated` با نام مستعار `sku-code` و الگوی Regex و همچنین مدل کوئری `Annotated[ProductFilterParams, Query()]` با `extra="forbid"`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples\003_annotated_constraints_and_models.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/002_Routing_Path_and_Query_Parameters/examples/003_annotated_constraints_and_models.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_annotated_constraints_and_models:app --app-dir 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /inventory/lookup?sku-code=LAP-2025 -> 200 {'sku': 'LAP-2025', 'warehouse': 'EU-CENTRAL-1'}
  GET /inventory/lookup?sku-code=invalid -> 422 string_pattern_mismatch
  GET /products (valid model) -> 200 {'limit': 5, 'offset': 10, 'order_by': 'price', 'tags': ['sale', 'new']}
  GET /products?unknown_param=1 -> 422 extra_forbidden
  All Chapter 002 Example 003 checks passed.
  ```
- **محدودیت‌ها**: مدل‌های کوئری مستقیم نیازمند FastAPI نسخه 0.115.0 یا بالاتر هستند.

---

## ۷. اشتباهات رایج و تله‌ها

1. **فراموش کردن `Query()` برای `list[str]`**: نوشتن `tags: list[str] | None = None` بدون `Annotated[..., Query()]` باعث می‌شود FastAPI منتظر بدنه JSON باشد نه `?tags=a&tags=b`.
2. **قرار دادن `default=...` داخل `Query()` همراه با `Annotated`**: نوشتن `Annotated[int, Query(default=10)] = 10` در FastAPI خطا می‌دهد. مقدار پیش‌فرض را همیشه بیرون `Annotated` قرار دهید: `Annotated[int, Query(ge=1)] = 10`.
3. **سایه‌اندازی مسیر داینامیک روی مسیر ثابت**: ثبت `/items/{item_id}` پیش از `/items/featured` باعث از کار افتادن مسیر `/items/featured` می‌شود.
4. **نادیده گرفته شدن پارامترهای کوئری اشتباه**: به‌طور پیش‌فرض پارامترهای اضافی کوئری نادیده گرفته می‌شوند. در APIهای حساس از مدل کوئری Pydantic با `ConfigDict(extra="forbid")` استفاده کنید تا اشتباهات تایپی کلاینت بلافاصله کشف شوند.

---

## ۸. تمرین‌های عملی

1. **اعتبارسنجی بازه قیمت**: به اندپوینت `/books` در مثال ۰۰۲ پارامتر `min_price` اضافه کنید و اگر `min_price > max_price` بود، خطای `400` یا `422` برگردانید (پیشنهاد: با یک مدل کوئری Pydantic و `@model_validator`).
2. **افزودن فیلتر بولین `include_archived`**: فیلد `include_archived: bool = False` را به `ProductFilterParams` در مثال ۰۰۳ اضافه کنید و ورودی‌های `?include_archived=yes`، `?include_archived=0` و `?include_archived=maybe` (انتظار کد `422`) را تست کنید.
3. **تمرین مبدل مسیر**: مسیر `GET /assets/{asset_path:path}` بسازید که نام فایل و پسوند را با `pathlib.PurePosixPath` استخراج کند و هر مسیری را که شامل بخش `..` است رد کند.

---

[→ قبلی: فصل ۰۰۱](../001_Introduction_ASGI_and_Installation/001_Introduction_ASGI_and_Installation_Persian.md) | [بعدی: فصل ۰۰۳ — بدنه درخواست و Pydantic v2 ←](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_Persian.md)

</div>
