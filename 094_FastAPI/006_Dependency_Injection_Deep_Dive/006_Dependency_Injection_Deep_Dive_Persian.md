<div dir="rtl">

# فصل ۰۰۶: شیرجه عمیق در تزریق وابستگی (Dependency Injection)

[English](./006_Dependency_Injection_Deep_Dive_English.md) | [فهرست دوره](../README_Persian.md) | [→ قبلی: فصل ۰۰۵](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_Persian.md) | [بعدی: فصل ۰۰۷ — همزمانی Async، تسک‌های پس‌زمینه و Lifespan ←](../007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_Persian.md)

---

## ۱. چرا سیستم تزریق وابستگی (DI) در FastAPI یک نقطه قوت کلیدی است؟

سیستم **Dependency Injection** در FastAPI بسیار فراتر از اشتراک‌گذاری چند پارامتر کوئری است؛ این سیستم یک حل‌کننده **گراف جهت‌دار غیرمدور (DAG)** اعلامی و قابل تحلیل استاتیک است که مستقیماً درون خط لوله درخواست تعبیه شده است.

هر وابستگی تعریف‌شده با `Depends(...)` می‌تواند:
- پارامترهای مسیر، کوئری، هدر، کوکی یا بدنه را بخواند و آن‌ها را به‌طور خودکار در مستندات **OpenAPI 3.1** اندپوینت ادغام کند.
- به‌صورت بازگشتی به وابستگی‌های دیگر (Sub-dependencies) تکیه کند.
- چرخه حیات منابع (تخصیص و آزادسازی با `yield`) را برای نشست دیتابیس، کلاینت HTTP یا قفل‌های توزیع‌شده مدیریت کند.
- هنگام تست بدون هیچ‌گونه Monkey-Patching شکننده، از طریق `app.dependency_overrides` جایگزین شود.

---

## ۲. سه روش اصلی تعریف و اتصال وابستگی‌ها

### ۲.۱ وابستگی تابعی + تایپ مستعار `Annotated`

یک تابع متمرکز بسازید و آن را در یک تایپ `Annotated` قرار دهید تا ده‌ها اندپوینت کاملاً DRY بمانند:

```python
PaginationDep = Annotated[PaginationParams, Depends(get_pagination)]

@app.get("/articles")
def list_articles(pagination: PaginationDep) -> dict[str, object]:
    ...
```

### ۲.۲ وابستگی کلاس فراخوانی‌شدنی پارامتریک (Callable Class)

هنگامی که یک وابستگی به پیکربندی نیاز دارد (مثل نقش‌های مجاز، سقف Rate Limit یا نام Feature Flag)، دو متد `__init__` و `__call__` را پیاده‌سازی کنید:

```python
class RoleChecker:
    def __init__(self, allowed_roles: set[str]) -> None:
        self.allowed_roles = allowed_roles

    def __call__(self, x_user_role: Annotated[str, Header()] = "guest") -> str:
        if x_user_role not in self.allowed_roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return x_user_role

require_admin = RoleChecker(allowed_roles={"admin", "superadmin"})
```

هر نمونه (`require_admin`، `require_editor`) یک شیء فراخوانی‌شدنی معتبر برای `Depends(...)` است!

### ۲.۳ وابستگی در سطح مسیر، روتر یا کل اپلیکیشن (`dependencies=[...]`)

وقتی وابستگی صرفاً یک بررسی امنیتی یا اثر جانبی انجام می‌دهد و به مقدار بازگشتی آن درون بدنه اندپوینت نیازی نیست (مثل بررسی کلید API)، آن را با `dependencies=[Depends(...)]` متصل کنید:
- **تک مسیر**: `@app.get("/secret", dependencies=[Depends(verify_api_key)])`
- **کل یک روتر**: `APIRouter(prefix="/admin", dependencies=[Depends(verify_api_key)])`
- **کل اپلیکیشن**: `FastAPI(dependencies=[Depends(verify_global_header)])`

---

## ۳. گراف زیر-وابستگی‌ها (Sub-dependencies) و کش درون‌درخواستی

فرض کنید یک اندپوینت به هر دو تابع `get_audit_context` و `get_billing_context` وابسته است و *هر دو* به `generate_request_token` (یا `get_current_user` / `get_db_session`) نیاز دارند:

```text
          generate_request_token
             /              \
  get_audit_context    get_billing_context
             \              /
            cached_dag_endpoint
```

- **حالت پیش‌فرض (`use_cache=True`)**: FastAPI نتیجه `generate_request_token` را **در طول همان یک درخواست HTTP** کش می‌کند. هر دو شاخه دقیقاً همان توکن/کاربر/نشست دیتابیس را دریافت می‌کنند و از رمزگشایی تکراری JWT یا باز شدن دو اتصال دیتابیس جلوگیری می‌شود. در درخواست HTTP بعدی، کش از نو ساخته می‌شود.
- **غیرفعال‌سازی کش (`use_cache=False`)**: FastAPI را وادار می‌کند در هر نقطه تزریق، وابستگی را دوباره اجرا کند (مناسب تولید Nonce مجزا یا تراکنش مستقل).

