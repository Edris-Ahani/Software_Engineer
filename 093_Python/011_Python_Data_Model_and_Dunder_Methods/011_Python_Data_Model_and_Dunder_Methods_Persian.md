<div dir="rtl">

# فصل ۰۱۱: مدل داده پایتون و متدهای Dunder (Python Data Model and Dunder Methods)

> **زبان:** فارسی | [English](011_Python_Data_Model_and_Dunder_Methods_English.md)  
> **ناوبری:** [فهرست دوره](../README_Persian.md) | [← فصل ۰۱۰: برنامه‌نویسی شیءگرا](../010_Object_Oriented_Programming/010_Object_Oriented_Programming_Persian.md) | [فصل ۰۱۲: تکرارگرها، جنراتورها و دکوریتورها →](../012_Iterators_Generators_and_Decorators/012_Iterators_Generators_and_Decorators_Persian.md)

---

## ۱. مدل داده پایتون چیست؟

**مدل داده پایتون (Python Data Model)** رابط یکپارچه‌ای از متدهای ویژه («Dunder» — مخفف Double Underscore) است که به کلاس‌های ساخته‌شده توسط برنامه‌نویس اجازه می‌دهد با نحو اصلی زبان و توابع داخلی پایتون به‌طور طبیعی ادغام شوند. هنگامی که می‌نویسید `len(x)`، `x + y`، `item in container`، `for el in seq`، `sorted(items)` یا `fn(arg)`، پایتون مستقیماً متدهای متناظر روی نوع آبجکت (`__len__`، `__add__`، `__contains__`، `__iter__`، `__lt__`، `__call__`) را صدا می‌زند.

تسلط بر مدل داده، کدهای شما را از متدهای غیرطبیعی مانند `money.add(other)` و `buf.get_length()` به اشیای کاملاً پایتونی تبدیل می‌کند که با تمام کتابخانه استاندارد سازگارند.

---

## ۲. اشیای ارزشی (Value Objects)، نمایش، برابری، هش و عملگرها

### تفاوت `__repr__` و `__str__`

- **`__repr__(self)`** (برای توسعه‌دهنده و خطایابی): باید بدون ابهام باشد و در صورت امکان شبیه کد معتبر پایتونی برای بازسازی آبجکت به نظر برسد (`Money('19.99', 'USD')`). این متد در REPL، دیباگر، Traceback و درون کانتینرها (`print([price])`) استفاده می‌شود.
- **`__str__(self)`** (برای کاربر نهایی): نمایش خوانا و انسانی (`"USD 19.99"`). اگر `__str__` تعریف نشود، پایتون خودکار به `__repr__` رجوع می‌کند؛ بنابراین **همیشه ابتدا `__repr__` را پیاده‌سازی کنید**.

### برابری (`__eq__`)، هش (`__hash__`) و `NotImplemented`

جداول هش در پایتون (کلیدهای `dict` و اعضای `set`) یک اصل ریاضی سخت‌گیرانه دارند:

$$\text{اگر } a == b \text{ باشد، آنگاه } \operatorname{hash}(a) == \operatorname{hash}(b) \text{ حتماً باید برقرار باشد.}$$

- تعریف `__eq__` بدون تعریف `__hash__` به‌صورت خودکار مقدار `__hash__ = None` قرار می‌دهد (کلاس غیرقابل هش می‌شود) تا از خراب شدن `set` و `dict` جلوگیری کند.
- متد `__hash__` را تنها روی اشیای ارزشی **تغییرناپذیر** پیاده‌سازی کنید و فیلدها را با `hash((self._currency, self._amount))` ترکیب نمایید.
- وقتی `__eq__`، `__lt__`، `__add__` یا `__mul__` نوع ناسازگاری دریافت می‌کند، **`NotImplemented` برگردانید** (مستقیماً `TypeError` پرتاب نکنید!). برگرداندن `NotImplemented` به پایتون اجازه می‌دهد پیش از پرتاب `TypeError`، عملگر معکوس عملوند سمت راست (`other.__radd__(self)` یا `other.__rmul__(self)`) را امتحان کند.

