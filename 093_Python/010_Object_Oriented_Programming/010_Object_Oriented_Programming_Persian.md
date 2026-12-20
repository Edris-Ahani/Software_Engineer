<div dir="rtl">

# فصل ۰۱۰: برنامه‌نویسی شیءگرا در پایتون (Object-Oriented Programming)

> **زبان:** فارسی | [English](010_Object_Oriented_Programming_English.md)  
> **ناوبری:** [فهرست دوره](../README_Persian.md) | [← فصل ۰۰۹: مدیریت خطا و Context Managerها](../009_Error_Handling_and_Context_Managers/009_Error_Handling_and_Context_Managers_Persian.md) | [فصل ۰۱۱: مدل داده پایتون و متدهای Dunder →](../011_Python_Data_Model_and_Dunder_Methods/011_Python_Data_Model_and_Dunder_Methods_Persian.md)

---

## ۱. طراحی کلاس‌های استاندارد، کپسوله‌سازی و `@property`

مدل شیءگرایی پایتون بر فلسفه عمل‌گرایانه تکیه دارد: به‌جای نوشتن متدهای تکراری `get_x()` و `set_x()` از روز اول، با ویژگی‌های (Attributes) ساده شروع می‌کنید و هر زمان نیاز به اعتبارسنجی، نرمال‌سازی یا محاسبه پویا پیدا شد، بدون شکستن کد مصرف‌کنندگان (`obj.celsius = 100`) آن را به **`@property`** ارتقا می‌دهید.

### قراردادهای سطح دسترسی

- **`name`** (عمومی / Public): بخشی از رابط پایدار کلاس.
- **`_name`** (محافظت‌شده به صورت قراردادی / Protected): جزئیات پیاده‌سازی داخلی؛ مصرف‌کنندگان بیرونی نباید مستقیماً به آن دست بزنند.
- **`__name`** (تغییر نام خودکار / Name Mangling): پایتون نام `__audit_tag` را درون `Temperature` به `_Temperature__audit_tag` تبدیل می‌کند. هدف این مکانیزم جلوگیری از تداخل اتفاقی نام‌ها در سلسله‌مراتب وراثت است، **نه** امنیت رمزنگاری.

### متدهای نمونه، `@classmethod` و `@staticmethod`

| دکوریتور | آرگومان اول | کاربرد اصلی |
| :--- | :--- | :--- |
| *(ندارد)* | `self` (نمونه) | کار با وضعیت (State) یک نمونه خاص. |
| `@classmethod` | `cls` (کلاس) | سازنده‌های جایگزین (`Temperature.from_celsius(100)`) که با زیرکلاس‌ها نیز سازگارند (`cls(...)`). |
| `@staticmethod` | *(ندارد)* | تابع کمکی خالص که از نظر مفهومی به فضای نام کلاس تعلق دارد (`is_freezing_celsius(-5)`). |

### بهینه‌سازی حافظه و ایمنی با `__slots__`

به‌صورت پیش‌فرض هر نمونه در پایتون یک دیکشنری پویا (`__dict__`) برای نگهداری ویژگی‌هایش دارد. برای کلاس‌هایی که هزاران یا میلیون‌ها نمونه از آن‌ها ساخته می‌شود (مثل نقاط، گره‌ها و رویدادها)، تعریف `__slots__ = ("x", "y")` دیکشنری اختصاصی هر نمونه را حذف و با ساختار ثابت C جایگزین می‌کند؛ این کار مصرف حافظه را به‌طور محسوسی کاهش می‌دهد (اغلب ۴۰ تا ۶۰ درصد)، دسترسی به ویژگی‌ها را سریع‌تر می‌کند و خطاهای تایپی مانند `point.z = 3` را فوراً با `AttributeError` می‌گیرد.

---

## ۲. وراثت، وراثت الماسی، الگوریتم C3 MRO و ترکیب (Composition)

