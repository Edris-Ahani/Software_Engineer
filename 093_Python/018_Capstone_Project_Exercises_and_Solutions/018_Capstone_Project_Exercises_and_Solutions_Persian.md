<div dir="rtl">

# فصل ۰۱۸: پروژه جامع (Capstone)، تمرین‌های مرحله‌ای، پاسخ‌های تشریحی و راهنمای عیب‌یابی

**زبان:** فارسی | [English](./018_Capstone_Project_Exercises_and_Solutions_English.md)  
**مسیر یابی:** [فهرست دوره](../README_Persian.md) | [← فصل قبلی: فصل ۰۱۷ — ساختار درونی پایتون، حافظه و کارایی](../017_Python_Internals_Memory_and_Performance/017_Python_Internals_Memory_and_Performance_Persian.md)

---

## ۱. پروژه جامع: ردیاب هزینه و بودجه با معماری تمیز (Clean Architecture)

پروژه جامع این فصل ([001_capstone_expense_tracker.py](./examples/001_capstone_expense_tracker.py)) مفاهیم کلیدی کل دوره پایتون را در قالب یک برنامه منسجم، بدون وابستگی خارجی و با استانداردهای محیط تولید گرد هم می‌آورد.

### نمای کلی معماری (وارونگی وابستگی و تفکیک لایه‌ها)

```text
+-----------------------------------------------------------------+
| 4. End-to-End Verification / Entry Point (main)                 |
|    Wires SqliteExpenseRepository -> ExpenseService              |
+-----------------------------------------------------------------+
                              |
                              v
+-----------------------------------------------------------------+
| 3. Application Layer (ExpenseService)                           |
|    Validation, Decimal->cents parsing, budget alerts, analytics,|
|    JSON report export. Depends ONLY on ExpenseRepository!       |
+-----------------------------------------------------------------+
                              |
                              v
+-----------------------------------------------------------------+
| 1. Domain Layer (Zero Infrastructure Imports)                   |
|    Expense, BudgetStatus, MonthlyReport (frozen dataclasses)    |
|    ExpenseTrackerError, ValidationError                         |
|    ExpenseRepository (typing.Protocol)                          |
+-----------------------------------------------------------------+
                              ^
                              | implements structurally
+-----------------------------------------------------------------+
| 2. Infrastructure Layer (SqliteExpenseRepository)               |
|    Parameterized SQLite queries, CHECK constraints, indexes,    |
|    ON CONFLICT UPSERT, atomic `with self._conn:` transactions   |
+-----------------------------------------------------------------+
```

### تصمیم‌های کلیدی مهندسی در این پروژه

1. **حذف خطاهای ممیز شناور در مبالغ مالی:** تمام ورودی‌های پولی با `decimal.Decimal` پارس و به‌صورت عدد صحیح دقیق (`amount_cents`) ذخیره می‌شوند تا خطاهای معروف `float` دودویی (`0.1 + 0.2 != 0.3`) هرگز رخ ندهد.
2. **مدل‌های دامنه تغییرناپذیر:** کلاس‌های `Expense`، `BudgetStatus` و `MonthlyReport` با `@dataclass(frozen=True)` ساخته شده‌اند تا از تغییر تصادفی داده‌ها بین لایه‌ها جلوگیری شود.
3. **تزریق وابستگی ساختاری با `Protocol`:** کلاس `ExpenseService` فقط به قرارداد `ExpenseRepository` وابسته است؛ بنابراین در تست‌های واحد می‌توان مخزن SQLite را بدون تغییر حتی یک خط از منطق برنامه با یک مخزن درون‌حافظه‌ای جایگزین کرد.
4. **یکپارچگی در سطح پایگاه داده:** SQLite قید `CHECK (amount_cents > 0)`، کلید اصلی مرکب `(month, category)` با دستور اتمی `ON CONFLICT ... DO UPDATE` و ایندکس روی `expense_date` را اعمال می‌کند.
5. **اجرای پاک بدون باقی ماندن فایل اضافی:** اجرای سرتاسری درون `tempfile.TemporaryDirectory` فایل واقعی SQLite و خروجی JSON را می‌سازد، همه `assert`ها را بررسی می‌کند و در پایان تمام فایل‌های موقت را خودکار حذف می‌نماید.

---

## ۲. دوازده تمرین مرحله‌ای (از مبتدی تا ارشد)