### مقایسه‌های غنی و عملگرهای معکوس

- با پیاده‌سازی `__eq__` و `__lt__` و افزودن دکوریتور `@functools.total_ordering`، متدهای `__le__`، `__gt__` و `__ge__` خودکار تولید می‌شوند و اشیای شما با `sorted()`، `min()`، `max()` و `heapq` سازگار خواهند شد.
- پیاده‌سازی هم‌زمان `__mul__(self, factor)` و **`__rmul__(self, factor)`** خاصیت جابه‌جایی ضرب را فراهم می‌کند تا هم `price * 3` و هم `3 * price` کار کنند.

---

## ۳. کانتینرهای سفارشی و پروتکل دنباله (Sequence Protocol)

برای آنکه یک ساختمان داده سفارشی مانند یک دنباله بومی پایتون رفتار کند:

| متد Dunder | زمان فراخوانی | نقش و کاربرد |
| :--- | :--- | :--- |
| `__len__(self)` | `len(c)`، `bool(c)` | تعداد عناصر را برمی‌گرداند (در نبود `__bool__`، درستی/نادرستی کانتینر را نیز تعیین می‌کند). |
| `__getitem__(self, idx)` | `c[i]`، `c[a:b:s]` | پشتیبانی از اندیس عددی (شامل اندیس منفی) و برش (`slice`). |
| `__contains__(self, val)` | `val in c` | بررسی عضویت (در صورت عدم تعریف، پایتون روی `__iter__` جست‌وجوی خطی می‌کند). |
| `__iter__(self)` | `for x in c`، `list(c)` | برگرداندن تکرارگر برای پیمایش ترتیبی عناصر. |
| `__reversed__(self)` | `reversed(c)` | برگرداندن تکرارگر معکوس بدون کپی‌برداری غیرضروری. |

هنگام پیاده‌سازی `__getitem__`، همیشه `isinstance(index, slice)` را بررسی کنید تا برش‌زنی (`buffer[1:3]`) در کنار اندیس‌دهی عددی (`buffer[0]`، `buffer[-1]`) بی‌نقص کار کند.

---

## ۴. توصیف‌گرها (Descriptors) و اشیای فراخوانی‌پذیر (`__call__`)

### توصیف‌گرها در پس‌زمینه پایتون چه می‌کنند؟

**Descriptor** هر آبجکتی است که حداقل یکی از متدهای `__get__`، `__set__` یا `__delete__` را پیاده‌سازی کند. توصیف‌گرها موتور پنهان پشت `@property`، متدهای متصل (Bound Methods)، `@classmethod`، `@staticmethod` و `__slots__` هستند!

وقتی در چند کلاس چندین فیلد مختلف نیاز به اعتبارسنجی بازه عددی یا رشته غیرخالی دارند، تکرار `@property` باعث کد تکراری می‌شود. یک **Data Descriptor** قابل استفاده مجدد این قانون را یک بار کپسوله می‌کند:

```python
class NonEmptyString:
    def __set_name__(self, owner, name: str) -> None:
        self.public_name = name
        self.storage_name = f"_{name}"

    def __get__(self, instance, owner=None):
        if instance is None:
            return self  # Accessed on the class itself (e.g., ServiceConfig.name)
        return getattr(instance, self.storage_name)

    def __set__(self, instance, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{self.public_name} must be a non-empty string")
        setattr(instance, self.storage_name, value.strip())
```