وقتی یک کلاس از چند کلاس پایه ارث می‌برد — به‌خصوص در **وراثت الماسی (Diamond Inheritance)** که در آن `CombinedHandler` هم از `StripMixin` و هم از `UppercaseMixin` ارث می‌برد و هر دو فرزند `BaseHandler` هستند — پایتون با استفاده از **الگوریتم خطی‌سازی C3** یک **ترتیب حل متد (Method Resolution Order یا MRO)** قطعی محاسبه می‌کند.

در زمان اجرا می‌توانید MRO هر کلاسی را با `ClassName.mro()` یا `ClassName.__mro__` مشاهده کنید:

```text
CombinedHandler -> StripMixin -> UppercaseMixin -> BaseHandler -> object
```

### متد همکارانه `super()`

دستور `super()` به معنای «صدازدن والد مستقیم» نیست؛ بلکه به معنای **«صدازدن کلاس بعدی در زنجیره `type(self).__mro__`»** است. وقتی همه کلاس‌ها در سلسله‌مراتب الماسی به‌شکل همکارانه `super().handle(...)` را صدا بزنند، `BaseHandler.handle` **دقیقاً یک بار** اجرا می‌شود نه دو بار. اما اگر زیرکلاسی نام والد را مستقیم صدا بزند (`BaseHandler.handle(self, ...)`), زنجیره میکسین‌های هم‌تراز را می‌شکند.

### ترجیح ترکیب (Composition) بر وراثت عمیق

درخت‌های وراثت عمیق باعث وابستگی شدید زیرکلاس‌ها به جزئیات داخلی کلاس پایه می‌شوند و ترکیب انعطاف‌پذیر رفتارها را دشوار می‌کنند. در مقابل، **ترکیب (Composition)** (رابطه «دارایِ» به‌جای «نوعی از») اشیا را با تزریق وابستگی‌های کوچک و مستقل می‌سازد (مانند ارسال لیستی از مراحل تبدیل به `TextPipeline`). وراثت را به روابط واضح «نوعی از»، میکسین‌های کوچک بدون وضعیت یا رابط‌های انتزاعی محدود کنید.

---

## ۳. ابزارهای شیءگرایی مدرن: `dataclasses`، `Enum`، `abc.ABC` و `typing.Protocol`

### دکوریتور `@dataclass` (پایتون ۳.۷ به بعد؛ `slots=True` از ۳.۱۰)

برای کلاس‌های داده‌محور، `@dataclass` به‌صورت خودکار متدهای `__init__`، `__repr__` و `__eq__` را تولید می‌کند:

```python
from dataclasses import dataclass, field

@dataclass(frozen=True, slots=True)
class JobSpec:
    job_id: str
    tags: tuple[str, ...] = field(default_factory=tuple)
```

- **`frozen=True`**: نمونه‌ها را تغییرناپذیر (پرتاب `FrozenInstanceError` هنگام انتساب) و قابل هش‌کردن (مناسب برای کلید دیکشنری و مجموعه، به شرط تغییرناپذیر بودن فیلدها) می‌کند.
- **`slots=True`** (پایتون ۳.۱۰+): به‌صورت خودکار `__slots__` می‌سازد تا مصرف حافظه کاهش یابد.
- **`field(default_factory=list)`**: برای مقادیر پیش‌فرض تغییرپذیر الزامی است؛ هرگز در Dataclass ننویسید `items: list[str] = []` (پایتون خود جلوی آن را با `ValueError` می‌گیرد).

### `Enum` و `IntEnum`

رشته‌ها و کدهای عددی جادویی را با `enum.Enum` (ثابت‌های نمادین دقیق مثل `JobStatus.PENDING`) یا `enum.IntEnum` (زمانی که مقایسه عددی مثل `Priority.HIGH > Priority.LOW` واقعاً مدنظر است) جایگزین کنید.

### رابط اسمی (`abc.ABC`) در برابر رابط ساختاری (`typing.Protocol`)

پایتون دو نوع چندریختی مکمل را پشتیبانی می‌کند:

1. **زیرنوع اسمی (`abc.ABC` + `@abstractmethod`):** مستلزم ارث‌بری صریح است (`class EmailNotifier(Notifier):`). تلاش برای نمونه‌سازی از زیرکلاسی که متد انتزاعی را پیاده‌سازی نکرده باشد بلافاصله با `TypeError` متوقف می‌شود. مناسب زمانی که سلسله‌مراتب تحت کنترل شماست و می‌خواهید پیاده‌سازی را در زمان اجرا اجبار کنید.
2. **زیرنوع ساختاری / Duck Typing ایستا (`typing.Protocol`):** هر کلاسی که امضای متدهای مورد انتظار (`def send(self, message: str) -> str: ...`) را داشته باشد، **بدون هیچ ارث‌بری صریحی** پروتکل `SupportsSend` را برآورده می‌کند. عالی برای جداسازی ماژول‌ها، سازگاری با کلاس‌های کتابخانه‌های خارجی و تست‌نویسی آسان. افزودن `@runtime_checkable` امکان بررسی `isinstance(obj, SupportsSend)` در زمان اجرا را فراهم می‌کند (البته فقط وجود نام متد را بررسی می‌کند نه امضای کامل پارامترها را).

---

## ۴. مثال‌های قابل اجرا

### مثال ۱: [`001_classes_properties_and_slots.py`](examples/001_classes_properties_and_slots.py)
- **هدف:** پیاده‌سازی کلاس اعتبارسنجی‌شده `Temperature` با `@property`، سازنده‌های `@classmethod` (`from_celsius`، `from_fahrenheit`)، متد کمکی `@staticmethod`، ویژگی تغییرنام‌یافته (`__audit_tag`) و مقایسه مصرف حافظه `RegularPoint` و `SlottedPoint` با `sys.getsizeof()`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 010_Object_Oriented_Programming/examples/001_classes_properties_and_slots.py`
  - لینوکس/مک: `python3 010_Object_Oriented_Programming/examples/001_classes_properties_and_slots.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** چاپ دماهای تبدیل‌شده به سلسیوس و کلوین، جلوگیری از مقدار نامعتبر `-300.0 C` با `ValueError`، گزارش حافظه کمتر برای `SlottedPoint` نسبت به `RegularPoint + __dict__`، و پرتاب `AttributeError` هنگام تلاش برای افزودن `slotted.z = 3.0`.
- **محدودیت‌های مهم:** تابع `sys.getsizeof()` اندازه سطحی آبجکت را می‌سنجد نه گراف بازگشتی اشیای داخلی؛ اما جمع اندازه نمونه و `__dict__` تفاوت سربار حافظه را به‌درستی نشان می‌دهد.

### مثال ۲: [`002_inheritance_mro_and_composition.py`](examples/002_inheritance_mro_and_composition.py)
- **هدف:** بررسی C3 MRO در یک وراثت الماسی (`CombinedHandler -> StripMixin -> UppercaseMixin -> BaseHandler -> object`)، اثبات اجرای دقیقاً یک‌باره `BaseHandler` با `super()` همکارانه، و مقایسه آن با طراحی مبتنی بر ترکیب در کلاس `TextPipeline`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 010_Object_Oriented_Programming/examples/002_inheritance_mro_and_composition.py`
  - لینوکس/مک: `python3 010_Object_Oriented_Programming/examples/002_inheritance_mro_and_composition.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** چاپ زنجیره کامل MRO، ردیابی اجرا `['CombinedHandler', 'StripMixin', 'UppercaseMixin', 'BaseHandler']` با خروجی `'HELLO MRO'`، و نمایش خروجی `'[PROCESSED] HELLO COMPOSITION'` از `TextPipeline`.
- **محدودیت‌های مهم:** وراثت چندگانه همکارانه نیازمند هماهنگی امضای متدها در کل زنجیره (معمولاً با `**kwargs` در فریم‌ورک‌های بزرگ) است.