پیش از مشاهده پاسخ‌های بخش ۳، هر تمرین را خودتان حل کنید. پاسخ ۶ تمرین کلیدی سطح متوسط تا ارشد به‌صورت کد اجرایی و تأییدشده با `assert` در [002_exercise_solutions_verified.py](./examples/002_exercise_solutions_verified.py) آماده شده است.

### سطح ۱: پایه‌های پایتون (مبتدی)
1. **مبدل دما با اعتبارسنجی:** تابع `celsius_to_fahrenheit(c: float) -> float` را بنویسید که دماهای کمتر از صفر مطلق (`-273.15°C`) را با `ValueError` رد کند.
2. **نرمال‌ساز بسامد کلمات:** با دریافت یک متن چندخطی شامل علائم نگارشی و حروف کوچک/بزرگ، ۳ کلمه پرتکرار (حروف کوچک، بدون علائم نگارشی) را به‌ترتیب نزولی تکرار و سپس الفبایی برگردانید.
3. **خواندن ایمن دیکشنری‌های تودرتو:** تابع `deep_get(data: dict, keys: list[str], default=None)` را بنویسید که بدون خطای `KeyError` یا `TypeError` در دیکشنری‌های تودرتو حرکت کند.
4. **تکه‌بندی لیستی (Chunked Batcher):** مولد `chunked(items: Sequence[T], size: int) -> Iterator[Sequence[T]]` را بنویسید که تکه‌هایی به طول `size` برگرداند و شرط `size >= 1` را بررسی کند.

### سطح ۲: پایتون متوسط
5. **شیء ارزش بردار دوبعدی تغییرناپذیر (`Vector2D`):** یک بردار تغییرناپذیر و قابل هش پیاده‌سازی کنید که از عملگرهای `+`، `-`، ضرب اسکالر `*` و `abs(v)` (اندازه اقلیدسی) پشتیبانی کند و برای نوع‌های نامرتبط `NotImplemented` برگرداند. *(تأییدشده در مثال ۰۰۲)*
6. **تجمیع‌کننده جریانی لاگ (Streaming Log Aggregator):** با دریافت یک جریان بزرگ از خطوط با قالب `TIMESTAMP | LEVEL | SERVICE | MESSAGE`، تعداد خطاهای `ERROR` هر سرویس را به‌شکل تنبل با Generator بشمارید تا مصرف حافظه $O(\text{unique services})$ باقی بماند. *(تأییدشده در مثال ۰۰۲)*
7. **دکوراتور تلاش مجدد قابل پیکربندی:** دکوراتور `@retry_on_exception(max_attempts, exceptions=(Exception,))` را با حفظ فراداده‌های تابع (`functools.wraps`) پیاده‌سازی کنید تا پس از اتمام تلاش‌ها آخرین استثنا را پرتاب نماید. *(تأییدشده در مثال ۰۰۲)*
8. **مدیر زمینه زمان‌سنج:** یک مدیر زمینه قابل استفاده مجدد `measured_block(label: str)` با `@contextlib.contextmanager` و `time.perf_counter()` بسازید که حتی در صورت بروز خطا داخل بلوک `with` زمان سپری‌شده را چاپ کند.

### سطح ۳: مهندسی ارشد و سیستم‌ها
9. **کش LRU با ظرفیت ثابت و پیچیدگی $O(1)$ (`LRUCache[K, V]`):** یک کش جنریک بسازید که `get(key)` و `put(key, value)` را در زمان $O(1)$ با کمک `collections.OrderedDict` انجام دهد. *(تأییدشده در مثال ۰۰۲)*
10. **واکشنده دسته‌ای آسنکرون با محدودیت نرخ:** تابع `async def fetch_batch_rate_limited(urls: list[str], max_concurrency: int)` را با `asyncio.Semaphore` و `asyncio.gather` طوری بنویسید که هم‌زمان حداکثر `max_concurrency` کوروتین فعال باشند. *(تأییدشده در مثال ۰۰۲)*
11. **بارگذار تراکنشی CSV به SQLite (ETL):** ردیف‌های فروش CSV را پارس کنید، ردیف‌های نامعتبر/منفی را کنار بگذارید، ردیف‌های معتبر را اتمی با `executemany` درج کرده و جمع درآمد هر منطقه را با `GROUP BY` در SQL استخراج نمایید. *(تأییدشده در مثال ۰۰۲)*
12. **کش درون‌حافظه‌ای ایمن در برابر نخ با انقضای زمانی (`TTLCache`):** کلاسی با `threading.RLock` و ساعت یکنواخت قابل تزریق (`time.monotonic`) طراحی کنید که مدخل‌ها را پس از `ttl_seconds` بدون نیاز به نخ پس‌زمینه منقضی نماید.

