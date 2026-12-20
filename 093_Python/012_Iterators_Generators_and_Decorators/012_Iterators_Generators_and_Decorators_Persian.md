<div dir="rtl">

# فصل ۰۱۲: تکرارگرها، جنراتورها و دکوریتورها (Iterators, Generators, and Decorators)

> **زبان:** فارسی | [English](012_Iterators_Generators_and_Decorators_English.md)  
> **ناوبری:** [فهرست دوره](../README_Persian.md) | [← فصل ۰۱۱: مدل داده پایتون و متدهای Dunder](../011_Python_Data_Model_and_Dunder_Methods/011_Python_Data_Model_and_Dunder_Methods_Persian.md) | [فصل ۰۱۳: راهنمای نوع و تایپینگ ایستا →](../013_Type_Hints_and_Static_Typing/013_Type_Hints_and_Static_Typing_Persian.md)

---

## ۱. تفاوت Iterable و Iterator و پروتکل تکرارگر

تمام حلقه‌های `for`، لیست‌کامپرهنشن‌ها، باز کردن دنباله‌ها (`a, b = seq`) و توابع داخلی مثل `sum()` و `any()` بر پایه **پروتکل تکرارگر (Iterator Protocol)** کار می‌کنند:

- **تکرارپذیر (Iterable):** هر آبجکتی که متد `__iter__()` را پیاده‌سازی کند و یک تکرارگر تازه برگرداند (مانند `list`، `tuple`، `dict`، `set`، `str`، `range`). می‌توانید بارها روی یک Iterable حلقه بزنید.
- **تکرارگر (Iterator):** هر آبجکتی که **هر دو** متد `__iter__()` (برگرداننده `self`) و `__next__()` (برگرداننده عنصر بعدی یا پرتاب `StopIteration` در پایان) را داشته باشد. **تکرارگرها یک‌بارمصرف‌اند**: پس از اتمام، پیمایش مجدد هیچ عنصری تولید نمی‌کند.

```python
items = [10, 20]
it = iter(items)       # Calls items.__iter__()
print(next(it))        # 10 (calls it.__next__())
print(next(it))        # 20
# next(it) now raises StopIteration
```

---

## ۲. جنراتورها (`yield`)، دستور `yield from` و `send()` / `close()`

نوشتن کلاس تکرارگر به‌صورت دستی مستلزم مدیریت وضعیت و پرتاب `StopIteration` است. یک **تابع جنراتور** (هر `def` شامل کلیدواژه `yield`) این ماشین حالت را به‌طور خودکار توسط پایتون می‌سازد:

- صدا زدن تابع جنراتور بدنه آن را فوراً اجرا نمی‌کند، بلکه یک آبجکت جنراتور تنبل (که خودش Iterator است) برمی‌گرداند.
- هر فراخوانی `next()` کد را تا `yield` بعدی اجرا می‌کند، کل فریم پشته (متغیرهای محلی و محل اجرا) را متوقف نگه می‌دارد و مقدار تولیدشده را برمی‌گرداند.
- مصرف حافظه حتی برای دنباله‌های بی‌نهایت (مانند `fibonacci_gen()`) یا فایل‌های چندگیگابایتی برابر **$O(1)$** باقی می‌ماند!

### واگذاری به زیرتکرارگر با `yield from`

به‌جای نوشتن حلقه تکراری `for item in sub_iterable: yield item`، بنویسید **`yield from sub_iterable`**. علاوه بر خوانایی بیشتر، `yield from` عملیات `.send()`، `.throw()`، `.close()` و مقدار بازگشتی زیرجنراتور را نیز به‌صورت شفاف منتقل می‌کند.

### کنترل دوطرفه: `send()` و `close()`

