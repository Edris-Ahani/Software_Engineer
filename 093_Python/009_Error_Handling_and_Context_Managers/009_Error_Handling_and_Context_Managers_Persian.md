<div dir="rtl">

# فصل ۰۰۹: مدیریت خطا و Context Managerها (Error Handling and Context Managers)

> **زبان:** فارسی | [English](009_Error_Handling_and_Context_Managers_English.md)  
> **ناوبری:** [فهرست دوره](../README_Persian.md) | [← فصل ۰۰۸: فایل‌ها، سریال‌سازی و مسیرها](../008_Files_Serialization_and_Paths/008_Files_Serialization_and_Paths_Persian.md) | [فصل ۰۱۰: برنامه‌نویسی شیءگرا →](../010_Object_Oriented_Programming/010_Object_Oriented_Programming_Persian.md)

---

## ۱. سلسله‌مراتب استثناها و طراحی خطاهای دامنه (Custom Exceptions)

خطاها در پایتون اشیایی هستند که زیرمجموعه کلاس پایه `BaseException` سازمان‌دهی شده‌اند:

```text
BaseException
├── SystemExit           (raised by sys.exit())
├── KeyboardInterrupt    (raised by Ctrl+C)
├── GeneratorExit        (raised when a generator closes)
└── Exception            <-- Inherit ALL application exceptions from here!
    ├── ValueError
    ├── TypeError
    ├── LookupError (KeyError, IndexError)
    ├── OSError (FileNotFoundError, PermissionError, TimeoutError)
    └── RuntimeError
```

**قانون طلایی:** هرگز در کدهای عادی اپلیکیشن از `except:` خالی یا `except BaseException:` استفاده نکنید؛ این کار `KeyboardInterrupt` (کلید Ctrl+C) و `SystemExit` را می‌بلعد و متوقف کردن برنامه را مختل می‌کند. تمامی استثناهای سفارشی را از `Exception` ارث‌بری کنید.

### طراحی سلسله‌مراتب خطای دامنه

یک استثنای پایه برای ماژول یا زیرسیستم خود تعریف کنید (مانند `BillingError(Exception)`) و خطاهای دقیق‌تر را از آن مشتق کنید (`InvalidAmountError`، `AccountNotFoundError`، `InsufficientFundsError`). به این ترتیب، فراخواننده می‌تواند برای بازیابی دقیق، یک زیرکلاس خاص را بگیرد یا در لایه مرزی تمام خطاهای آن دامنه را یکجا با `BillingError` مدیریت کند.

---

## ۲. ساختار کامل `try / except / else / finally`

هر بخش در دستور `try` نقش مشخصی دارد:

- **`try`**: این بلوک را تا حد ممکن **محدود و کوتاه** نگه دارید و فقط خطی را درون آن بگذارید که احتمال پرتاب خطای مورد انتظار را دارد تا باگ‌های نامرتبط به‌اشتباه شکار نشوند.
- **`except SpecificError as exc`**: تنها زمانی اجرا می‌شود که استثنای منطبق درون `try` رخ دهد.
- **`else`**: تنها زمانی اجرا می‌شود که بلوک `try` **بدون هیچ خطایی** به پایان برسد. قرار دادن منطق مسیر موفق در `else` جلوگیری می‌کند از اینکه خطاهای مسیر موفق به‌اشتباه توسط `except` قبلی گرفته شوند.
- **`finally`**: **همیشه** اجرا می‌شود (چه در موفقیت، چه هنگام بروز خطای مدیریت‌شده یا مدیریت‌نشده، و حتی پس از `return`/`break`) تا پاک‌سازی منابع تضمین گردد.

### زنجیره‌سازی استثناها: `raise ... from exc` در برابر `raise ... from None`

هنگام تبدیل یک خطای سطح پایین به یک خطای دامنه (مثلاً تبدیل `ValueError` به `InvalidAmountError`):

- **`raise InvalidAmountError("...") from exc`**: ویژگی `__cause__ = exc` را تنظیم می‌کند و هر دو Traceback را برای ردیابی ریشه مشکل حفظ می‌نماید.
- **`raise AccountNotFoundError("...") from None`**: با تنظیم `__suppress_context__ = True`، جزئیات مزاحم و سطح پایین پیاده‌سازی (مثل یک `KeyError` داخلی) را عمداً از خروجی خطای کاربر پنهان می‌کند.

### الگوی EAFP در برابر LBYL

- **LBYL (قبل از پریدن نگاه کن):** ابتدا پیش‌شرط‌ها را بررسی می‌کنید (`if key in d and d[key].isdigit(): ...`). در عملیات فایل و شبکه مستعد شرایط رقابتی (TOCTOU) است و اغلب حالت‌های مرزی (مثل اعداد منفی در `.isdigit()`) را از دست می‌دهد.
- **EAFP (بخشش خواستن آسان‌تر از اجازه گرفتن است):** عملیات را مستقیماً در یک `try/except` محدود انجام می‌دهید (`try: return int(d[key]) except (KeyError, ValueError): ...`). این سبک در پایتون کاملاً رایج و استاندارد است و از پایتون ۳.۱۱ به بعد ورود به بلوک `try` در حالت بدون خطا تقریباً هیچ سربار اجرایی ندارد.