---

## ۳. پاسخ‌های کامل و مرجع (تمرین‌های ۱ تا ۱۲)

### پاسخ ۱: مبدل دما
```python
def celsius_to_fahrenheit(c: float) -> float:
    if c < -273.15:
        raise ValueError("Temperature cannot be below absolute zero (-273.15 C)")
    return round((c * 9 / 5) + 32, 2)
```

### پاسخ ۲: نرمال‌ساز بسامد کلمات
```python
import re
from collections import Counter


def top_words(text: str, limit: int = 3) -> list[tuple[str, int]]:
    tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())
    counts = Counter(tokens)
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
```

### پاسخ ۳: خواندن ایمن دیکشنری‌های تودرتو
```python
from typing import Any


def deep_get(data: dict[str, Any], keys: list[str], default: Any = None) -> Any:
    current: Any = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current
```

### پاسخ ۴: تکه‌بندی لیستی
```python
from typing import Iterator, Sequence, TypeVar

T = TypeVar("T")


def chunked(items: Sequence[T], size: int) -> Iterator[Sequence[T]]:
    if size < 1:
        raise ValueError("Chunk size must be >= 1")
    for idx in range(0, len(items), size):
        yield items[idx : idx + size]
```

### پاسخ ۵: بردار تغییرناپذیر `Vector2D` *(قابل اجرا در مثال ۰۰۲)*
```python
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Vector2D:
    x: float
    y: float

    def __add__(self, other: object) -> "Vector2D":
        if not isinstance(other, Vector2D):
            return NotImplemented
        return Vector2D(self.x + other.x, self.y + other.y)

    def __sub__(self, other: object) -> "Vector2D":
        if not isinstance(other, Vector2D):
            return NotImplemented
        return Vector2D(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> "Vector2D":
        return Vector2D(self.x * scalar, self.y * scalar)

    def __abs__(self) -> float:
        return math.hypot(self.x, self.y)
```

### پاسخ ۶: تجمیع‌کننده جریانی لاگ *(قابل اجرا در مثال ۰۰۲)*
```python
from collections import Counter
from typing import Iterable, Iterator


def parse_log_records(lines: Iterable[str]) -> Iterator[tuple[str, str]]:
    for raw_line in lines:
        line = raw_line.strip()
        if not line or "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 3:
            yield parts[1].upper(), parts[2]


def aggregate_error_counts(lines: Iterable[str]) -> dict[str, int]:
    return dict(Counter(svc for lvl, svc in parse_log_records(lines) if lvl == "ERROR"))
```

### پاسخ ۷: دکوراتور تلاش مجدد *(قابل اجرا در مثال ۰۰۲)*
```python
import functools
from typing import Callable, TypeVar

T = TypeVar("T")


def retry_on_exception(
    max_attempts: int,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: object, **kwargs: object) -> T:
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    if attempt == max_attempts:
                        raise
            raise RuntimeError("Unreachable")

        return wrapper

    return decorator
```

### پاسخ ۸: مدیر زمینه زمان‌سنج
```python
import contextlib
import time
from typing import Iterator


@contextlib.contextmanager
def measured_block(label: str) -> Iterator[None]:
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(f"[{label}] elapsed: {elapsed_ms:.2f} ms")
```

### پاسخ ۹: کش LRU با پیچیدگی $O(1)$ *(قابل اجرا در مثال ۰۰۲)*
```python
from collections import OrderedDict
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class LRUCache(Generic[K, V]):
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._capacity = capacity
        self._store: OrderedDict[K, V] = OrderedDict()

    def get(self, key: K) -> V | None:
        if key not in self._store:
            return None
        self._store.move_to_end(key)
        return self._store[key]

    def put(self, key: K, value: V) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = value
        if len(self._store) > self._capacity:
            self._store.popitem(last=False)
```

### پاسخ ۱۰: واکشنده دسته‌ای آسنکرون *(قابل اجرا در مثال ۰۰۲)*
```python
import asyncio


async def fetch_batch_rate_limited(urls: list[str], max_concurrency: int) -> list[str]:
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _fetch_one(url: str) -> str:
        async with semaphore:
            await asyncio.sleep(0.01)
            return f"OK:{url}"

    return list(await asyncio.gather(*(_fetch_one(u) for u in urls)))
```

