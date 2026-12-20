<div dir="rtl">

# فصل ۰۰۷: ماژول‌ها، پکیج‌ها و محیط‌های مجازی (Modules, Packages, and Environments)

> **زبان:** فارسی | [English](007_Modules_Packages_and_Environments_English.md)  
> **ناوبری:** [فهرست دوره](../README_Persian.md) | [← فصل ۰۰۶: توابع، حوزه دید و Closureها](../006_Functions_Scope_and_Closures/006_Functions_Scope_and_Closures_Persian.md) | [فصل ۰۰۸: فایل‌ها، سریال‌سازی و مسیرها →](../008_Files_Serialization_and_Paths/008_Files_Serialization_and_Paths_Persian.md)

---

## ۱. چرا ماژولار بودن و ایزوله‌سازی محیط حیاتی است؟

وقتی یک برنامه پایتونی از یک اسکریپت ساده بزرگ‌تر می‌شود، نگهداری تمام توابع و کلاس‌ها در یک فایل باعث تداخل نام‌ها، وابستگی‌های درهم‌تنیده و دشواری شدید در تست‌پذیری می‌شود. پایتون مشکل سازمان‌دهی کد را با **ماژول‌ها (Modules)** (فایل‌های تکی `.py`) و **پکیج‌ها (Packages)** (پوشه‌های شامل ماژول‌ها) حل می‌کند و مشکل تداخل نسخه‌های کتابخانه‌ها بین پروژه‌های مختلف را با **محیط‌های مجازی (Virtual Environments)** و استانداردهای مدرن بسته‌بندی (`pyproject.toml`، فایل‌های قفل یا Lockfile، `pip` و `uv`) مدیریت می‌نماید.

در مهندسی نرم‌افزار واقعی، درک عمیق سیستم `import` پایتون و ابزارهای مدیریت محیط، بسیاری از خطاهای آزاردهنده روزمره مانند `ModuleNotFoundError`، ایمپورت چرخه‌ای (Circular Import)، سایه‌اندازی روی ماژول‌های استاندارد (Shadowing) و اختلاف وابستگی بین سیستم توسعه‌دهنده و سرور را ریشه‌کن می‌کند.

---

## ۲. سیستم `import` پایتون در پس‌زمینه چگونه کار می‌کند؟

وقتی پایتون دستوری مانند `import math` یا `from mypkg.utils import parse` را اجرا می‌کند، یک زنجیره کاملاً مشخص را طی می‌کند:

1. **بررسی کش ماژول‌ها (`sys.modules`)**: پایتون ابتدا نام کامل ماژول را در دیکشنری سراسری `sys.modules` جست‌وجو می‌کند. اگر وجود داشت، دقیقاً همان آبجکت ماژول کش‌شده را برمی‌گرداند و دیگر فایل را از دیسک نمی‌خواند یا کد سطح بالای آن را دوباره اجرا نمی‌کند.
2. **جست‌وجو در یابنده‌ها (`sys.meta_path`)**: اگر ماژول در کش نبود، پایتون به ترتیب یابنده‌های داخلی، ماژول‌های منجمد (Frozen) و `PathFinder` (که مسیرهای `sys.path` را پیمایش می‌کند) بررسی می‌کند.
3. **ترتیب جست‌وجو در `sys.path`**:
   - پوشه اسکریپت در حال اجرا (یا پوشه کاری فعلی در حالت تعاملی؛ در صورت اجرا با فلگ `-I` یا `-P` حذف می‌شود).
   - پوشه‌های تعریف‌شده در متغیر محیطی `PYTHONPATH`.
   - پوشه‌های کتابخانه استاندارد پایتون (Standard Library).
   - پوشه‌های `site-packages` کتابخانه‌های نصب‌شده (ابتدا محیط مجازی فعال).
