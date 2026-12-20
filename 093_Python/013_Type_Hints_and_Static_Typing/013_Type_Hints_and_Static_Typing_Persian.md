<div dir="rtl">

# فصل ۰۱۳: راهنمای نوع (Type Hints) و تایپینگ ایستا در پایتون

**زبان:** فارسی | [English](./013_Type_Hints_and_Static_Typing_English.md)  
**مسیر یابی:** [فهرست دوره](../README_Persian.md) | [← فصل قبلی: فصل ۰۱۲ — تکرارگرها، مولدها و دکوراتورها](../012_Iterators_Generators_and_Decorators/012_Iterators_Generators_and_Decorators_Persian.md) | [فصل بعدی: فصل ۰۱۴ — همزمانی، موازی‌سازی و Asyncio →](../014_Concurrency_Parallelism_and_Asyncio/014_Concurrency_Parallelism_and_Asyncio_Persian.md)

---

## ۱. چرا تایپینگ ایستا در یک زبان پویا (Dynamically Typed) اهمیت دارد؟

پایتون در زمان اجرا همچنان یک زبان **دارای نوع پویا** است: متغیرها در حافظه نوع ثابت ندارند، خودِ اشیا اطلاعات نوعشان را حمل می‌کنند و مفسر CPython به‌صورت خودکار آرگومان‌هایی را که با Type Hint همخوانی ندارند رد **نمی‌کند**. از **PEP 484** (پایتون ۳.۵) به بعد و با تکامل در نسخه‌های ۳.۹ تا ۳.۱۲، پایتون مدل **تایپینگ تدریجی (Gradual Typing)** را پذیرفت: شما می‌توانید به هر اندازه‌ای که نیاز دارید کدتان را حاشیه‌نویسی نوع کنید و ابزارهای تحلیل ایستا (`mypy`، `pyright`، `pyre`) پیش از اجرای برنامه سازگاری نوع‌ها را بررسی کنند.

### مزایای واقعی در پروژه‌های صنعتی

- **کشف دسته‌های مهمی از باگ‌ها پیش از اجرا**: نبود بررسی `None` (خطای معروف `AttributeError: 'NoneType' object has no attribute ...`)، جابه‌جا فرستادن آرگومان‌ها (`user_id` به‌جای `order_id`) و کلیدهای اشتباه در دیکشنری‌ها همان لحظه در ادیتور و CI شناسایی می‌شوند.
- **بازآرایی (Refactoring) ایمن در کدبیس‌های بزرگ**: تغییر نوع خروجی یک تابع یا نام یک فیلد بلافاصله همه محل‌های فراخوانی متأثر را علامت‌گذاری می‌کند.
- **تجربه عالی در IDE**: تکمیل خودکار کد، مستندات لحظه‌ای و پرش به تعریف‌ها مستقیماً از Type Hintها تغذیه می‌کنند.
- **مستندسازی زنده**: امضای توابع قرارداد ورودی و خروجی را شفاف بیان می‌کند و برخلاف کامنت‌های متنی، به‌راحتی قدیمی و ناهماهنگ نمی‌شود.
- **یکپارچگی با فریم‌ورک‌های زمان اجرا**: ابزارهای مدرن مانند **FastAPI**، **Pydantic**، **SQLAlchemy 2.0** و **Typer** در زمان اجرا Type Hintها را بازبینی (Introspect) می‌کنند تا اعتبارسنجی داده، پارس کردن درخواست و تزریق وابستگی را انجام دهند.

> **مدل ذهنی کلیدی:** به‌صورت پیش‌فرض، Type Hintها صرفاً فراداده (Metadata) هستند که در `__annotations__` ذخیره می‌شوند و **هیچ اعمال اجباری در زمان اجرا ندارند**، مگر اینکه یک بررسی‌کننده ایستا (`mypy` / `pyright`) اجرا کنید یا خودتان در زمان اجرا آن‌ها را بخوانید (مانند مثال 003).

---

## ۲. حاشیه‌نویسی پایه، جنریک‌های داخلی و Unionها