### پاسخ ۱۱: بارگذار تراکنشی CSV به SQLite *(قابل اجرا در مثال ۰۰۲)*
پیاده‌سازی کامل تابع `load_csv_into_sqlite` در [002_exercise_solutions_verified.py](./examples/002_exercise_solutions_verified.py) قرار دارد که ردیف‌ها را با `csv.DictReader` می‌خواند، داده‌های خراب را جدا می‌کند، ردیف‌های معتبر را اتمی با `conn.executemany` درج کرده و جمع هر منطقه را با `GROUP BY` محاسبه می‌نماید.

### پاسخ ۱۲: کش TTL ایمن در برابر نخ
```python
import threading
import time
from typing import Callable, Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class TTLCache(Generic[K, V]):
    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.RLock()
        self._data: dict[K, tuple[V, float]] = {}

    def set(self, key: K, value: V) -> None:
        with self._lock:
            self._data[key] = (value, self._clock() + self._ttl)

    def get(self, key: K) -> V | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if self._clock() >= expires_at:
                del self._data[key]
                return None
            return value
```

---

## ۴. مثال‌های قابل اجرا

هر دو اسکریپت فقط از کتابخانه استاندارد استفاده می‌کنند و روی پایتون ۳.۱۰ و ۳.۱۲ بدون وابستگی خارجی اجرا می‌شوند.

### مثال ۰۰۱: [001_capstone_expense_tracker.py](./examples/001_capstone_expense_tracker.py)
- **هدف:** اجرای کامل پروژه جامع ردیاب هزینه و بودجه (لایه دامنه + مخزن SQLite + لایه سرویس + خروجی JSON) همراه با تست سرتاسری خودکار داخل پوشه موقت خودپاک‌شونده.
- **اجرا در ویندوز:** `cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py`
- **اجرا در لینوکس/مک:** `python3 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py`
- **ورودی:** هزینه‌ها و بودجه‌های نمونه ماه‌های مه و ژوئن ۲۰۲۶ درون اسکریپت.
- **خلاصه خروجی مورد انتظار:** ذخیره ۶ هزینه، رد کردن هزینه منفی با `ValidationError`، محاسبه جمع مه ۲۰۲۶ (`$561.50` برای ۵ هزینه مه با حذف ژوئن)، صدور هشدارهای `OVER BUDGET [cloud]` و `HIGH USAGE [food]`، ذخیره و تأیید خروجی JSON و پاک‌سازی خودکار فایل‌های موقت.
- **محدودیت‌ها:** برای سهولت اجرا کل لایه‌ها در یک فایل قرار گرفته‌اند؛ در پروژه واقعی هر لایه (Domain، Infrastructure، Service، CLI) را در ماژول مجزایی زیر `src/expense_tracker/` قرار دهید.

### مثال ۰۰۲: [002_exercise_solutions_verified.py](./examples/002_exercise_solutions_verified.py)
- **هدف:** اجرا و اعتبارسنجی ۶ پاسخ مرجع کلیدی (`LRUCache`، تجمیع‌کننده جریانی لاگ، دکوراتور Retry، واکشنده آسنکرون محدودشده، `Vector2D` تغییرناپذیر و بارگذار ETL از CSV به SQLite).
- **اجرا در ویندوز:** `cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions/examples/002_exercise_solutions_verified.py`
- **اجرا در لینوکس/مک:** `python3 018_Capstone_Project_Exercises_and_Solutions/examples/002_exercise_solutions_verified.py`
- **ورودی:** داده‌های تست درونی و متن‌های نمونه CSV و لاگ.
- **خلاصه خروجی مورد انتظار:** تأیید ترتیب حذف LRU به شکل `['a', 'c']`، شمارش خطاها `{'billing': 2, 'auth': 1}`، بازیابی Retry در تلاش سوم، حداکثر همزمانی آسنکرون `<= 2`، محاسبه `|Vector2D(3, 4)| == 5.0` و آمار ETL (`Loaded=3, Rejected=2, Totals={'EU': 200.0, 'US': 250.0}`).
- **محدودیت‌ها:** از مجموعه داده‌های کوچک نمونه استفاده شده تا تأیید در کمتر از ۱ ثانیه تمام شود.

---

## ۵. راهنمای جامع عیب‌یابی (Troubleshooting) در پایتون