قواعد کلیدی توصیف‌گرها:
1. **`__set_name__(self, owner, name)`** (پایتون ۳.۶+): هنگام ساخت کلاس به‌صورت خودکار صدا زده می‌شود تا توصیف‌گر نام ویژگی خود را بدون تکرار رشته یاد بگیرد.
2. **هرگز مقدار اختصاصی هر نمونه را روی `self` ذخیره نکنید** (آبجکت توصیف‌گر بین *همه* نمونه‌های کلاس `owner` مشترک است!). داده‌ها را روی `instance` ذخیره کنید (`setattr(instance, self.storage_name, value)`).
3. **شرط `if instance is None: return self`** را در `__get__` قرار دهید تا دسترسی از سطح کلاس (`ServiceConfig.port`) خود توصیف‌گر را بدون خطا برگرداند.
4. **اولویت Data در برابر Non-Data Descriptor**: توصیف‌گرهای دارای `__set__` یا `__delete__` بر `instance.__dict__` اولویت دارند، اما توصیف‌گرهای صرفاً دارای `__get__` (مانند توابع) توسط `instance.__dict__` پوشانده می‌شوند.

### اشیای فراخوانی‌پذیر (`__call__`)

پیاده‌سازی `__call__(self, *args, **kwargs)` به شما اجازه می‌دهد یک نمونه کلاس را مانند تابع صدا بزنید (`scaler(100.0)`) و مقدار `callable(scaler)` برابر `True` شود. این الگو برای استراتژی‌های دارای وضعیت، مبدل‌های پیکربندی‌پذیر، کش‌ها و دکوریتورهای مبتنی بر کلاس فوق‌العاده است.

---

## ۵. مثال‌های قابل اجرا

### مثال ۱: [`001_value_object_and_operators.py`](examples/001_value_object_and_operators.py)
- **هدف:** پیاده‌سازی شیء ارزشی تغییرناپذیر `Money` با `Decimal` شامل `__repr__`، `__str__`، `__eq__`، `__hash__`، `@total_ordering` + `__lt__`، `__add__`، `__mul__` و `__rmul__` همراه با محافظت در برابر ارزهای متفاوت.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/001_value_object_and_operators.py`
  - لینوکس/مک: `python3 011_Python_Data_Model_and_Dunder_Methods/examples/001_value_object_and_operators.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** مقایسه `repr(price)` و `str(price)`، محاسبه `price + tax` (`USD 21.59`)، `price * 3` و `3 * price` (`USD 59.97`)، حذف تکراری‌ها در `set`، مرتب‌سازی صعودی، و مسدود کردن جمع `USD` با `EUR` با خطای `ValueError`.
- **محدودیت‌های مهم:** ضرب در `float` عمداً مسدود شده است تا خطای گردکردن ممیز شناور رخ ندهد؛ باید `int` یا `Decimal` ارسال شود.

### مثال ۲: [`002_custom_sequence_container.py`](examples/002_custom_sequence_container.py)
- **هدف:** پیاده‌سازی کانتینر دنباله‌ای جنریک `RingBuffer[T]` با ظرفیت ثابت و پشتیبانی کامل از `len()`، `bool()`، اندیس‌دهی مثبت و منفی، برش (`buffer[1:3]`)، بررسی عضویت (`in`)، پیمایش عادی و `reversed()`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/002_custom_sequence_container.py`
  - لینوکس/مک: `python3 011_Python_Data_Model_and_Dunder_Methods/examples/002_custom_sequence_container.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** بررسی خالی بودن اولیه (`bool(buffer)=False`)، افزودن ۶ رویداد در بافر با ظرفیت ۴ و نگهداری `['e3', 'e4', 'e5', 'e6']`، نمایش اندیس‌دهی، برش، عضویت و پیمایش رفت و معکوس.
- **محدودیت‌های مهم:** برش‌زنی روی `deque` آن را به لیست موقت با هزینه $O(n)$ تبدیل می‌کند؛ برای بافرهای بسیار بزرگ استفاده از `itertools.islice` کم‌مصرف‌تر است.