از پایتون ۳.۹ (**PEP 585**) و پایتون ۳.۱۰ (**PEP 604**) دیگر به `typing.List`، `typing.Dict`، `typing.Union` و `typing.Optional` قدیمی نیاز ندارید. مستقیماً از کالکشن‌های داخلی و عملگر `|` استفاده کنید.

```python
from __future__ import annotations


def normalize_scores(
    scores: list[float],
    weights: dict[str, float],
    default_label: str | None = None,
) -> tuple[float, str]:
    """Compute an average score and attach a label."""
    average = sum(scores) / len(scores) if scores else 0.0
    label = default_label if default_label is not None else "standard"
    return average, label
```

### رایج‌ترین حاشیه‌نویسی‌های کالکشن

| حاشیه‌نویسی | معنا |
| --- | --- |
| `list[str]` | لیست تغییرپذیر از رشته‌ها |
| `dict[str, int]` | دیکشنری با کلیدهای رشته‌ای و مقادیر صحیح |
| `set[int]` | مجموعه اعداد صحیح یکتا |
| `tuple[int, str]` | تاپل با طول ثابت ۲ شامل یک عدد صحیح و یک رشته |
| `tuple[float, ...]` | تاپل همگن با طول متغیر از اعداد اعشاری |
| `Sequence[str]` | دنباله خواندنی مرتب (`list`، `tuple`، `str` و...) — گزینه برتر برای ورودی توابع |
| `Mapping[str, Any]` | نگاشت کلید-مقدار خواندنی (`dict` و...) — گزینه برتر برای ورودی توابع |

### تفاوت `Any` و `object`

- **`Any`** بررسی نوع ایستا را برای آن مقدار خاموش می‌کند؛ هر متد یا صفتی روی `Any` بدون خطا پذیرفته می‌شود. از آن با احتیاط استفاده کنید (مثلاً برای JSON خام پیش از اعتبارسنجی).
- **`object`** ابرنوع همه اشیا در پایتون است. هر مقداری را می‌توان به پارامتری از نوع `object` داد، **اما** ابزار بررسی نوع اجازه نمی‌دهد متدهای دلخواه را روی آن صدا بزنید تا زمانی که نوع آن را محدود (Narrow) کنید (مثلاً با `isinstance`).

---

## ۳. نوع‌های بیانی دامنه: `Literal`، `Final`، `NewType` و `TypedDict`

### `Literal` — مجموعه محدود مقادیر مجاز

وقتی یک پارامتر تنها چند مقدار ثابت مشخص می‌پذیرد (مانند وضعیت سفارش یا ارز)، `Literal` بدون نیاز به ساخت کلاس `Enum` از خطاهای تایپی جلوگیری می‌کند:

```python
from typing import Literal

OrderStatus = Literal["pending", "paid", "shipped", "cancelled"]


def set_status(order_id: int, status: OrderStatus) -> None:
    print(f"Order {order_id} -> {status}")
```

### `Final` — جلوگیری از انتساب مجدد

`Final` به بررسی‌کننده نوع اعلام می‌کند که این ثابت ماژول یا ویژگی کلاس هرگز نباید مقداردهی مجدد یا در زیرکلاس بازنویسی شود:

```python
from typing import Final

MAX_RETRIES: Final[int] = 5
```

### `NewType` — ایمنی اسمی با سربار زمان اجرای صفر

فرض کنید هم `user_id` و هم `order_id` عدد صحیح هستند. یک Alias ساده مثل `UserId = int` جلوی ارسال اشتباهی `order_id` به‌جای `user_id` را نمی‌گیرد. `NewType` یک نوع **ایستای متمایز** می‌سازد اما در زمان اجرا هیچ سرباری ندارد و دقیقاً همان مقدار اصلی را برمی‌گرداند:

```python
from typing import NewType

UserId = NewType("UserId", int)
OrderId = NewType("OrderId", int)

uid = UserId(42)  # At runtime, uid is simply the int 42!
```

### `TypedDict` — تعریف اسکیما برای دیکشنری‌های ساختاریافته