4. **ساخت، ثبت در کش و اجرا**: پایتون یک آبجکت ماژول خالی می‌سازد، آن را **پیش از اجرای بدنه ماژول** داخل `sys.modules` قرار می‌دهد (برای جلوگیری از بازگشت بی‌نهایت در ایمپورت‌های چرخه‌ای)، و سپس کد ماژول را از بالا به پایین اجرا می‌کند.

### ویژگی‌های کلیدی هر ماژول

هر ماژول بارگذاری‌شده در پایتون یک آبجکت معمولی از نوع `types.ModuleType` است و فراداده‌های زیر را دارد:

| ویژگی (Attribute) | معنا و کاربرد |
| :--- | :--- |
| `__name__` | نام کامل ماژول (مثل `"mypkg.calculator"`) یا `"__main__"` زمانی که فایل مستقیماً اجرا شود. |
| `__file__` | مسیر فایل `.py` (یا فایل کامپایل‌شده `.so`/`.pyd`) روی دیسک (در ماژول‌های داخلی C مثل `sys` وجود ندارد). |
| `__package__` | نام پکیج والد برای حل کردن ایمپورت‌های نسبی (برای اسکریپت‌های سطح بالا `""` یا `None`). |
| `__doc__` | اولین رشته متنی ابتدای ماژول (Docstring ماژول). |
| `__all__` | لیست اختیاری از نام‌های عمومی که در `from module import *` صادر می‌شوند و IDEها و لینترها نیز به آن استناد می‌کنند. |

### گارد `if __name__ == "__main__":`

کدهای سطح بالای یک فایل هم هنگام اجرای مستقیم (`python app.py`) و هم هنگام ایمپورت شدن (`import app`) اجرا می‌شوند. قرار دادن کد اجرایی اسکریپت درون شرط `if __name__ == "__main__":` تضمین می‌کند که ایمپورت کردن ماژول برای استفاده مجدد یا اجرای تست واحد، باعث اثرات جانبی ناخواسته (مثل بالا آوردن سرور یا نوشتن فایل) نشود.

```python
def compute_tax(amount: float, rate: float = 0.08) -> float:
    return round(amount * rate, 2)


def main() -> None:
    print(f"Tax on $100: ${compute_tax(100.0):.2f}")


if __name__ == "__main__":
    main()
```

### ایمپورت پویا (Dynamic Import) با `importlib`

به‌جای فراخوانی مستقیم تابع سطح پایین `__import__()`، از `importlib.import_module()` برای بارگذاری پلاگین‌ها یا بک‌اندهای اختیاری استفاده کنید و با `importlib.util.find_spec()` بررسی کنید که آیا یک پکیج نصب شده است بدون آنکه کد سطح بالای آن را اجرا کنید:

```python
import importlib
import importlib.util

if importlib.util.find_spec("json") is not None:
    json_mod = importlib.import_module("json")
    print(json_mod.dumps({"status": "ok"}))
```

---

## ۳. پکیج‌ها، `__init__.py`، `__all__` و ایمپورت مطلق در برابر نسبی

یک **پکیج معمولی (Regular Package)** پوشه‌ای است که فایل `__init__.py` (همراه با زیرماژول‌ها و زیرپکیج‌های اختیاری) دارد. از پایتون ۳.۳ به بعد **پکیج‌های Namespace ضمنی** (PEP 420) بدون `__init__.py` نیز پشتیبانی می‌شوند که اجازه می‌دهند یک فضای نام میان چند بسته توزیع‌شده تقسیم شود؛ با این حال، در کتابخانه‌ها و اپلیکیشن‌های استاندارد تقریباً همیشه از `__init__.py` برای شفافیت و سازگاری کامل با ابزارها استفاده می‌شود.

```text
my_project/
├── pyproject.toml
├── src/
│   └── analytics/
│       ├── __init__.py       # Re-exports public API + defines __all__
│       ├── formatting.py     # Internal helper module
│       └── calculator.py     # Uses relative import: from .formatting import ...
└── tests/
    └── test_calculator.py
```