| خطا یا نشانه | علت ریشه‌ای | راه‌حل دقیق |
| --- | --- | --- |
| `ModuleNotFoundError: No module named '...'` | فعال نبودن محیط مجازی درست یا اجرای مستقیم فایل داخل پکیج به‌جای `-m`. | محیط `.venv` را فعال کنید و ماژول‌ها را با `python -m my_pkg.module` اجرا نمایید. |
| `UnicodeDecodeError: 'charmap' codec can't decode...` (ویندوز) | پیش‌فرض کدگذاری فایل در ویندوز `cp1252`/`cp1256` است نه UTF-8. | همیشه `encoding="utf-8"` را صریحاً به `open()`، `read_text()` و `write_text()` بدهید. |
| `TypeError: can't subtract offset-naive and offset-aware datetimes` | ترکیب `datetime.now()` یا `datetime.utcnow()` با `datetime.now(timezone.utc)`. | همه‌جا فقط از زمان UTC آگاه (`datetime.now(timezone.utc)`) استفاده کنید. |
| `RuntimeError: An attempt has been made to start a new process...` | اجرای `multiprocessing` یا `ProcessPoolExecutor` در ویندوز/مک بدون گارد ورود. | اجرای استخر را داخل `if __name__ == "__main__":` بگذارید و توابع کارگر را در سطح ماژول تعریف کنید. |
| `sqlite3.OperationalError: database is locked` | تراکنش نوشتن طولانی یا همزمانی چند نویسنده بدون Timeout و حالت WAL. | تراکنش‌ها را کوتاه نگه دارید، `timeout=10.0` بدهید و `PRAGMA journal_mode = WAL;` را فعال کنید. |
| `AttributeError: 'NoneType' object has no attribute '...'` | صدا زدن متد روی خروجی `None` (مثل `list.sort()` یا `dict.get()` ناموفق). | شرط `if value is not None:` بگذارید و از تایپینگ ایستا (`str | None`) + `mypy`/`pyright` استفاده کنید. |
| نشت وضعیت بین فراخوانی‌های یک تابع (`def f(items=[]):`) | آرگومان پیش‌فرض تغییرپذیر فقط یک بار هنگام تعریف تابع ارزیابی می‌شود. | از `items: list[str] | None = None` استفاده و درون تابع لیست تازه بسازید. |
| همه `lambda`های داخل حلقه مقدار نهایی را برمی‌گردانند | کلوژر متغیر حلقه را به‌صورت Late-Binding (ارجاعی) می‌گیرد نه مقداری. | مقدار را در آرگومان پیش‌فرض قفل کنید: `[lambda i=i: i for i in range(5)]`. |
| قفل شدن مقطعی برنامه `asyncio` | اجرای I/O مسدودکننده (`time.sleep`، `requests`) یا کار سنگین CPU داخل `async def`. | از کلاینت آسنکرون یا `await asyncio.to_thread(...)` استفاده کنید. |
| `RecursionError: maximum recursion depth exceeded` | نبود شرط پایه یا عمق بازگشت بیش از ۱٬۰۰۰ روی درخت/گراف. | الگوریتم را به‌شکل تکراری با پشته صریح (`list` یا `deque`) بازنویسی کنید. |

---

## ۶. اشتباهات رایج در پروژه‌های مقیاس واقعی

1. **گره زدن مستقیم کوئری‌های SQLite به منطق کسب‌وکار:** تست واحد را کند و تعویض دیتابیس را دشوار می‌کند؛ SQL را درون کلاس Repository پشت یک `Protocol` ایزوله کنید.
2. **ذخیره مبالغ پولی با `float` دودویی:** خطای گرد کردن ایجاد می‌کند؛ همیشه از `Decimal` یا واحد کوچک صحیح (`amount_cents`) استفاده کنید.
3. **چاپ مستقیم (`print`) درون لایه سرویس:** لایه سرویس باید اشیای دامنه (`MonthlyReport`) برگرداند و چاپ یا سریال‌سازی JSON را به لایه CLI/API بسپارد.
4. **فراموش کردن `encoding="utf-8"` روی ویندوز:** به‌محض وجود کاراکترهای غیرلاتین در توضیحات یا JSON خطا می‌دهد.
5. **نبستن اتصال‌های دیتابیس و رها کردن فایل‌های موقت:** همیشه از `try / finally` و مدیرهای زمینه (`with tempfile.TemporaryDirectory():`) استفاده کنید.

</div>