هنگام کار با داده‌های JSON یا پاسخ‌های API که به‌شکل `dict` ساده هستند، `TypedDict` نام دقیق کلیدها و نوع مقادیر را مشخص می‌کند. برای ترکیب کلیدهای اجباری و اختیاری با سازگاری کامل روی **پایتون ۳.۱۰ و ۳.۱۲**، از ارث‌بری دو سطحی (کلاس پایه `total=True` و زیرکلاس `total=False`) استفاده کنید:

```python
from typing import TypedDict


class OrderBase(TypedDict):
    order_id: int
    total: float


class OrderPayload(OrderBase, total=False):
    coupon_code: str | None
```

*(نکته: در پایتون ۳.۱۱ به بعد `typing.Required` و `typing.NotRequired` نیز اضافه شده‌اند تا کلیدهای اجباری و اختیاری در یک کلاس واحد ترکیب شوند.)*

---

## ۴. جنریک‌ها (Generics)، واریانس و محفظه‌های قابل استفاده مجدد

جنریک‌ها به شما اجازه می‌دهند کلاس‌ها و توابعی بنویسید که رابطه دقیق بین نوع ورودی و خروجی را بدون افتادن به دام `Any` حفظ کنند.

### سینتکس سازگار با پایتون ۳.۱۰ به بعد (`TypeVar` + `Generic[T]`)

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        self._items.append(item)

    def pop(self) -> T:
        return self._items.pop()
```

با پارامتر `bound=...` (مثلاً `T = TypeVar("T", bound=Identifiable)`) می‌توانید تضمین کنید که `T` حتماً ویژگی‌ها یا متدهای مشخصی دارد.

### سینتکس مدرن پایتون ۳.۱۲ به بعد (PEP 695)

پایتون ۳.۱۲ سینتکس فشرده‌تری معرفی کرد که نیاز به تعریف جداگانه `TypeVar` را حذف می‌کند:

```python
# Python 3.12+ only (PEP 695)
class Stack[T]:
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        self._items.append(item)

    def pop(self) -> T:
        return self._items.pop()


type Point = tuple[float, float]
```

> **نکته سازگاری:** اگر پروژه یا کتابخانه شما از پایتون ۳.۱۰ یا ۳.۱۱ پشتیبانی می‌کند، همچنان از `TypeVar` و `Generic[T]` استفاده کنید (روی ۳.۱۰، ۳.۱۱ و ۳.۱۲ یکسان کار می‌کند).

### درک سریع واریانس (Variance)

چرا بررسی‌کننده نوع اجازه نمی‌دهد `list[Dog]` را به تابعی با ورودی `list[Animal]` بدهید؟
زیرا `list` **تغییرپذیر** (و بنابراین **Invariant / ناوردایی**) است: اگر تابع داخل خودش `animals.append(Cat())` اجرا کند، لیست `list[Dog]` شما خراب می‌شود!
- **Covariant (هم‌وردا)** (محفظه‌های خواندنی مانند `Sequence[T]` و `tuple[T, ...]`): `Sequence[Dog]` در جای `Sequence[Animal]` پذیرفته می‌شود.
- **Invariant (ناوردا)** (محفظه‌های تغییرپذیر مانند `list[T]` و `dict[K, V]`): تطابق دقیق نوع لازم است.
- **Contravariant (پادوردا)** (پارامترهای ورودی توابع مانند `Callable[[Animal], None]`): تابعی که هر `Animal` را پردازش می‌کند، به‌راحتی می‌تواند `Dog` را هم پردازش کند.

---

## ۵. تایپینگ ساختاری (`Protocol`) و `Callable`

شیءگرایی سنتی بر **زیرنوع اسمی (Nominal Subtyping)** و ارث‌بری از کلاس پایه (`ABC`) تکیه دارد. سبک اصیل پایتون یعنی Duck Typing در جهان تایپینگ ایستا با **`typing.Protocol`** بیان می‌شود:

```python
from typing import Protocol, runtime_checkable


@runtime_checkable
class Identifiable(Protocol):
    @property
    def id(self) -> int:
        ...