### کنترل رابط عمومی با `__init__.py` و `__all__`

یک فایل `__init__.py` تمیز نقش نما (Facade) دارد: مصرف‌کنندگان می‌توانند بنویسند `from analytics import average_report` بدون آنکه به ساختار فایل‌های داخلی وابسته شوند. تعریف `__all__ = ["average_report", "format_metric"]` سطح API عمومی را به‌صورت صریح مشخص می‌کند و رفتار ایمپورت‌های ستاره‌ای را محدود می‌سازد.

### ایمپورت مطلق (Absolute) در برابر نسبی (Relative)

- **ایمپورت مطلق** (`from analytics.formatting import format_metric`): صریح، قابل جست‌وجوی آسان و توصیه‌شده توسط PEP 8 در مرزهای سطح بالا.
- **ایمپورت نسبی** (`from .formatting import format_metric` یا `from ..core import Config`): بسیار مناسب در درون یک پکیج خودکفا تا در صورت تغییر نام پکیج والد، ارجاعات داخلی نشکنند. ایمپورت نسبی فقط وقتی کار می‌کند که ماژول به عنوان بخشی از یک پکیج اجرا شود (`python -m analytics.calculator`)، نه هنگام اجرای مستقیم فایل (`python src/analytics/calculator.py`).

### پیشگیری از ایمپورت چرخه‌ای (Circular Imports)

ایمپورت چرخه‌ای زمانی رخ می‌دهد که `a.py` در سطح بالا `b.py` را ایمپورت کند و `b.py` هم‌زمان نمادی از `a.py` را بخواهد که هنوز تعریف نشده است؛ نتیجه خطای `ImportError: cannot import name ... from partially initialized module` است.

راهکارهای مهندسی و استاندارد:
1. **استخراج پایه‌های مشترک** به یک ماژول سطح پایین‌تر `c.py` (وارونه‌سازی وابستگی) تا هم `a.py` و هم `b.py` فقط به `c.py` وابسته باشند.
2. **استفاده از `if TYPE_CHECKING:`** (از ماژول `typing`) به همراه `from __future__ import annotations` در مواردی که ایمپورت صرفاً برای Type Hint است.
3. **ایمپورت محلی داخل تابع** صرفاً به عنوان راه‌حل عملی نهایی زمانی که بازآرایی معماری ممکن نیست.

---

## ۴. محیط‌های مجازی، `pip`، `pyproject.toml`، `uv` و فایل‌های قفل (Lockfiles)

هرگز وابستگی‌های پروژه را در پایتون سراسری سیستم‌عامل نصب نکنید. هر پروژه باید محیط مجازی ایزوله خودش را با پوشه `site-packages` مستقل داشته باشد.

### محیط مجازی استاندارد `venv` + `pip`

ساخت و فعال‌سازی محیط ایزوله با ماژول استاندارد `venv`:

```bash
# Windows (Command Prompt)
cmd /c py -3.12 -m venv .venv
.venv\Scripts\activate
cmd /c python -m pip install --upgrade pip

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

همیشه `python -m pip install ...` را به `pip install ...` ترجیح دهید تا مطمئن شوید بسته‌ها دقیقاً برای همان مفسری نصب می‌شوند که قصد اجرایش را دارید.

### فراداده مدرن پروژه: `pyproject.toml`

بسته‌بندی مدرن پایتون (PEP 517، PEP 518 و PEP 621) فایل اعلامی `pyproject.toml` را جایگزین روش قدیمی `setup.py` کرده است. مرجع رسمی: [Python Packaging User Guide](https://packaging.python.org/).

```toml
[build-system]
requires = ["hatchling>=1.25"]
build-backend = "hatchling.build"

