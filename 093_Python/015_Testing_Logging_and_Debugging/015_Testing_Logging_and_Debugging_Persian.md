<div dir="rtl">

# فصل ۰۱۵: تست‌نویسی، لاگ‌گیری (Logging) و اشکال‌زدایی (Debugging)

**زبان:** فارسی | [English](./015_Testing_Logging_and_Debugging_English.md)  
**مسیر یابی:** [فهرست دوره](../README_Persian.md) | [← فصل قبلی: فصل ۰۱۴ — همزمانی، موازی‌سازی و Asyncio](../014_Concurrency_Parallelism_and_Asyncio/014_Concurrency_Parallelism_and_Asyncio_Persian.md) | [فصل بعدی: فصل ۰۱۶ — کتابخانه استاندارد و پایگاه داده SQLite →](../016_Standard_Library_and_Database_SQLite/016_Standard_Library_and_Database_SQLite_Persian.md)

---

## ۱. تست‌نویسی خودکار: `unittest`، شبیه‌سازی (Mocking) و `pytest`

نرم‌افزار قابل اعتماد به تست دستی با `print()` متکی نیست. پایتون به‌صورت توکار ماژول **`unittest`** را در کتابخانه استاندارد ارائه می‌دهد (بدون وابستگی خارجی) و به‌طور کامل با **`pytest`** (استاندارد صنعتی اجرای تست در پایتون) سازگار است.

### ساختاردهی تمیز تست واحد (الگوی AAA)

هر تست استاندارد از سه بخش **Arrange – Act – Assert** پیروی می‌کند:
1. **Arrange (آماده‌سازی):** ساخت داده‌های ورودی و ایزوله‌سازی وابستگی‌های بیرونی (دیتابیس، درگاه پرداخت، ساعت سیستم).
2. **Act (اجرا):** فراخوانی دقیق یک رفتار تحت تست.
3. **Assert (بررسی نتیجه):** تأیید مقدار بازگشتی، استثنای پرتاب‌شده یا نحوه تعامل با وابستگی شبیه‌سازی‌شده.

### قابلیت‌های کلیدی `unittest`

- **چرخه حیات `unittest.TestCase`:** متدهای `setUp()` و `tearDown()` پیش و پس از *هر* متد تست اجرا می‌شوند؛ `setUpClass()` و `tearDownClass()` یک بار در سطح کلاس اجرا می‌گردند.
- **`self.subTest(...)`:** اجرای جدول تست‌های پارامتریک درون یک متد بدون اینکه با شکست اولین ردیف، بقیه ردیف‌ها متوقف شوند.
- **`self.assertRaises(ValueError)`:** بررسی اینکه ورودی‌های نامعتبر استثنای دامنه مورد انتظار را تولید می‌کنند.
- **ایزوله‌سازی وابستگی‌ها با `unittest.mock`:**
  - **`Mock()` / `MagicMock()`:** جایگزینی وابستگی‌های تزریق‌شده (مثل پروتکل `PaymentGateway`) و بررسی فراخوانی‌ها با `assert_called_once_with(...)` یا `assert_not_called()`.
  - **`@patch("module_where_used.symbol")`:** جایگزینی موقت یک تابع یا کلاس سطح ماژول در طول تست. **قانون طلایی `patch`:** همیشه نماد را *در همان ماژولی که استفاده می‌شود* پچ کنید، نه جایی که ابتدا تعریف شده است!

### رابطه `pytest` با همین مفاهیم

در پروژه‌های واقعی، **`pytest`** (قابل نصب با `pip install pytest`) می‌تواند تست‌های `unittest.TestCase` را مستقیماً اجرا کند و در عین حال امکان نوشتن تست‌های ساده با `assert` بومی، `@pytest.mark.parametrize` و فیکسچرها را می‌دهد:

```python
# pytest style (requires installing pytest)
import pytest


@pytest.mark.parametrize("price,discount,expected", [(1000, 10, 900), (500, 100, 0)])
def test_discount(price: int, discount: int, expected: int) -> None:
    assert calculate_discounted_price(price, discount) == expected
```

---