```

هر کلاسی که ویژگی `id -> int` را ارائه دهد، **بدون نیاز به ارث‌بری از `Identifiable`** به‌صورت ساختاری با آن سازگار است. این ویژگی وابستگی شدید بین ماژول‌های دامنه و کتابخانه‌های بیرونی را حذف می‌کند. دکوراتور `@runtime_checkable` امکان بررسی `isinstance(obj, Identifiable)` را در زمان اجرا فراهم می‌آورد (دقت کنید این بررسی فقط وجود نام ویژگی‌ها را چک می‌کند، نه امضای دقیق نوع‌ها را).

### حاشیه‌نویسی توابع مرتبه بالا با `Callable`

برای مشخص کردن نوع توابع callback و استراتژی‌ها از `Callable[[Arg1Type, Arg2Type], ReturnType]` استفاده می‌کنیم:

```python
from collections.abc import Callable


def apply_filter(items: list[int], predicate: Callable[[int], bool]) -> list[int]:
    return [x for x in items if predicate(x)]
```

*(از پایتون ۳.۹ به بعد، `collections.abc.Callable` نسبت به `typing.Callable` ترجیح داده می‌شود، هرچند هر دو به‌طور کامل کار می‌کنند.)*

---

## ۶. محدودسازی نوع (Type Narrowing) و `TypeGuard`

ابزارهای بررسی ایستا شاخه‌های کنترلی مانند `if x is not None:` و `if isinstance(x, str):` را ردیابی می‌کنند و نوع‌های Union را به‌صورت خودکار محدود می‌کنند. هرگاه نیاز به یک تابع کمکی سفارشی برای اعتبارسنجی دارید (مثل بررسی اینکه همه اعضای یک `list[object]` رشته هستند)، خروجی را **`TypeGuard[TargetType]`** (پایتون ۳.۱۰ به بعد) قرار دهید:

```python
from typing import TypeGuard


def is_list_of_strings(values: list[object]) -> TypeGuard[list[str]]:
    return all(isinstance(item, str) for item in values)
```

در داخل بدنه `if is_list_of_strings(payload):`، بررسی‌کننده نوع به‌صورت ایمن نوع `payload` را به `list[str]` محدود می‌کند. *(در پایتون ۳.۱۳، `typing.TypeIs` برای محدودسازی دوطرفه در هر دو شاخه `if` و `else` اضافه شده است.)*

---

## ۷. `Annotated` و بازبینی زمان اجرا (Runtime Introspection)

ساختار `typing.Annotated[BaseType, metadata_1, metadata_2, ...]` امکان الصاق فراداده‌های دلخواه به نوع را فراهم می‌کند بدون آنکه رفتار ابزار بررسی ایستا نسبت به `BaseType` تغییر کند.

```python
from dataclasses import dataclass
from typing import Annotated


@dataclass(frozen=True)
class Range:
    min_value: float
    max_value: float


Age = Annotated[int, Range(13, 120)]
```

در زمان اجرا، کتابخانه‌ها با سه ابزار از ماژول `typing` این اطلاعات را می‌خوانند:
1. **`get_type_hints(cls_or_fn, include_extras=True)`**: ارجاع‌های رشته‌ای و پیشرو (Forward References، به‌ویژه با `from __future__ import annotations`) را حل می‌کند و فراداده‌های `Annotated` را حفظ می‌نماید.
2. **`get_origin(tp)`**: نوع ظرف/پوشش بیرونی را برمی‌گرداند (مثلاً `list` برای `list[str]`، `Annotated` برای `Annotated[int, ...]` و `types.UnionType` برای `int | None`).
3. **`get_args(tp)`**: تاپل آرگومان‌های نوع را برمی‌گرداند (مثلاً `(str,)` برای `list[str]` و `(int, Range(13, 120))` برای `Age`).

دقیقاً همین مکانیزم پایه و اساس **FastAPI** (`Query(...)`, `Depends(...)`) و **Pydantic** (`Field(gt=0)`) است.

---

## ۸. اجرای بررسی‌کننده‌های نوع ایستا (`mypy` و `pyright`)

برای اعمال بررسی نوع در محیط توسعه و پایپ‌لاین CI:

```bash
# Using mypy (optional third-party tool)
mypy src/ --strict