---

## ۳. مدیرهای زمینه (Context Managers) و پروتکل `with`

یک **Context Manager** اجرای قطعی عملیات آماده‌سازی (Setup) و پاک‌سازی (Teardown) را پیرامون یک بلوک کد تضمین می‌کند؛ حتی اگر خطا رخ دهد یا تابع زودتر `return` کند. فایل‌ها، قفل‌ها، تراکنش‌های دیتابیس، سوکت‌های شبکه و پوشه‌های موقت همگی بر همین پروتکل تکیه دارند.

### Context Manager مبتنی بر کلاس (`__enter__` / `__exit__`)

```python
class ManagedResource:
    def __enter__(self):
        # Acquire resource and return the bound object (`as target`)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        # Always runs when exiting the `with` block
        # Return True to suppress the exception; False/None to propagate it
        return False
```

اگر درون بدنه `with` خطایی رخ دهد، پایتون سه‌تایی `(exc_type, exc_val, exc_tb)` را به `__exit__` ارسال می‌کند. برگرداندن مقدار نادرست (`False` یا `None`) اجازه می‌دهد خطا به‌طور طبیعی به بیرون منتشر شود (رفتار مطلوب در اکثریت قریب‌به‌اتفاق موارد). برگرداندن `True` خطا را خنثی و سرکوب می‌کند و فقط باید در ابزارهای تخصصی مثل `contextlib.suppress` استفاده شود.

### Context Manager مبتنی بر جنراتور (`@contextlib.contextmanager`)

برای سناریوهای ساده راه‌اندازی و پاک‌سازی، دکوریتور `@contextlib.contextmanager` یک تابع جنراتور تک-`yield` را به Context Manager کامل تبدیل می‌کند:

```python
from contextlib import contextmanager

@contextmanager
def temporary_flag(state: dict[str, bool], key: str):
    previous = state.get(key, False)
    state[key] = True
    try:
        yield state
    finally:
        state[key] = previous
```

**نکته حیاتی:** همیشه دستور `yield` را داخل `try ... finally` (یا `try ... except ... else`) قرار دهید! اگر در بدنه `with` استثنایی رخ دهد، پایتون آن را دقیقاً در محل `yield` تزریق می‌کند؛ بدون `try/finally` کد پاک‌سازیِ بعد از `yield` هرگز اجرا نخواهد شد.

---

## ۴. مدیریت پویای منابع با `contextlib.ExitStack` و `suppress`

وقتی تعداد منابع از قبل مشخص است می‌توانید بنویسید `with open(a) as fa, open(b) as fb:`. اما وقتی تعداد منابع **در زمان اجرا مشخص می‌شود** (مثلاً باز کردن فهرستی با $N$ فایل یا قفل کردن شرطی منابع)، از **`contextlib.ExitStack`** استفاده کنید:

- `stack.enter_context(cm)`: وارد `cm` شده و متد `__exit__` آن را در پشته ثبت می‌کند.
- `stack.callback(fn, *args)`: هر تابع پاک‌سازی دلخواه را در پشته ثبت می‌کند.
- **پاک‌سازی دقیق LIFO**: تمام منابع و کالبک‌ها به ترتیب معکوس (آخرین ورودی، اولین خروجی) بسته می‌شوند؛ حتی اگر باز کردن منبع چهارم با خطا شکست بخورد، منابع ۳، ۲ و ۱ به‌صورت تضمینی بسته خواهند شد.
- **`contextlib.suppress(*exceptions)`**: جایگزینی خوانا برای الگوی تکراری `try: path.unlink() except FileNotFoundError: pass` است: `with suppress(FileNotFoundError): path.unlink()`.

---

## ۵. مثال‌های قابل اجرا