## ۲. لاگ‌گیری استاندارد محیط تولید با `logging` و `contextvars`

استفاده از `print()` فقط برای اسکریپت‌های موقت مناسب است، نه برای کتابخانه‌ها یا سرویس‌های بک‌اند. ماژول استاندارد **`logging`** چهار مسئولیت را از هم جدا می‌کند: *چه چیزی* رخ داده (Logger)، *کجا* ذخیره شود (Handler)، *کدام* رویدادها عبور کنند (Level و Filter) و *چه قالبی* داشته باشند (Formatter).

### معماری ماژول `logging` در پایتون

- **لاگرهای سلسله‌مراتبی:** نام‌گذاری لاگرها با مسیر ماژول جداشده با نقطه (`logging.getLogger(__name__)` یا `app.orders` و `app.payments`) ساختار درختی می‌سازد و رکوردها به‌طور خودکار به لاگر والد منتشر (Propagate) می‌شوند.
- **سطوح لاگ (به‌ترتیب اهمیت):** `DEBUG (10)` < `INFO (20)` < `WARNING (30)` < `ERROR (40)` < `CRITICAL (50)`.
- **قانون کتابخانه‌ها:** کدهای کتابخانه‌ای فقط باید لاگر بسازند (`logging.getLogger(__name__)`) و **هرگز** هندلر اضافه نکنند یا `logging.basicConfig()` را سراسری صدا نزنند؛ تنظیم هندلر و فرمت وظیفه نقطه ورود برنامه اصلی است.
- **فرمت‌دهی تنبل (Lazy Formatting):** در حلقه‌های پرتکرار، به‌جای f-string از `logger.info("Processed order %s for $%.2f", order_id, amount)` استفاده کنید تا در صورت غیرفعال بودن سطح لاگ، هزینه ساخت رشته پرداخت نشود.
- **لاگ ساختاری JSON + شناسه همبستگی (Correlation ID):** در میکروسرویس‌های تولیدی، جست‌وجوی لاگ‌های متنی ساده دشوار است. با نوشتن یک زیرکلاس `logging.Formatter` برای چاپ JSON تک‌خطی و نگهداری شناسه هر درخواست در **`contextvars.ContextVar`**، تمام لاگ‌های توابع تودرتو (و حتی تسک‌های `asyncio`) به‌صورت خودکار دارای `correlation_id` یکسان خواهند بود.
- **ثبت کامل Traceback خطاها:** درون بلوک `except` از `logger.exception("Payment failed")` (معادل `logger.error(..., exc_info=True)`) استفاده کنید تا پشته کامل خطا ذخیره شود.

---

## ۳. ابزارهای اشکال‌زدایی: `breakpoint()`، `pdb` و `faulthandler`

وقتی تست و لاگ برای یافتن یک باگ پیچیده کافی نیستند:

- **`breakpoint()` (پایتون ۳.۷ به بعد):** دقیقاً در همان خط وارد دیباگر تعاملی پایتون (`pdb`) می‌شود بدون نیاز به `import pdb`. در محیط CI می‌توانید همه آن‌ها را با `PYTHONBREAKPOINT=0` غیرفعال کنید.
- **دستورات ضروری `pdb`:**
  - `n` (خط بعدی)، `s` (ورود به داخل تابع)، `c` (ادامه اجرا)، `r` (ادامه تا پایان تابع فعلی)
  - `p expr` / `pp expr` (ارزیابی و چاپ زیبای عبارت)
  - `l` (نمایش کد اطراف خط فعلی)، `w` (نمایش پشته فراخوانی)، `q` (خروج)
- **`faulthandler`:** در زمان رخداد خطاهای سطح C (مانند `SIGSEGV`) یا قفل شدن برنامه (`faulthandler.dump_traceback_later(30)`) پشته تمام نخ‌ها را چاپ می‌کند.

---

## ۴. اندازه‌گیری کارایی و حافظه: `perf_counter`، `cProfile` و `tracemalloc`

هرگز بدون اندازه‌گیری بهینه‌سازی نکنید — **ابتدا بسنجید**.