### مثال ۳: [`003_descriptors_for_validation.py`](examples/003_descriptors_for_validation.py)
- **هدف:** پیاده‌سازی توصیف‌گرهای قابل استفاده مجدد `NonEmptyString` و `ValidatedRange` روی `ServiceConfig`، بررسی دسترسی سطح کلاس و مسدود کردن ورودی‌های نامعتبر (از جمله رد کردن `bool` به عنوان زیرکلاس `int`)، و نمایش شیء فراخوانی‌پذیر دارای وضعیت `LinearScaler` با `__call__`.
- **پوشه کاری:** `093_Python/`
- **دستورات اجرا:**
  - ویندوز: `cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/003_descriptors_for_validation.py`
  - لینوکس/مک: `python3 011_Python_Data_Model_and_Dunder_Methods/examples/003_descriptors_for_validation.py`
- **ورودی:** ندارد.
- **خلاصه خروجی مورد انتظار:** ساخت `ServiceConfig('auth-api', 8443, 5.0)` با حذف فاصله‌های اضافی، رد کردن رشته خالی، پورت `70000` و `port=True`، و تبدیل `(0.0, 20.0, 100.0)` سلسیوس به `[32.0, 68.0, 212.0]` فارنهایت همراه با شمارش ۳ فراخوانی.
- **محدودیت‌های مهم:** `ServiceConfig` مقادیر پشتیبان توصیف‌گر را در `instance.__dict__` نگه می‌دارد؛ برای ترکیب با `__slots__` باید نام اسلات‌های خصوصی (`_name`، `_port` و...) نیز در `__slots__` تعریف شوند.

---

## ۶. اشتباهات رایج و دام‌ها

1. **پرتاب `TypeError` به‌جای برگرداندن `NotImplemented` در عملگرهای دوتایی:** مانع می‌شود پایتون متد معکوس عملوند مقابل (`__radd__`، `__rmul__`، `__eq__`) را امتحان کند و تعامل با زیرکلاس‌ها را می‌شکند.
2. **ذخیره داده نمونه‌ها روی `self` داخل یک Descriptor:** چون توصیف‌گر یک ویژگی کلاسی مشترک میان همه نمونه‌هاست، نوشتن `self.value = value` مقدار *همه* نمونه‌ها را بازنویسی می‌کند!
3. **قابل هش کردن یک شیء تغییرپذیر:** اگر هش یک آبجکت پس از درج در `set` یا `dict` تغییر کند، آن آبجکت دیگر هرگز پیدا نخواهد شد.
4. **فراموش کردن اینکه `bool` زیرکلاس `int` است:** عبارت `isinstance(True, int)` برابر `True` است! در اعتبارسنج‌های عددی همیشه `bool` را به‌صراحت رد کنید.
5. **فراموش کردن `if instance is None: return self` در `__get__`:** ابزارهای بازرسی مثل `help()` و `inspect` را هنگام دسترسی به ویژگی از روی کلاس دچار خطا می‌کند.

---

## ۷. تمرین‌های کوتاه

1. **شیء ارزشی `Vector2D`:** یک کلاس تغییرناپذیر `Vector2D(x, y)` بنویسید که `__repr__`، `__eq__`، `__hash__`، `__add__`، `__sub__`، ضرب اسکالر `__mul__`/`__rmul__`، `__abs__` (طول اقلیدسی) و `__bool__` (`False` فقط برای بردار صفر) را پشتیبانی کند.
2. **کانتینر صفحه‌بندی `PagedCollection`:** کانتینری بنویسید که یک لیست و اندازه صفحه (`page_size`) بگیرد، `len()` تعداد کل صفحات را برگرداند، `collection[page_idx]` برش آن صفحه را بدهد و روی صفحات قابل پیمایش باشد.
3. **توصیف‌گر بررسی نوع (`TypedField`):** توصیف‌گری به نام `TypedField(expected_type)` با `__set_name__` پیاده‌سازی کنید که نوع ورودی را در زمان اجرا بررسی کند (و هنگام `expected_type is int` مقدار `bool` را نپذیرد) و آن را روی چند فیلد کلاس `UserProfile` به کار ببرید.

</div>
