<div dir="rtl">

# راهنمای نصب و اجرا (`093_Python`)

[نسخه انگلیسی](RUNNING_English.md) · [فهرست هندبوک](README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این راهنما نحوه نصب پایتون روی ویندوز، لینوکس و مک، ساخت محیط مجازی ایزوله، و اجرای تک‌تک مثال‌ها و تست‌های خودکار پوشه `093_Python` را توضیح می‌دهد.

---

## ۱. نصب رسمی پایتون

همیشه پایتون را از منابع رسمی دریافت کنید:

- **صفحه رسمی دانلود پایتون:** [https://www.python.org/downloads/](https://www.python.org/downloads/)
- **مستندات رسمی پایتون ۳:** [https://docs.python.org/3/](https://docs.python.org/3/)
- **مدیر پکیج و نسخه مدرن `uv`:** [https://docs.astral.sh/uv/](https://docs.astral.sh/uv/)

> **نکته نسخه:** تا دسامبر ۲۰۲۶ نسخه پایدار Python 3.15.x جدیدترین انتشار رسمی در python.org است و نسخه‌های 3.10 تا 3.14 همچنان به‌طور گسترده استفاده می‌شوند. تمام مثال‌های اجرایی `093_Python` فقط از کتابخانه استاندارد پایتون استفاده می‌کنند و روی **Python 3.10 و جدیدتر** بدون نیاز به نصب هیچ پکیج اضافی اجرا می‌شوند (روی Python 3.12 تایید شده‌اند).

### ویندوز (Windows)

۱. **نصب‌کننده رسمی:** فایل نصب ۶۴ بیتی را از [python.org/downloads/windows](https://www.python.org/downloads/windows/) دانلود کنید، گزینه **"Add python.exe to PATH"** را تیک بزنید و نصب **`py` launcher** را فعال نگه دارید.
۲. **یا با دستور `winget`:**
   ```bat
   cmd /c winget install Python.Python.3.12
   ```
۳. **بررسی نسخه‌های نصب‌شده:**
   ```bat
   cmd /c py --list
   cmd /c py -3.12 --version
   ```

### لینوکس (Ubuntu / Debian / Fedora)

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y python3 python3-venv python3-pip

# Fedora
sudo dnf install -y python3 python3-pip

python3 --version
```

### مک (macOS)

۱. نصب‌کننده universal2 را از [python.org/downloads/macos](https://www.python.org/downloads/macos/) دریافت کنید، **یا** با Homebrew نصب کنید:
   ```bash
   brew install python
   python3 --version
   ```

### روش مدرن و اختیاری با `uv`

ابزار `uv` مدیریت نسخه‌های پایتون و ساخت محیط مجازی را بسیار سریع انجام می‌دهد:

```bash
# Windows PowerShell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

---

## ۲. اجرای مثال‌های هر فصل

هر فصل دارای پوشه اختصاصی `examples/` با فایل‌های شماره‌گذاری‌شده (`001_...py`، `002_...py`، `003_...py`) است و به هیچ پکیج بیرونی وابسته نیست.

دستورات زیر را از داخل پوشه `093_Python/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_and_Installation\examples\001_hello_and_environment_info.py
cmd /c py -3.12 004_Core_Data_Structures\examples\003_comprehensions_and_collections.py
cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio\examples\002_asyncio_gather_semaphore_and_timeouts.py
cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions\examples\001_capstone_expense_tracker.py
```

### لینوکس و مک (Linux / macOS)

```bash
python3 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
python3 004_Core_Data_Structures/examples/003_comprehensions_and_collections.py
python3 014_Concurrency_Parallelism_and_Asyncio/examples/002_asyncio_gather_semaphore_and_timeouts.py
python3 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py
```

---

## ۳. اجرای مجموعه کامل تست‌های خودکار

تست خودکار `tests/test_python_examples.py` تمام مثال‌های شماره‌گذاری‌شده در همه ۱۸ فصل را به‌صورت جداگانه در یک Subprocess اجرا کرده و کد خروج `0`، غیرخالی بودن خروجی و نبود خطای کنترل‌نشده را تایید می‌کند:

### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
```

### لینوکس و مک (Linux / macOS)

```bash
python3 -m unittest discover -s tests -v
```

---

## ۴. ابزارهای اختیاری کیفیت کد (جدا از مثال‌های پایه)

برای پروژه‌های واقعی پایتون می‌توانید ابزارهای تست، فرمت و بررسی تایپ را در یک محیط مجازی اختصاصی نصب کنید:

```bat
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\activate.bat
cmd /c pip install pytest ruff mypy pyright
```

</div>