### مثال ۳: [`003_dataclasses_abc_and_protocols.py`](examples/003_dataclasses_abc_and_protocols.py)
- **هدف:** ترکیب `@dataclass(frozen=True, slots=True)`، `Enum`/`IntEnum`، `abc.ABC` و `typing.Protocol` با `@runtime_checkable` برای نمایش تغییرناپذیری، مقایسه اولویت‌ها و ارسال چندریختی پیام روی کلاس‌های نامرتبط (`EmailNotifier` و `ConsoleAlert`).
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 010_Object_Oriented_Programming/examples/003_dataclasses_abc_and_protocols.py`
  - لینوکس/مک: `python3 010_Object_Oriented_Programming/examples/003_dataclasses_abc_and_protocols.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** تایید `Priority.HIGH > Priority.LOW`، شکار `FrozenInstanceError` هنگام تلاش برای تغییر فیلد، مقایسه `isinstance(console, Notifier) == False` در برابر `isinstance(console, SupportsSend) == True` و ارسال موفق پیام با هر دو کانال.
- **محدودیت‌های مهم:** `@runtime_checkable` در زمان اجرا تنها وجود نام متدها را چک می‌کند؛ برای بررسی دقیق نوع پارامترها و خروجی باید از ابزارهای بررسی نوع ایستا (`mypy`/`pyright`) استفاده کرد.

---

## ۵. اشتباهات رایج و دام‌ها

1. **ویژگی کلاس تغییرپذیر مشترک میان همه نمونه‌ها:** نوشتن `tags = []` در بدنه کلاس باعث می‌شود همه نمونه‌ها به *یک لیست واحد* اشاره کنند. همیشه کانتینرهای تغییرپذیر را داخل `__init__` یا با `field(default_factory=list)` بسازید.
2. **بازگشت بی‌نهایت در `@property`:** نوشتن `self.kelvin = value` درون `@kelvin.setter` خودِ Setter را به‌طور بازگشتی صدا می‌زند و به `RecursionError` می‌رسد. مقدار واقعی را در ویژگی جداگانه‌ای مثل `self._kelvin` ذخیره کنید.
3. **ارث‌بری از کلاس دارای `__slots__` بدون تعریف `__slots__` در فرزند:** اگر زیرکلاس `__slots__` نداشته باشد، پایتون دوباره برای آن `__dict__` می‌سازد و صرفه‌جویی حافظه از بین می‌رود.
4. **سوءاستفاده از وراثت برای استفاده مجدد از کد:** ارث‌بری `OrderService` از `DatabaseConnection` صرفاً برای دسترسی به `.query()` اصل «نوعی از» را نقض کرده و تست‌نویسی را دشوار می‌کند؛ اتصال را از طریق `__init__` تزریق کنید.
5. **تصور تغییرناپذیری عمیق با `frozen=True`:** این گزینه مانع انتساب مجدد به فیلدها می‌شود، اما اگر فیلدی از نوع `list` باشد همچنان با `.append()` تغییر می‌کند؛ برای تغییرناپذیری واقعی از `tuple` استفاده کنید.

---

## ۶. تمرین‌های کوتاه

1. **کلاس `BankAccount` با `@property` و `@classmethod`:** کلاسی با `__slots__` بنویسید که موجودی منفی را رد کند، متدهای `deposit()` و `withdraw()` داشته باشد و یک سازنده `@classmethod` به نام `from_dict(data: dict)` ارائه دهد.
2. **بازآرایی وراثت به ترکیب:** یک ساختار سه‌لایه `EncryptedCompressedFileWriter` را با تعریف پروتکل `Writer` و کلاس‌های پوشش‌دهنده قابل ترکیب (`CompressedWriter` و `EncryptedWriter`) بازطراحی کنید.
3. **پیکربندی تغییرناپذیر با اعتبارسنجی:** یک `@dataclass(frozen=True, slots=True)` به نام `RetryPolicy` بسازید که در متد `__post_init__` شرط‌های `max_attempts >= 1` و `backoff_seconds >= 0` را بررسی کند و نشان دهید دو نمونه برابر در یک `set` ادغام می‌شوند.

</div>