[project]
name = "analytics-toolkit"
version = "0.1.0"
description = "Lightweight metric reporting toolkit"
requires-python = ">=3.10"
dependencies = [
    "httpx>=0.27,<1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "ruff>=0.6",
]
```

استفاده از چیدمان `src/` (`src/analytics/...`) همراه با نصب ویرایشی (`python -m pip install -e ".[dev]"`) تضمین می‌کند که تست‌ها همیشه پکیج نصب‌شده را ایمپورت می‌کنند نه پوشه کاریِ نصب‌نشده را.

### جریان کاری سریع و مدرن با `uv` و Lockfileها

ابزار [`uv`](https://docs.astral.sh/uv/) (ساخته‌شده با زبان Rust توسط تیم Astral) مدیریت نسخه‌های پایتون، ساخت محیط مجازی، حل وابستگی‌ها و تولید فایل‌های قفل چندپلتفرمی (`uv.lock`) را با سرعتی ۱۰ تا ۱۰۰ برابر `pip` سنتی یکپارچه می‌کند.

- **محدودیت‌های بازه در `pyproject.toml`** (مانند `httpx>=0.27,<1.0`) بازه سازگاری پروژه را بیان می‌کنند.
- **فایل‌های قفل (Lockfiles)** مانند `uv.lock`، `poetry.lock` یا `requirements.lock` (دارای هش رمزنگاری) کل گراف وابستگی‌های مستقیم و غیرمستقیم را دقیقاً تثبیت می‌کنند تا محیط‌های CI، تست و پروداکشن کاملاً یکسان و تکرارپذیر باشند.

```bash
# Common uv workflow (see https://docs.astral.sh/uv/)
uv init my-app
uv add httpx
uv add --dev pytest ruff
uv sync --frozen
uv run pytest
```

---

## ۵. مثال‌های قابل اجرا

تمامی مثال‌های زیر تنها از کتابخانه استاندارد پایتون استفاده می‌کنند، روی پایتون ۳.۱۰ و ۳.۱۲ بدون خطا اجرا می‌شوند و هیچ فایل موقتی روی دیسک باقی نمی‌گذارند.

### مثال ۱: [`001_module_import_and_name_main.py`](examples/001_module_import_and_name_main.py)
- **هدف:** بررسی ویژگی‌های `__name__`، `__file__`، `__package__` و `__doc__`، نمایش یکسانی آبجکت کش‌شده در `sys.modules`، ایمپورت پویا از `statistics.mean` با `importlib.import_module()` و بررسی امن وجود پکیج اختیاری با `importlib.util.find_spec()`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 007_Modules_Packages_and_Environments/examples/001_module_import_and_name_main.py`
  - لینوکس/مک: `python3 007_Modules_Packages_and_Environments/examples/001_module_import_and_name_main.py`
- **ورودی:** ندارد (کاملاً خودکفا).
- **خلاصه خروجی مورد انتظار:** چاپ `__name__ == '__main__'`، تایید `math is sys.modules['math'] == True`، نمایش تعداد ویژگی‌های عمومی `statistics`، محاسبه `statistics.mean([10, 20, 30, 40]) -> 25` و گزارش وضعیت `not installed` برای پکیج فرضی ناموجود.
- **محدودیت‌های مهم:** تابع `importlib.reload()` برای ماژول‌های داخلی C کاربرد ندارد، زیرا اکستنشن‌های کامپایل‌شده بدون راه‌اندازی مجدد مفسر تخلیه نمی‌شوند.