# Using pyright (optional third-party tool, also powers Pylance in VS Code)
pyright src/
```

هرگاه ناچار به نادیده گرفتن یک خطای خاص شدید، همیشه کد خطا را مشخص کنید و از `# type: ignore` کلی بپرهیزید:

```python
raw_value: int = external_untyped_call()  # type: ignore[assignment]
```

همچنین قرار دادن `from __future__ import annotations` در ابتدای فایل کمک می‌کند ارجاع به کلاس‌هایی که پایین‌تر تعریف شده‌اند بدون خطا و بدون نیاز به رشته‌کردن دستی انجام شود.

---

## ۹. مثال‌های قابل اجرا

تمامی مثال‌های زیر صرفاً از کتابخانه استاندارد پایتون استفاده می‌کنند و روی هر دو نسخه پایتون ۳.۱۰ و ۳.۱۲ بدون وابستگی خارجی اجرا می‌شوند.

### مثال ۰۰۱: [001_basic_types_unions_and_typeddict.py](./examples/001_basic_types_unions_and_typeddict.py)
- **هدف:** نمایش جنریک‌های داخلی (`list[str]`، `dict[UserId, str]`)، نوع Union (`str | None`)، `Literal`، `Final`، `TypedDict` دو سطحی و هویت زمان اجرای `NewType`.
- **اجرا در ویندوز:** `cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/001_basic_types_unions_and_typeddict.py`
- **اجرا در لینوکس/مک:** `python3 013_Type_Hints_and_Static_Typing/examples/001_basic_types_unions_and_typeddict.py`
- **ورودی:** داده‌های نمونه داخلی بدون نیاز به ورودی تعاملی.
- **خلاصه خروجی مورد انتظار:** نمایش یکسان بودن زمان اجرای `UserId(101) == 101` با نوع `int`، جست‌وجوی ایمیل با خروجی `str | None`، نمایش خلاصه سفارش در وضعیت `pending` و سپس `paid` با جمع `144.49 USD` و تأیید تمامی `assert`ها.
- **محدودیت‌ها:** رفتار زمان اجرا را نشان می‌دهد؛ برای مشاهده رد شدن ایستا هنگام جابه‌جایی `UserId` و `OrderId` باید `mypy` یا `pyright` را روی نسخه دست‌کاری‌شده اجرا کنید.

### مثال ۰۰۲: [002_generics_protocols_and_callable.py](./examples/002_generics_protocols_and_callable.py)
- **هدف:** پیاده‌سازی مخزن جنریک `InMemoryRepository[T]` مقید به پروتکل `@runtime_checkable` به‌نام `Identifiable`، همراه با فیلتر و نگاشت `Callable` و تابع محدودکننده `TypeGuard[list[str]]`.
- **اجرا در ویندوز:** `cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/002_generics_protocols_and_callable.py`
- **اجرا در لینوکس/مک:** `python3 013_Type_Hints_and_Static_Typing/examples/002_generics_protocols_and_callable.py`
- **ورودی:** دیتاکلاس‌های نمونه `Product` و `Customer`.
- **خلاصه خروجی مورد انتظار:** تأیید انطباق ساختاری `Product` با `Identifiable` و رد شدن `dict` ساده، لیست محصولات موجود بالای ۴۰ دلار (`Laptop Stand` و `Webcam 4K`)، نگاشت برچسب‌ها و پذیرش/رد ورودی‌ها توسط `TypeGuard`.
- **محدودیت‌ها:** `@runtime_checkable` در زمان اجرا فقط وجود ویژگی‌ها را می‌سنجد و امضای کامل متدها را بررسی نمی‌کند.