1. **زمان دقیق اجرا (`time.perf_counter()`):** از دقیق‌ترین ساعت یکنواخت (Monotonic) سیستم‌عامل استفاده می‌کند و تحت تأثیر تغییر ساعت سیستم قرار نمی‌گیرد. هرگز با `time.time()` بنچمارک نگیرید.
2. **پروفایلینگ CPU در سطح تابع (`cProfile` + `pstats`):** تعداد فراخوانی، زمان خالص خود تابع (`tottime`) و زمان تجمعی با زیرتوابع (`cumtime`) را ثبت می‌کند. علاوه بر استفاده برنامه‌نویسی (مثال ۰۰۳)، از خط فرمان نیز قابل اجراست:
   ```bash
   # Windows
   cmd /c py -3.12 -m cProfile -s cumulative my_script.py
   ```
3. **پروفایلینگ حافظه هیپ (`tracemalloc`):** میزان حافظه جاری و اوج مصرف (`current, peak = tracemalloc.get_traced_memory()`) را اندازه می‌گیرد و با مقایسه اسنپ‌شات‌ها (`take_snapshot().compare_to(...)`) نشت حافظه (Memory Leak) را ردیابی می‌کند.

---

## ۵. مثال‌های قابل اجرا

تمامی مثال‌ها فقط از کتابخانه استاندارد استفاده می‌کنند و روی پایتون ۳.۱۰ و ۳.۱۲ اجرا می‌شوند.

### مثال ۰۰۱: [001_unittest_and_mocking.py](./examples/001_unittest_and_mocking.py)
- **هدف:** نمایش مجموعه کامل تست واحد خوداجرا با `unittest.TestCase`، `setUp`، `subTest`، `assertRaises`، تزریق وابستگی با `Mock` و جایگزینی تابع بیرونی با `@patch`.
- **اجرا در ویندوز:** `cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/001_unittest_and_mocking.py`
- **اجرا در لینوکس/مک:** `python3 015_Testing_Logging_and_Debugging/examples/001_unittest_and_mocking.py`
- **ورودی:** کلاس `BillingService` و ۵ متد تست درونی.
- **خلاصه خروجی مورد انتظار:** اجرای هر ۵ تست با جزئیات (`Ran 5 tests ... OK`) و تأیید صفر خطا و صفر شکست.
- **محدودیت‌ها:** برای سهولت اجرا همه تست‌ها در یک فایل آمده‌اند؛ در پروژه‌های چندفایلی تست‌ها را در پوشه `tests/` بگذارید و با `py -3.12 -m unittest discover -s tests -v` یا `pytest` اجرا کنید.

### مثال ۰۰۲: [002_structured_logging_setup.py](./examples/002_structured_logging_setup.py)
- **هدف:** پیکربندی لاگرهای سلسله‌مراتبی (`app.orders` و `app.payments`) با `JsonLogFormatter` سفارشی، `StreamHandler`، فیلتر سطح لاگ، `correlation_id` مبتنی بر `contextvars` و ثبت کامل Traceback با `logger.exception`.
- **اجرا در ویندوز:** `cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/002_structured_logging_setup.py`
- **اجرا در لینوکس/مک:** `python3 015_Testing_Logging_and_Debugging/examples/002_structured_logging_setup.py`
- **ورودی:** دو درخواست سفارش شبیه‌سازی‌شده (یک سفارش با مبلغ بالا که `WARNING` می‌زند و یک سفارش با مبلغ منفی که `ERROR` و Traceback ثبت می‌کند).
- **خلاصه خروجی مورد انتظار:** چاپ خطوط JSON معتبر شامل `timestamp`، `level`، `logger`، `correlation_id`، `message`، فیلدهای ساختاری و Traceback استثنا، همراه با فیلتر شدن پیام‌های `DEBUG`.
- **محدودیت‌ها:** خروجی روی `stdout` چاپ می‌شود؛ در محیط تولید می‌توانید از `RotatingFileHandler` یا ارسال JSON به سامانه متمرکز (ELK، Loki، CloudWatch) استفاده کنید.