### مثال ۲: [`002_package_layout_and_sys_path.py`](examples/002_package_layout_and_sys_path.py)
- **هدف:** ساخت پویا و موقت یک پکیج چندماژوله (`demo_metrics_pkg`) در `tempfile.TemporaryDirectory`، افزودن آن به `sys.path`، ایمپورت آن با `importlib`، نمایش عملکرد `__init__.py`، `__all__` و ایمپورت نسبی (`from .formatting import format_metric`)، و پاک‌سازی کامل `sys.modules` و `sys.path`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 007_Modules_Packages_and_Environments/examples/002_package_layout_and_sys_path.py`
  - لینوکس/مک: `python3 007_Modules_Packages_and_Environments/examples/002_package_layout_and_sys_path.py`
- **ورودی:** ندارد (پکیج موقت را خودکار ساخته و پس از اجرا حذف می‌کند).
- **خلاصه خروجی مورد انتظار:** نمایش فایل‌های ساخته‌شده، چاپ `pkg.__all__ == ['average_report', 'format_metric']`، خروجی `[LATENCY_MS] 13.00` و `[UPTIME_PCT] 99.95`، فهرست ورودی‌های ثبت‌شده در `sys.modules` و تایید پاک‌سازی کامل (`False`).
- **محدودیت‌های مهم:** تغییر دستی `sys.path` در زمان اجرا صرفاً برای آموزش سازوکار داخلی است؛ در پروژه‌های واقعی باید پکیج را به‌درستی در محیط مجازی نصب کنید (`pip install -e .` یا `uv sync`).

---

## ۶. اشتباهات رایج و دام‌ها

1. **هم‌نام کردن فایل با کتابخانه استاندارد (Shadowing):** گذاشتن نام‌هایی مثل `random.py`، `json.py`، `logging.py` یا `typing.py` برای اسکریپت، فایل شما را بالاتر از کتابخانه استاندارد در `sys.path` قرار می‌دهد و باعث خطاهای عجیب `AttributeError` در کتابخانه‌های دیگر می‌شود.
2. **اجرای مستقیم زیرماژول یک پکیج:** اجرای `python pkg/sub.py` مقدار `__package__` را خالی می‌گذارد و باعث شکست ایمپورت نسبی با خطای `ImportError: attempted relative import with no known parent package` می‌شود. به‌جای آن از `python -m pkg.sub` استفاده کنید.
3. **ایمپورت ستاره‌ای (`from module import *`):** فضای نام محلی را آلوده می‌کند، منشأ نمادها را پنهان می‌سازد، ابزارهای تحلیل ایستا را مختل می‌کند و ممکن است نام‌های موجود را بی‌صدا بازنویسی کند.
4. **کامیت کردن پوشه `.venv/` در Git:** محیط‌های مجازی حجیم، وابسته به سیستم‌عامل و حاوی مسیرهای مطلق هستند. همیشه `.venv/` را در `.gitignore` قرار دهید و فقط `pyproject.toml` و فایل قفل را در مخزن ثبت کنید.
5. **اتکا به `requirements.txt` بدون قفل کردن وابستگی‌های غیرمستقیم:** به‌روزرسانی یک زیرکتابخانه می‌تواند یک‌شبه بیلد پروژه را خراب کند مگر اینکه کل درخت وابستگی در Lockfile قفل شده باشد.

---

## ۷. تمرین‌های کوتاه

1. **بارگذار پلاگین با `importlib`:** اسکریپتی بنویسید که نام عملیات‌ها (`"sqrt"`، `"mean"`، `"gcd"`) را به زوج `(module_name, function_name)` نگاشت کند، ماژول مربوطه را به‌صورت پویا با `importlib.import_module()` بارگذاری کرده و تابع را با ورودی نمونه صدا بزند.
2. **شکستن ایمپورت چرخه‌ای:** دو ماژول `users.py` و `orders.py` بسازید که در ابتدا به هم وابسته‌اند. سپس چرخه را به هر دو روش استاندارد حل کنید: (الف) استفاده از `from __future__ import annotations` و `if TYPE_CHECKING:`، و (ب) انتقال مدل‌ها یا شناسه‌های پایه به یک ماژول سوم به نام `models_base.py`.
3. **ساخت پکیج با ساختار `src/`:** یک پکیج کوچک با `pyproject.toml`، `src/textkit/__init__.py` و `src/textkit/clean.py` بسازید، آن را در حالت ویرایشی در یک `.venv` تازه نصب کنید و از یک پوشه کاری دیگر ایمپورت شدن آن و مقدار `textkit.__file__` را بررسی نمایید.

</div>