---

## ۴. مدیریت چرخه حیات منابع با وابستگی‌های `yield`

وابستگی‌های ژنراتوری (`yield`) امکان ترکیب ایجاد منبع و آزادسازی تضمینی آن را با `try / yield / except / finally` فراهم می‌کنند:

```python
def get_db_session() -> Iterator[FakeTransactionSession]:
    session = FakeTransactionSession(label="prod_db")
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
```

### ترتیب دقیق اجرای پاک‌سازی `yield`

1. کد **پیش از `yield`** قبل از اجرای هندلر اندپوینت اجرا می‌شود.
2. FastAPI شیء تولیدشده را در اختیار اندپوینت (و وابستگی‌های هم‌تراز) قرار می‌دهد.
3. اگر اندپوینت با موفقیت تمام شود، اجرا دقیقاً از خط بعد از `yield` ادامه می‌یابد (`commit()`) و سپس بلوک `finally` (`close()`) اجرا می‌شود.
4. اگر اندپوینت یا وابستگی پایینی استثنایی (از جمله `HTTPException`) پرتاب کند، FastAPI آن استثنا را به نقطه `yield` تزریق می‌کند که موجب اجرای `except` (`rollback()`) و سپس `finally` (`close()`) می‌شود.
5. درون بلوک `except` همیشه دستور `raise` را بگذارید تا استثنا به‌طور تصادفی بلعیده نشود!

> **نکته دقیق تولیدی (FastAPI 0.106+)**: پاک‌سازی پس از `yield` پیش از ارسال پاسخ HTTP نهایی اجرا می‌شود؛ بنابراین خطاهایی که هنگام `session.commit()` رخ می‌دهند همچنان قابل گرفتن و تبدیل به پاسخ خطای HTTP هستند.

---

## ۵. تست‌نویسی تمیز بدون Monkey-Patching: `app.dependency_overrides`

به‌جای استفاده از `unittest.mock.patch` و مسیرهای رشته‌ای شکننده، FastAPI دیکشنری `app.dependency_overrides[original_callable] = fake_callable` را ارائه می‌دهد:

```python
app.dependency_overrides[get_db_session] = override_get_db_session
try:
    response = client.post("/transfers?amount=250")
    assert response.status_code == 200
finally:
    app.dependency_overrides.clear()
```

همیشه در بلوک `finally` (یا teardown فیکسچر `pytest`) دستور `app.dependency_overrides.clear()` را صدا بزنید تا جایگزینی‌ها به تست‌های بعدی نشت نکنند.

---

## ۶. مثال‌های قابل اجرا

### مثال ۰۰۱: وابستگی تابعی، کلاس فراخوانی‌شدنی و گارد سطح روتر
- **فایل**: [examples/001_function_and_class_dependencies.py](./examples/001_function_and_class_dependencies.py)
- **هدف**: ترکیب وابستگی صفحه‌بندی قابل استفاده مجدد، کلاس فراخوانی‌شدنی `RoleChecker` و محافظت از یک `APIRouter` با `dependencies=[Depends(verify_api_key)]`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples\001_function_and_class_dependencies.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/006_Dependency_Injection_Deep_Dive/examples/001_function_and_class_dependencies.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_function_and_class_dependencies:app --app-dir 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /articles?offset=5&limit=3 -> 200 ['article-6', 'article-7', 'article-8']
  GET /admin/audit-logs (no API key) -> 401 {'detail': 'Invalid or missing X-API-Key header'}
  GET /admin/audit-logs (viewer role) -> 403 {'detail': "Role 'viewer' is not permitted; requires ['admin', 'superadmin']"}
  GET /admin/audit-logs (admin) -> 200 {'actor_role': 'admin', 'offset': 0, 'limit': 5, 'logs': ['deploy:v1.2', 'rotate:key']}
  All Chapter 006 Example 001 checks passed.
  ```
- **محدودیت‌ها**: برای شفافیت از کلید API و هدر نقش ثابت استفاده شده است؛ در سیستم‌های واقعی نقش‌ها از توکن‌های JWT امضاشده استخراج می‌شوند.

### مثال ۰۰۲: گراف زیر-وابستگی‌ها و کش درون‌درخواستی
- **فایل**: [examples/002_sub_dependencies_and_caching.py](./examples/002_sub_dependencies_and_caching.py)
- **هدف**: نمایش گراف الماسی زیر-وابستگی‌ها و اثبات اجرای یک‌باره با `use_cache=True` در برابر اجرای چندباره با `use_cache=False` در هر درخواست.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples\002_sub_dependencies_and_caching.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/006_Dependency_Injection_Deep_Dive/examples/002_sub_dependencies_and_caching.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_sub_dependencies_and_caching:app --app-dir 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  GET /dag/cached (1st request) -> 200 {'audit': {'audit_token': 'tok-1'}, 'billing': {'billing_token': 'tok-1'}, 'token_calls_so_far': 1}
  GET /dag/cached (2nd request) -> 200 {'audit': {'audit_token': 'tok-2'}, 'billing': {'billing_token': 'tok-2'}, 'token_calls_so_far': 2}
  GET /dag/uncached -> 200 {'first_nonce': 'nonce-1', 'second_nonce': 'nonce-2', 'nonce_calls_so_far': 2}
  All Chapter 006 Example 002 checks passed.
  ```