جنراتورها می‌توانند از بیرون نیز مقدار دریافت کنند (`value = yield current_avg`):
1. ابتدا جنراتور را با `next(gen)` آماده (Prime) کنید تا اجرا تا اولین `yield` پیش برود.
2. مقادیر بعدی را با `gen.send(sample)` به داخل بفرستید.
3. برای بستن زودهنگام از `gen.close()` استفاده کنید؛ این کار `GeneratorExit` را در محل `yield` تزریق می‌کند تا پاک‌سازی در `try/finally` یا `except GeneratorExit` انجام شود.

*(نکته: برای هم‌زمانی غیرهمگام کامل در پایتون مدرن، به‌جای ساخت زمان‌بند دستی با `send()`، از `async def` / `await` در فصل ۰۱۵ استفاده کنید.)*

---

## ۳. خطوط لوله جریانی (Streaming Pipelines) و ماژول `itertools`

زنجیره‌کردن توابع جنراتور کوچک، **خطوط لوله تنبل و تقاضامحور (Pull-Based)** ایجاد می‌کند:

```python
stream = raw_log_stream(100_000)
parsed = parse_records(stream)
errors = filter_server_errors(parsed)
first_five = list(itertools.islice(errors, 5))
```

در این کد هیچ لیست میانی با ۱۰۰ هزار عنصر ساخته نمی‌شود؛ داده‌ها تک‌به‌تک از `stream -> parsed -> errors` عبور می‌کنند و به‌محض پیدا شدن ۵ خطای اول، `islice(..., 5)` کل خط لوله را متوقف می‌سازد!

### ابزارهای کلیدی `itertools` (ترکیب‌کننده‌های تنبل با سرعت C)

| تابع | کاربرد |
| :--- | :--- |
| `itertools.islice(it, stop)` | برش تنبل روی هر تکرارگر (چون تکرارگرها از `it[:5]` پشتیبانی نمی‌کنند). |
| `itertools.chain(a, b, ...)` | پیمایش پشت‌سرهم چند تکرارپذیر بدون کپی کردن آن‌ها در لیست جدید. |
| `itertools.accumulate(it)` | تولید جمع‌های تجمعی (یا کمینه/بیشینه و عملگرهای دوتایی تجمعی). |
| `itertools.compress(data, selectors)` | فیلتر کردن داده‌ها با یک ماسک بولی موازی. |
| `itertools.product(a, b)` | تولید تنبل ضرب دکارتی و جایگزین حلقه‌های `for` تودرتو. |
| `itertools.groupby(it, key=...)` | گروه‌بندی عناصر **متوالی** با کلید یکسان — **اگر کلیدها پراکنده‌اند حتماً ابتدا بر اساس همان `key` مرتب‌سازی کنید!** |

---

## ۴. دکوریتورها: توابع، کارخانه‌ها، کلاس‌ها و ترتیب پشته‌سازی

یک **دکوریتور (Decorator)** یک آبجکت فراخوانی‌پذیر است که یک تابع (یا کلاس) را دریافت می‌کند و جایگزینی (معمولاً یک Closure پوشش‌دهنده) برمی‌گرداند. نحو `@decorator` صرفاً قند نحوی است:

```python
@timed
def compute():
    ...

# Equivalent to:
compute = timed(compute)
```

### همیشه از `@functools.wraps(func)` استفاده کنید

بدون `@functools.wraps(func)`، تابع داخلی `wrapper` نام (`__name__`)، مستندات (`__doc__`)، حاشیه‌نویسی‌ها و امضای تابع اصلی را جایگزین می‌کند و خطایابی، `help()`، لاگ‌ها و فریم‌ورک‌هایی مثل FastAPI و pytest را دچار مشکل می‌سازد. `@functools.wraps(func)` فراداده‌ها را به‌دقت کپی کرده و `__wrapped__` را به تابع اصلی متصل می‌کند.

### دکوریتورهای پارامتردار (الگوی سه‌لایه)

وقتی دکوریتور آرگومان می‌گیرد (`@retry(max_attempts=3)`), در واقع یک **کارخانه دکوریتور (Decorator Factory)** است که دکوریتور اصلی را برمی‌گرداند:

1. **لایه بیرونی (Factory):** `retry(max_attempts=3)` -> تنظیمات را گرفته و `decorator` را برمی‌گرداند.
2. **لایه میانی (Decorator):** `decorator(func)` -> تابع هدف را گرفته و `wrapper` را برمی‌گرداند.
3. **لایه درونی (Wrapper):** `wrapper(*args, **kwargs)` -> در هر بار فراخوانی تابع اجرا می‌شود.

### دکوریتور کلاس و ترتیب پشته‌سازی (Stacking Order)

- **دکوریتور کلاس** (`@register_plugin("csv_exporter")`) آبجکت کلاس را دریافت کرده، آن را ثبت یا تقویت می‌کند و بازمی‌گرداند؛ اغلب بسیار ساده‌تر و ایمن‌تر از Metaclass است.
- **ترتیب پشته‌سازی:** دکوریتورها در زمان تعریف **از پایین به بالا اعمال** می‌شوند، در نتیجه پوشش‌دهنده‌ها در زمان فراخوانی **از بالا به پایین اجرا** می‌گردند:

```python
@outer
@inner
def greet(name: str) -> str:
    ...
# Definition: greet = outer(inner(greet))
# Call trace: entering outer -> entering inner -> greet -> exiting inner -> exiting outer
```

---

## ۵. مثال‌های قابل اجرا

### مثال ۱: [`001_custom_iterator_and_generators.py`](examples/001_custom_iterator_and_generators.py)
- **هدف:** مقایسه کلاس تکرارگر دستی `CountdownIterator` (و نمایش تمام شدن آن در پیمایش دوم) با جنراتور بی‌نهایت `fibonacci_gen()`، تخت‌کردن صفحات تودرتو با `yield from` و هدایت جنراتور دارای وضعیت `running_average()` با `send()` و `close()`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/001_custom_iterator_and_generators.py`
  - لینوکس/مک: `python3 012_Iterators_Generators_and_Decorators/examples/001_custom_iterator_and_generators.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** چاپ `[4, 3, 2, 1]` و سپس `[]` در پیمایش دوم، ۸ عدد اول فیبوناچی `[0, 1, 1, 2, 3, 5, 8, 13]`، لیست تخت‌شده `['item-1'..'item-5']`، میانگین‌های لحظه‌ای `10.00 -> 15.00 -> 20.00` و پیام بسته شدن تمیز با `GeneratorExit`.
- **محدودیت‌های مهم:** فراخوانی `.send(value)` با مقدار غیر-`None` روی جنراتور آماده‌نشده خطای `TypeError` می‌دهد؛ همیشه ابتدا `next(gen)` را صدا بزنید.

### مثال ۲: [`002_streaming_pipeline_and_itertools.py`](examples/002_streaming_pipeline_and_itertools.py)
- **هدف:** اتصال سه جنراتور تنبل (`raw_log_stream -> parse_records -> filter_server_errors`) روی ۱۰۰٬۰۰۰ ردیف مصنوعی با `itertools.islice(..., 5)` در حافظه $O(1)$، همراه با نمایش عملی `chain`، `accumulate`، `compress`، `product` و `groupby` مرتب‌شده.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/002_streaming_pipeline_and_itertools.py`
  - لینوکس/مک: `python3 012_Iterators_Generators_and_Decorators/examples/002_streaming_pipeline_and_itertools.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** چاپ ۵ خطای اول HTTP 5xx بدون ذخیره کل جریان ۱۰۰٬۰۰۰ خطی در حافظه، و خروجی دقیق `chain`، `accumulate`، `compress`، `product` و `groupby` (`{'auth': [503, 500], 'billing': [500, 502]}`).
- **محدودیت‌های مهم:** زیرتکرارگرهای `itertools.groupby` به‌محض رفتن به گروه بعدی نامعتبر می‌شوند؛ همیشه پیش از ادامه حلقه هر گروه را مصرف کنید (مثل `list(group)`).