### مثال ۱: [`001_custom_exceptions_and_chaining.py`](examples/001_custom_exceptions_and_chaining.py)
- **هدف:** نمایش سلسله‌مراتب خطاهای دامنه (`BillingError` و زیرکلاس‌ها)، ترتیب اجرای کامل `try/except/else/finally`، تفاوت `raise ... from exc` با `from None` و مقایسه عملی EAFP و LBYL روی رشته‌های عددی منفی.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/001_custom_exceptions_and_chaining.py`
  - لینوکس/مک: `python3 009_Error_Handling_and_Context_Managers/examples/001_custom_exceptions_and_chaining.py`
- **ورودی:** ندارد (چهار سناریوی صورتحساب و دو سناریوی خواندن تنظیمات را اجرا می‌کند).
- **خلاصه خروجی مورد انتظار:** نمایش یک تراکنش موفق (`new balance=$74.50`)، سه خطای دامنه مدیریت‌شده با چاپ `__cause__` و `__suppress_context__`، اجرای همیشگی لاگ ممیزی در `finally`، و تبدیل موفق `"-1"` توسط EAFP در حالی که LBYL با `.isdigit()` به مقدار پیش‌فرض `3` برمی‌گردد.
- **محدودیت‌های مهم:** از دیکشنری درون‌حافظه‌ای به‌جای پایگاه داده تراکنشی استفاده شده است.

### مثال ۲: [`002_context_managers_class_and_decorator.py`](examples/002_context_managers_class_and_decorator.py)
- **هدف:** پیاده‌سازی کلاس `ExecutionTimer` (`__enter__`/`__exit__`) برای اندازه‌گیری زمان اجرا و وضعیت موفقیت/شکست، در کنار دکوریتور `@contextmanager` برای `dict_transaction` با قابلیت Commit و Rollback.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/002_context_managers_class_and_decorator.py`
  - لینوکس/مک: `python3 009_Error_Handling_and_Context_Managers/examples/002_context_managers_class_and_decorator.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** چاپ زمان اجرای `sum-of-squares`، تایید Commit تغییرات روی `inventory` (`{'apples': 7, 'oranges': 5, 'bananas': 12}`)، و سپس پرتاب `ValueError` در تراکنش دوم و اثبات بازگشت دقیق دیکشنری به وضعیت پیش از خطا.
- **محدودیت‌های مهم:** متد `store.copy()` کپی سطحی انجام می‌دهد؛ برای اشیای تغییرپذیر تودرتو نیاز به `copy.deepcopy()` است.

### مثال ۳: [`003_exit_stack_and_cleanup.py`](examples/003_exit_stack_and_cleanup.py)
- **هدف:** باز کردن هم‌زمان تعداد پویایی از فایل‌ها با `contextlib.ExitStack` و ادغام آن‌ها، نمایش ترتیب دقیق پاک‌سازی LIFO (`['resource-3', 'resource-2', 'resource-1']`) هنگام بروز خطا، و استفاده از `contextlib.suppress(FileNotFoundError)`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/003_exit_stack_and_cleanup.py`
  - لینوکس/مک: `python3 009_Error_Handling_and_Context_Managers/examples/003_exit_stack_and_cleanup.py`
- **ورودی:** ندارد (فایل‌های موقت را خودکار ساخته و حذف می‌کند).
- **خلاصه خروجی مورد انتظار:** ادغام ۳ فایل در ۶ خط پیشونددار، اجرای کالبک پاک‌سازی، چاپ ترتیب LIFO در زمان خطا، و نادیده گرفتن ایمن حذف فایل ناموجود.
- **محدودیت‌های مهم:** باز کردن هم‌زمان هزاران فایل ممکن است به سقف توصیف‌گرهای فایل سیستم‌عامل (`ulimit -n`) برخورد کند؛ جز در صورت نیاز به دسترسی هم‌زمان، فایل‌ها را به‌صورت ترتیبی پردازش کنید.

---

## ۶. اشتباهات رایج و دام‌ها

1. **بلعیدن بی‌صدای خطاها (`except Exception: pass`):** باگ‌های واقعی را پنهان کرده و خطایابی را غیرممکن می‌سازد. همیشه استثنای دقیق را بگیرید و حداقل آن را لاگ کنید.
2. **استفاده از `return` درون `finally`:** وجود `return` یا `break` در بلوک `finally` هر استثنای در حال انتشار از `try`/`except` را بی‌صدا نابود می‌کند! هرگز درون `finally` دستور `return` ننویسید.
3. **فراموش کردن `try/finally` دور `yield` در `@contextmanager`:** هنگام بروز خطا درون بدنه `with` باعث نشت منابع (Resource Leak) می‌شود.
4. **استفاده از `assert` برای اعتبارسنجی ورودی کاربر:** دستورات `assert` هنگام اجرای پایتون با فلگ `-O` به‌طور کامل حذف می‌شوند. برای اعتبارسنجی همیشه `ValueError` یا `TypeError` پرتاب کنید.
5. **پرتاب مجدد با `raise exc` به‌جای `raise` خالی:** درون بلوک `except`، نوشتن `raise` خالی ردپای اصلی خطا (Traceback) را بدون افزودن فریم اضافی حفظ می‌کند.

---

## ۷. تمرین‌های کوتاه

1. **مدیر پوشه کاری موقت:** یک `@contextmanager` به نام `working_directory(path: Path)` بنویسید که مسیر فعلی `Path.cwd()` را ذخیره کند، با `os.chdir(path)` تغییر مسیر دهد، `yield` کند و در `finally` حتی در صورت وقوع خطا به مسیر اصلی برگردد.
2. **پارسر پیکربندی با زنجیره‌سازی خطا:** دو استثنای `ConfigError(Exception)` و `MissingSettingError(ConfigError)` تعریف کنید. تابعی بنویسید که فایل JSON را بخواند و خطاهای `FileNotFoundError` و `json.JSONDecodeError` را با `raise ... from exc` به `ConfigError` تبدیل کند و کلیدهای گمشده را با `from None` به `MissingSettingError` نگاشت دهد.
3. **مقایسه‌گر چندفایلی با `ExitStack`:** با دریافت لیستی از $N$ مسیر فایل هم‌طول، با کمک `ExitStack` و `zip(*readers)` سطر $k$-ام تمام فایل‌ها را هم‌زمان بخوانید و شماره سطرهایی را که بین فایل‌ها اختلاف دارند گزارش کنید.

</div>
