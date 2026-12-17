<div dir="rtl">

# فصل ۰۰۳: پایتون برای مهندسی داده

[نسخه انگلیسی](003_Python_for_Data_Engineering_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

در پایان این فصل، قادر خواهید بود:

- خطوط لوله استریمینگ داده با حافظه ثابت در پایتون را با استفاده از **ژنراتورهای تنبل (`yield`)** و **دسته‌بندی محدود (Chunking/Batching)** طراحی کنید.
- قراردادهای داده‌ای دقیق و خودتوضیح را با **`@dataclass(frozen=True, slots=True)`** و حاشیه‌نویسی‌های نوع (Type Annotations) مدل‌سازی کنید.
- دریافت داده‌های محدود به ورودی/خروجی (REST API، آبجکت استوریج، درایورهای Async) را با **`asyncio`** و همزمانی محدود (`asyncio.Semaphore`) مقیاس دهید.
- ابزارهای پایداری عملیاتی شامل **لاگ‌گیری ساخت‌یافته JSON**، **تلاش مجدد با Exponential Backoff و Jitter** و **Workerهای Idempotent** را پیاده‌سازی کنید.
- مصرف حافظه هیپ را با `tracemalloc` پروفایل کرده و تست‌های واحد قطعی با `unittest`/`pytest` بنویسید.

**پیش‌نیازها:** تکمیل [فصل ۰۰۲](../002_Environment_and_Tooling_Setup/002_Environment_and_Tooling_Setup_Persian.md) و تسلط سطح متوسط به پایتون.

مثال قابل اجرای مرتبط در این مخزن: [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py)

---

## ۲. مفاهیم هسته و معماری اجرا

### ۲.۱ توپولوژی خط لوله استریمینگ با حافظه ثابت

بارگذاری یک فایل ۲۰ گیگابایتی NDJSON یا CSV در یک `list` پایتون یا `pandas.DataFrame` در کانتینرهای عملیاتی بلافاصله منجر به خطای Out-Of-Memory (OOM) می‌شود. خطوط لوله استریمینگ رکوردها را یکی‌یکی از طریق زنجیره‌ای از ژنراتورها عبور می‌دهند و برای کاهش سربار شبکه و پایگاه‌داده، خروجی را در دسته‌های با اندازه ثابت ذخیره می‌کنند.

```text
+------------------+    yield row     +------------------+    yield valid   +------------------+   batch[500]   +------------------+
| Source Reader    | ---------------> | Schema Parser &  | ---------------> | Chunked Batcher  | -------------> | Idempotent Sink  |
| (File/S3/HTTP)   |   O(1) RAM       | Validator        |   O(1) RAM       | (Bounded Buffer) |  O(batch_size) | (DB / Warehouse) |
+------------------+                  +--------+---------+                  +------------------+                +------------------+
                                               | invalid payload
                                               v
                                      +------------------+
                                      | Dead Letter File |
                                      | / Quarantine DLQ |
                                      +------------------+
```

### ۲.۲ انتخاب مدل همزمانی در پایتون

| نوع بار کاری | گلوگاه اصلی | مدل همزمانی پیشنهادی پایتون | نکات و دام‌ها |
| :--- | :--- | :--- | :--- |
| **دریافت از API / S3 / شبکه** | تأخیر سوکت و شبکه | `asyncio` + `aiohttp` / `httpx` + `Semaphore` | از فراخوانی‌های مسدودکننده (مثل `time.sleep` یا `requests` همگام) درون Event Loop بپرهیزید |
| **SDKهای قدیمی همگام / درایور DB** | I/O مسدودکننده C/سوکت | `concurrent.futures.ThreadPoolExecutor` | مقدار `max_workers` را دقیق تنظیم کنید تا استخر اتصالات DB اشباع نشود |
| **پارس سنگین JSON/Parquet/رمزنگاری** | پردازنده و قفل GIL پایتون | `ProcessPoolExecutor` یا موتورهای Rust/C (Polars, PyArrow, DuckDB) | مالتی‌پراسسینگ سربار سریال‌سازی pickle و تکثیر حافظه دارد |
| **تبدیل تک‌جریانی فایل** | دیسک و حافظه | ژنراتورهای تنبل (`yield`) + `itertools.islice` | مصرف حافظه نزدیک به صفر (`O(1)` به ازای هر رکورد یا `O(B)` به ازای هر دسته) |

---

## ۳. الگوهای محیط عملیاتی و مثال‌های کد

### ۳.۱ ژنراتورهای تنبل، Dataclass با Slots، دسته‌بندی و لاگ ساخت‌یافته JSON

```python
from __future__ import annotations

import itertools
import json
import logging
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import TypeVar

T = TypeVar("T")


class JsonFormatter(logging.Formatter):
    """Emit single-line JSON logs compatible with Loki, Datadog, and ELK."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if hasattr(record, "extra_fields"):
            payload.update(record.extra_fields)
        return json.dumps(payload, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class OrderEvent:
    event_id: str
    customer_id: str
    amount: Decimal
    currency: str


def stream_ndjson(file_path: str) -> Iterator[dict[str, object]]:
    """Read newline-delimited JSON lazily with O(1) memory."""
    with open(file_path, "r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                yield json.loads(stripped)


def chunked(iterable: Iterable[T], batch_size: int) -> Iterator[list[T]]:
    """Group any lazy iterable into bounded batches of size batch_size."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    iterator = iter(iterable)
    while batch := list(itertools.islice(iterator, batch_size)):
        yield batch
```

### ۳.۲ دریافت ناهمگام با همزمانی محدود، Exponential Backoff و Jitter

اجرای نامحدود `asyncio.gather` روی ۱۰٬۰۰۰ آدرس، API بالادستی را از کار می‌اندازد و توصیف‌گرهای فایل (File Descriptors) سیستم را تمام می‌کند. ترکیب `asyncio.Semaphore` با تلاش مجدد **Full Jitter** مانع از همزمانی دوباره خطاها (پدیده Thundering Herd) می‌شود.

```python
import asyncio
import random
from collections.abc import Awaitable, Callable


async def retry_with_jitter(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 5,
    base_delay_sec: float = 0.25,
    max_delay_sec: float = 10.0,
) -> T:
    """Retry transient failures using exponential backoff with full jitter."""
    for attempt in range(1, max_attempts + 1):
        try:
            return await operation()
        except (TimeoutError, ConnectionError) as exc:
            if attempt == max_attempts:
                raise
            ceiling = min(max_delay_sec, base_delay_sec * (2 ** (attempt - 1)))
            sleep_sec = random.uniform(0.0, ceiling)
            await asyncio.sleep(sleep_sec)
    raise RuntimeError("Unreachable retry loop termination")


async def fetch_all_bounded(
    endpoints: list[str],
    fetch_fn: Callable[[str], Awaitable[dict[str, object]]],
    max_concurrency: int = 16,
) -> list[dict[str, object]]:
    """Fetch many endpoints concurrently while enforcing an upper concurrency cap."""
    semaphore = asyncio.Semaphore(max_concurrency)

    async def bounded_worker(url: str) -> dict[str, object]:
        async with semaphore:
            return await retry_with_jitter(lambda: fetch_fn(url))

    return await asyncio.gather(*(bounded_worker(url) for url in endpoints))
```

### ۳.۳ Workerهای Idempotent و پروفایلینگ حافظه

یک **Worker ایدمپوتنت (Idempotent)** چه یک‌بار اجرا شود و چه پس از خطای شبکه پنج‌بار تکرار گردد، دقیقاً همان وضعیت نهایی را در مقصد تولید می‌کند. این ویژگی با محاسبه کلید قطعی (مانند `event_id` یا `sha256(natural_key)`)، حذف تکرار درون دسته و نوشتن با `UPSERT` یا تعویض اتمیک پارتیشن به دست می‌آید.

```python
import tracemalloc


def profile_pipeline_step(fn: Callable[[], int]) -> tuple[int, float]:
    """Measure peak Python heap allocation in MiB for a pipeline step."""
    tracemalloc.start()
    try:
        processed_count = fn()
        _, peak_bytes = tracemalloc.get_traced_memory()
        return processed_count, peak_bytes / (1024 * 1024)
    finally:
        tracemalloc.stop()
```

### ۳.۴ تست‌نویسی قطعی با `unittest` / `pytest`

منطق تبدیل داده را صرفاً در حافظه و بدون وابستگی به سرویس‌های ابری زنده تست کنید. توابع زمان، مقصدهای ساختگی (Fake Sinks) و رکوردهای معیوب را تزریق کنید تا مسیریابی قرنطینه و Idempotency را بسنجید.

```python
import unittest


class TestChunkedBatching(unittest.TestCase):
    def test_chunked_preserves_order_and_remainder(self) -> None:
        result = list(chunked(range(7), batch_size=3))
        self.assertEqual(result, [[0, 1, 2], [3, 4, 5], [6]])

    def test_chunked_rejects_non_positive_size(self) -> None:
        with self.assertRaises(ValueError):
            list(chunked(range(3), batch_size=0))
```

---

## ۴. اشتباهات و دام‌های رایج

۱. **تبدیل ناخواسته ژنراتور به لیست:** فراخوانی `list(stream_ndjson(...))` یا `len(records)` تضمین حافظه ثابت را از بین می‌برد و باعث کرش ناگهانی OOM در محیط عملیاتی می‌شود.
۲. **استفاده از `float` برای مبالغ مالی:** محاسبات ممیز شناور دودویی دچار خطای گردکردن می‌شوند (`0.1 + 0.2 != 0.3`). مبالغ مالی را همیشه با `Decimal` یا واحدهای صحیح کوچک (مثلاً سنت/ریال) ذخیره کنید.
۳. **تلاش مجدد روی خطاهای غیرموقتی:** تکرار درخواست برای خطاهای `400 Bad Request` یا `401 Unauthorized` منابع را هدر می‌دهد و باگ را پنهان می‌کند. فقط خطاهای گذرا (`429`, `502`, `503`, `504` و Timeout شبکه) را تکرار کنید.
۴. **مسدود کردن Event Loop در `asyncio`:** اجرای `requests.get()` همگام یا فشرده‌گشایی سنگین درون `async def` همه Coroutineهای همزمان را متوقف می‌کند؛ کارهای مسدودکننده را به `asyncio.to_thread()` منتقل کنید.
۵. **دیباگ با `print()` بدون ساختار:** لاگ‌های متنی ساده باعث شکست پارس خودکار لاگ‌ها، ردیابی Correlation ID و تجمیع هشدارها در Kubernetes می‌شوند.

---

## ۵. تمرین عملی: ETL جریانی با قرنطینه و راستی‌آزمایی حافظه

مثال مستقل ETL مخزن را اجرا و توسعه دهید:

```bash
python examples/001_etl_pipeline_and_data_quality.py
```

در شل‌های خودکار ویندوز:

```powershell
cmd /c python examples/001_etl_pipeline_and_data_quality.py
```

**تکلیف شما:**
۱. فایل [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py) را بررسی کرده و نحوه جداسازی رکوردهای معتبر، کلیدهای تکراری و پیام‌های معیوب را ردیابی کنید.
۲. مرحله دریافت را با `tracemalloc` بپوشانید و ۱۰۰٬۰۰۰ رکورد ساختگی NDJSON تولید کنید که از طریق ژنراتور در دسته‌های ۱٬۰۰۰ تایی پردازش شوند.
۳. یک مجموعه تست `unittest` بنویسید که موارد زیر را پوشش دهد: (الف) ایدمپوتنت بودن برای `event_id` تکراری، (ب) انتقال مبالغ منفی به قرنطینه و (پ) مدیریت صحیح آخرین دسته ناقص.

**معیارهای پذیرش:**
- اوج مصرف حافظه ثابت بماند (`< 15 MiB`) چه ورودی ۱۰٬۰۰۰ رکورد باشد و چه ۱۰۰٬۰۰۰ رکورد.
- اجرای دوباره خط لوله روی همان ورودی، تعداد رکورد نهایی دقیقاً یکسانی تولید کند.
- همه تست‌های واحد با دستور `python -m unittest` با موفقیت پاس شوند.

---

## ۶. مستندات رسمی و منابع

- [Python `itertools` & Generator Recipes](https://docs.python.org/3/library/itertools.html)
- [Python `dataclasses` Documentation](https://docs.python.org/3/library/dataclasses.html)
- [Python `asyncio` Synchronization Primitives](https://docs.python.org/3/library/asyncio-sync.html)
- [Python `tracemalloc` Memory Profiling](https://docs.python.org/3/library/tracemalloc.html)
- [AWS Architecture Blog — Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)

---

**مسیر مطالعه:** [قبلی: فصل ۰۰۲ — راه‌اندازی محیط و ابزارها](../002_Environment_and_Tooling_Setup/002_Environment_and_Tooling_Setup_Persian.md) | [بعدی: فصل ۰۰۴ — کاوش عمیق SQL تحلیلی](../004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_Persian.md)

</div>