- **محدودیت‌ها**: شمارنده‌های سطح ماژول صرفاً برای مشاهده تعداد فراخوانی در تست تک‌ترد هستند و نباید به‌عنوان وضعیت چندورکری در تولید استفاده شوند.

### مثال ۰۰۳: چرخه حیات `yield` و جایگزینی در تست با `dependency_overrides`
- **فایل**: [examples/003_yield_dependencies_and_overrides.py](./examples/003_yield_dependencies_and_overrides.py)
- **هدف**: نمایش الگوی تراکنشی `open -> execute -> commit/rollback -> close` با وابستگی `yield` و جایگزینی تمیز آن در تست با `app.dependency_overrides`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples\003_yield_dependencies_and_overrides.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/006_Dependency_Injection_Deep_Dive/examples/003_yield_dependencies_and_overrides.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_yield_dependencies_and_overrides:app --app-dir 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  Success lifecycle -> ['prod_db:open', 'prod_db:execute:TRANSFER 500', 'prod_db:commit', 'prod_db:close']
  Failure lifecycle -> ['prod_db:open', 'prod_db:rollback', 'prod_db:close']
  Override lifecycle -> ['in_memory_test_db:open', 'in_memory_test_db:execute:TRANSFER 250', 'in_memory_test_db:commit', 'in_memory_test_db:close']
  All Chapter 006 Example 003 checks passed.
  ```
- **محدودیت‌ها**: نشست دیتابیس را در حافظه شبیه‌سازی می‌کند؛ یکپارچه‌سازی واقعی با SQLAlchemy 2.0 در فصل پایگاه داده آموزش داده می‌شود.

---

## ۷. اشتباهات رایج و تله‌ها

1. **بلعیدن استثنا در وابستگی `yield`**: نوشتن `except Exception: session.rollback()` *بدون* `raise` باعث پنهان شدن خطا یا بروز خطای `500` در ژنراتور می‌شود. پس از `rollback()` حتماً `raise` کنید.
2. **فراموش کردن پاک‌سازی `app.dependency_overrides`**: باقی ماندن overrideها موجب می‌شود تست‌های بعدی ناخواسته روی ماک اجرا شوند.
3. **اشتباه گرفتن `Depends(MyClass)` با `Depends(MyClass())`**:
   - `Depends(MyClass)` از FastAPI می‌خواهد در هر درخواست `MyClass.__init__(...)` را با پارامترهای HTTP صدا بزند.
   - `Depends(MyClass(config=...))` از FastAPI می‌خواهد در هر درخواست متد `__call__(...)` آن نمونه را فراخوانی کند.
4. **تصور اشتباه درباره کش بین درخواست‌ها**: `use_cache=True` فقط *درون یک درخواست* کش می‌کند. برای کش بین درخواست‌ها (مثل تنظیمات یا کلیدهای JWKS) از `functools.lru_cache` یا `app.state` در Lifespan استفاده کنید.

---

## ۸. تمرین‌های عملی

1. **وابستگی چندمستأجری (Multi-Tenant)**: یک وابستگی `get_tenant_id(x_tenant_id: Annotated[str, Header()]) -> str` به مثال ۰۰۱ اضافه کنید و آن را در `read_audit_logs` تزریق نمایید تا خروجی شامل `"tenant_id"` باشد.
2. **جایگزینی یک زیر-وابستگی ریشه**: در مثال ۰۰۲ با `app.dependency_overrides[generate_request_token] = lambda: "fixed-test-token"` بررسی کنید که جایگزینی گره ریشه به‌طور خودکار بر هر دو شاخه `get_audit_context` و `get_billing_context` اثر می‌گذارد.
3. **وابستگی `yield` ناهمگام (Async)**: تابع `get_db_session` در مثال ۰۰۳ را به یک ژنراتور ناهمگام (`async def` با نوع `AsyncIterator[FakeTransactionSession]`) تبدیل کنید و تأیید نمایید که هر سه سناریوی چرخه حیات همچنان با موفقیت پاس می‌شوند.

---

[→ قبلی: فصل ۰۰۵](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_Persian.md) | [بعدی: فصل ۰۰۷ — همزمانی Async، تسک‌های پس‌زمینه و Lifespan ←](../007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_Persian.md)

</div>