### مثال ۳: [`003_decorators_retry_and_timing.py`](examples/003_decorators_retry_and_timing.py)
- **هدف:** نمایش حفظ فراداده با `@functools.wraps`، دکوریتور زمان‌سنج `@timed`، کارخانه دکوریتور `@retry(max_attempts=3, exceptions=(ConnectionError,))`، دکوریتور ثبت کلاس `@register_plugin` و مشاهده دقیق ترتیب اجرای دکوریتورهای پشته‌ای (`@outer` / `@inner`).
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/003_decorators_retry_and_timing.py`
  - لینوکس/مک: `python3 012_Iterators_Generators_and_Decorators/examples/003_decorators_retry_and_timing.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** نمایش ۲ تلاش ناموفق و موفقیت در تلاش سوم همراه با زمان کل اجرا، تایید حفظ `__name__` و `__doc__`، چاپ پلاگین ثبت‌شده `['csv_exporter']` و نمایش ترتیب `outer -> inner -> greet -> inner -> outer`.
- **محدودیت‌های مهم:** برای اجرای آنی در محیط آموزشی، `@retry` بین تلاش‌ها مکث ندارد؛ در ارتباطات شبکه واقعی باید تاخیر نمایی (Exponential Backoff) و Jitter اضافه شود.

---

## ۶. اشتباهات رایج و دام‌ها

1. **خالی کردن ناخواسته یک جنراتور:** پیمایش دوباره روی یک جنراتورِ تمام‌شده بدون خطا خروجی خالی برمی‌گرداند. فقط زمانی که به چند بار پیمایش نیاز دارید آن را به `tuple` یا `list` تبدیل کنید.
2. **استفاده از `itertools.groupby` روی داده نامرتب:** `groupby` تنها عناصر *مجاور* با کلید یکسان را ادغام می‌کند (مشابه دستور `uniq` در لینوکس). ابتدا داده را با همان کلید مرتب کنید یا از `collections.defaultdict(list)` استفاده نمایید.
3. **فراموش کردن `@functools.wraps(func)`:** نام همه توابع دکورشده در Tracebackها و لاگ‌ها به `"wrapper"` تبدیل می‌شود.
4. **اشتباه گرفتن ترتیب پشته‌سازی دکوریتورها:** قرار دادن `@timed` بالای `@retry` زمان *کل* همه تلاش‌ها را می‌سنجد؛ اما `@retry` بالای `@timed` زمان *هر تلاش جداگانه* را گزارش می‌دهد. ترتیب را آگاهانه انتخاب کنید!
5. **اجرای کارهای سنگین در زمان تعریف دکوریتور به‌جای زمان فراخوانی:** کدی که مستقیم داخل `decorator(func)` بنویسید در لحظه `import` اجرا می‌شود، نه هنگام فراخوانی تابع.

---

## ۷. تمرین‌های کوتاه

1. **جنراتور دسته‌بندی تنبل (`chunked`):** جنراتوری به نام `chunked(iterable, size: int)` با استفاده از `itertools.islice` بنویسید که از هر تکرارگر متناهی یا نامتناهی به‌صورت تنبل تاپل‌هایی حداکثر به اندازه `size` تولید کند بدون آنکه ورودی را به لیست تبدیل نماید.
2. **دکوریتور کش با شمارنده اصابت:** دکوریتور `@counted_cache` را با `functools.wraps` پیاده‌سازی کنید که خروجی آرگومان‌های موقعیتی قابل هش را کش کند و آمار `func.hits` و `func.misses` را روی تابع پوشش‌داده‌شده در دسترس قرار دهد.
3. **توسعه `@retry` با تاخیر نمایی:** دکوریتور `@retry` مثال ۳ را طوری گسترش دهید که پارامتر `base_delay: float = 0.0` و یک کالبک اختیاری `sleep_fn` (قابل تزریق در تست واحد بدون تاخیر واقعی) را بپذیرد.

</div>