### مثال ۰۰۳: [003_profiling_time_and_memory.py](./examples/003_profiling_time_and_memory.py)
- **هدف:** مقایسه الگوریتم تکراری‌یاب $O(n^2)$ با $O(n)$ توسط `time.perf_counter()` و `cProfile` + `pstats`، و سپس مقایسه اوج مصرف حافظه لیست صد هزارتایی با مولد تنبل (Generator) توسط `tracemalloc`.
- **اجرا در ویندوز:** `cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/003_profiling_time_and_memory.py`
- **اجرا در لینوکس/مک:** `python3 015_Testing_Logging_and_Debugging/examples/003_profiling_time_and_memory.py`
- **ورودی:** داده‌های عددی تولیدشده در حافظه (۱٬۲۰۰ و ۱۰۰٬۰۰۰ عضو).
- **خلاصه خروجی مورد انتظار:** برتری بیش از ۳۰ برابری الگوریتم $O(n)$، نمایش گلوگاه‌های `cProfile` مرتب‌شده بر اساس زمان تجمعی، و مصرف حافظه کمتر از ۱ کیلوبایت برای Generator در برابر ~۳٬۹۰۰ کیلوبایت برای لیست.
- **محدودیت‌ها:** `tracemalloc` تنها تخصیص‌های حافظه سطح پایتون را ردیابی می‌کند (حافظه تخصیص‌یافته مستقیم با `malloc` در اکستنشن‌های C را نمی‌شمارد).

---

## ۶. اشتباهات رایج و تله‌ها

1. **پچ کردن مسیر اشتباه در `@patch`:** اگر `service.py` خط `from rates import fetch_rate` دارد، باید `"service.fetch_rate"` را پچ کنید، نه `"rates.fetch_rate"` را.
2. **ماک کردن بیش‌ازحد جزئیات پیاده‌سازی داخلی:** ماک کردن متدهای خصوصی باعث شکننده شدن تست‌ها هنگام Refactoring می‌شود؛ فقط مرزهای بیرونی (شبکه، دیتابیس، ساعت، دیسک) را ماک کنید.
3. **چاپ تکراری خطوط لاگ:** افزودن مکرر هندلر به یک لاگر یا فراموش کردن `propagate = False` هنگام وجود هندلر روی لاگر ریشه باعث تکرار ۲ یا چند برابری هر پیام می‌شود.
4. **از دست دادن Traceback در لاگ خطا:** نوشتن `logger.error(f"Failed: {e}")` پشته فراخوانی را پاک می‌کند؛ همیشه داخل `except` از `logger.exception(...)` استفاده کنید.
5. **بنچمارک با `time.time()` به‌جای `time.perf_counter()`:** `time.time()` دقت کمتری دارد و با همگام‌سازی NTP ممکن است به عقب بپرد.
6. **جا گذاشتن `breakpoint()` در کد نهایی:** پیش از کامیت کردن همیشه دیباگرها را حذف کنید یا در CI متغیر `PYTHONBREAKPOINT=0` تنظیم نمایید.

---

## ۷. تمرین‌های کوتاه

1. **تست منطق وابسته به زمان:** کلاسی به‌نام `TokenValidator` بنویسید که یک تابع ساعت قابل تزریق `clock: Callable[[], float]` (پیش‌فرض `time.time`) دریافت کند و توکن‌های قدیمی‌تر از ۶۰ ثانیه را رد نماید. تست‌های `unittest` را بدون استفاده از `time.sleep()` بنویسید.
2. **افزودن هندلر فایل فقط برای خطاها:** مثال ۰۰۲ را طوری گسترش دهید که یک `logging.FileHandler` (درون `tempfile.TemporaryDirectory`) با سطح `WARNING` نیز اضافه شود تا کنسول پیام‌های `INFO+` را ببیند و فایل فقط لاگ‌های `WARNING` و `ERROR` را ثبت کند.
3. **مقایسه اسنپ‌شات حافظه:** اسکریپت کوتاهی با `tracemalloc.take_snapshot()` بنویسید که پیش و پس از افزودن ۵۰٬۰۰۰ رشته به یک لیست اسنپ‌شات بگیرد و با `snapshot2.compare_to(snapshot1, "lineno")` سه خط پرمصرف حافظه را چاپ کند.

</div>