### مثال ۰۰۳: [003_annotated_and_runtime_introspection.py](./examples/003_annotated_and_runtime_introspection.py)
- **هدف:** استفاده از `Annotated`، `get_type_hints(..., include_extras=True)`، `get_origin` و `get_args` برای ساخت یک موتور اعتبارسنجی سبک شبیه معماری داخلی FastAPI و Pydantic.
- **اجرا در ویندوز:** `cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/003_annotated_and_runtime_introspection.py`
- **اجرا در لینوکس/مک:** `python3 013_Type_Hints_and_Static_Typing/examples/003_annotated_and_runtime_introspection.py`
- **ورودی:** یک نمونه معتبر و یک نمونه عمداً نامعتبر از `UserRegistration`.
- **خلاصه خروجی مورد انتظار:** چاپ `origin` و `args` برای هر فیلد، برگرداندن لیست خطای خالی `[]` برای کاربر معتبر، و گزارش ۴ خطای دقیق نوع، بازه و طول رشته برای کاربر نامعتبر.
- **محدودیت‌ها:** یک اعتبارسنج آموزشی برای نوع‌های پایه، `list[T]`، Unionها و دو قانون فراداده است؛ برای پروژه‌های تولیدی از Pydantic استفاده کنید.

---

## ۱۰. اشتباهات رایج و تله‌ها

1. **تصور اعمال خودکار Type Hint در زمان اجرا:** ارسال `int` به `def greet(name: str)` خودبه‌خود `TypeError` نمی‌دهد تا وقتی عملیاتی روی آن شکست بخورد یا اعتبارسنجی انجام شود.
2. **استفاده بیش‌ازحد از `Any` به‌جای `object` یا `Generic[T]`:** `Any` بررسی نوع را در سراسر مسیر فراخوانی خاموش می‌کند.
3. **تعریف ورودی‌ها به‌شکل `list[Animal]` به‌جای `Sequence[Animal]`:** به‌دلیل ناوردایی `list`، ارسال `list[Dog]` یا تاپل با خطای نوع مواجه می‌شود.
4. **فراموش کردن `include_extras=True` در `get_type_hints()`:** بدون آن، `Annotated[int, Range(1, 10)]` به `int` ساده تبدیل شده و فراداده‌ها حذف می‌شوند.
5. **نادیده گرفتن `types.UnionType` در بازبینی زمان اجرا:** در پایتون ۳.۱۰+، `get_origin(int | None)` مقدار `types.UnionType` می‌دهد ولی `get_origin(Union[int, None])` مقدار `typing.Union`. همیشه هر دو را بررسی کنید: `origin in (typing.Union, types.UnionType)`.
6. **استفاده از `# type: ignore` بدون کد خطا:** همیشه کد دقیق خطا را ذکر کنید (`# type: ignore[arg-type]`) تا باگ‌های دیگر پنهان نشوند.

---

## ۱۱. تمرین‌های کوتاه

1. **بارگذار پیکربندی با TypedDict:** یک `DatabaseConfig(TypedDict)` با کلیدهای اجباری `host: str` و `port: int` و کلیدهای اختیاری `ssl_mode: Literal["disable", "require"]` و `timeout_seconds: float` بسازید. تابع `build_dsn(cfg: DatabaseConfig) -> str` را پیاده‌سازی کنید و رفتار پیش‌فرض را هنگام نبود کلیدهای اختیاری تست کنید.
2. **کش مبتنی بر Protocol:** یک `Serializer(Protocol)` شامل `dumps(self, obj: Any) -> str` و `loads(self, raw: str) -> Any` تعریف کنید. دو کلاس مستقل (`JsonSerializer` و `CsvRowSerializer`) بدون ارث‌بری از آن بنویسید و یک کلاس جنریک `CachedStore[T]` بسازید که هر `Serializer` را بپذیرد.
3. **توسعه اعتبارسنج زمان اجرا:** مثال ۰۰۳ را گسترش دهید و یک فراداده `Pattern(regex: str)` برای `Annotated[str, Pattern(r"^[a-z0-9_]+$")]` به همراه پشتیبانی از اعتبارسنجی `dict[str, int]` با استفاده از `get_origin` و `get_args` اضافه کنید.

</div>
