<div dir="rtl">

# فصل ۰۰۳: اعتبارسنجی بدنه درخواست و Pydantic v2

[English](./003_Request_Body_and_Pydantic_v2_English.md) | [فهرست دوره](../README_Persian.md) | [→ قبلی: فصل ۰۰۲](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_Persian.md) | [بعدی: فصل ۰۰۴ — پاسخ‌ها، کدهای وضعیت و هدرها ←](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_Persian.md)

---

## ۱. چرا Pydantic v2 موتور داده FastAPI است؟

تمامی بدنه‌های JSON ورودی در FastAPI توسط **Pydantic v2** (با هسته `pydantic-core` نوشته‌شده به زبان Rust) تجزیه و اعتبارسنجی می‌شوند. نسخه ۲ نسبت به نسخه ۱ بین ۵ تا ۵۰ برابر سریع‌تر است، متدهای یکپارچه‌تری (`model_dump()`، `model_validate()`، `model_dump_json()`) دارد و مستقیماً JSON Schema 2020-12 / OpenAPI 3.1 تولید می‌کند.

### تنظیمات کلیدی `ConfigDict` در APIهای محیط تولید

| تنظیم | کاربرد | زمان استفاده توصیه‌شده |
| :--- | :--- | :--- |
| `extra="forbid"` | رد فیلدهای اضافی و اعلام‌نشده JSON با خطای `422` | اندپوینت‌های نوشتنی (`POST`/`PATCH`) برای جلوگیری از Mass Assignment و اشتباهات تایپی |
| `str_strip_whitespace=True` | حذف فاصله‌های ابتدا و انتهای رشته‌ها پیش از بررسی طول و Regex | نام کاربر، ایمیل، آدرس و عبارات جست‌وجو |
| `populate_by_name=True` | امکان ساخت مدل هم با نام پایتونی فیلد و هم با `alias` | تست‌های واحد داخلی در کنار APIهای camelCase |
| `from_attributes=True` | اعتبارسنجی مستقیم از اشیای ORM (مثل مدل‌های SQLAlchemy) | مدل‌های پاسخ (Response Models) |
| `frozen=True` | تغییرناپذیر و قابل هش کردن نمونه‌های مدل | Value Objectها و تنظیمات سیستم |

---

## ۲. مدل‌های تو در تو، داده‌های مالی و بسته‌های اختیاری

Pydantic v2 ساختارهای تو در تو (`BaseModel` داخل `BaseModel` و لیست `list[OrderLineItem]`) را به‌صورت بازگشتی اعتبارسنجی کرده و مسیر دقیق خطا مانند `["body", "items", 1, "unit_price"]` را برمی‌گرداند.

- **مقادیر پولی و مالی**: همیشه از `Decimal` (با قیدهای `gt=Decimal("0")`، `max_digits`، `decimal_places`) یا واحد صحیح کوچک‌تر (`amount_cents: int`) به‌جای `float` استفاده کنید تا خطای گرد کردن IEEE-754 رخ ندهد.
- **نکته درباره اعتبارسنجی ایمیل**: تایپ آماده `EmailStr` در Pydantic نیازمند نصب بسته اختیاری `email-validator` است (`pip install email-validator` یا `pip install "fastapi[standard]"`). در محیط‌های مینیمال بدون `email-validator` می‌توانید از `Field(pattern=...)` یا یک `@field_validator` سفارشی استفاده کنید.
- **نکته درباره فرم و آپلود فایل**: بدنه JSON بدون هیچ وابستگی اضافی کار می‌کند، اما برای دریافت فرم HTML (`Form(...)`) یا آپلود فایل (`UploadFile`) باید بسته `python-multipart` نصب شود (`pip install python-multipart`).

---

## ۳. اعتبارسنج‌های سفارشی، نام‌های مستعار (Aliases) و فیلدهای محاسباتی

### `@field_validator` (منطق تک‌فیلدی)

برای نرمال‌سازی یا اعتبارسنجی یک فیلد خاص از `@field_validator("field_name")` استفاده کنید. در Pydantic v2 اعتبارسنج‌ها `@classmethod` هستند؛ حالت پیش‌فرض (`mode="after"`) پس از تبدیل نوع استاندارد Pydantic اجرا می‌شود، در حالی که `mode="before"` مقدار خام ورودی را دریافت می‌کند.

### `@model_validator(mode="after")` (قوانین بین چند فیلد)

هر زمان اعتبار داده به رابطه بین دو یا چند فیلد وابسته باشد (مانند `check_out > check_in` یا تطابق رمز عبور)، آن را در `@model_validator(mode="after")` پیاده‌سازی کنید:

```python
@model_validator(mode="after")
def validate_stay_window(self) -> "BookingRequest":
    if self.check_out <= self.check_in:
        raise ValueError("checkOut must be strictly after checkIn")
    return self
```

### `@computed_field` (فیلدهای محاسباتی در خروجی)

دکوراتور `@computed_field` روی یک `@property` قرار می‌گیرد تا مقدار محاسبه‌شده به‌طور خودکار در `model_dump()`، پاسخ JSON فست‌ای‌پی‌آی و اسکیمای OpenAPI (با ویژگی `readOnly: true`) گنجانده شود.

### نام مستعار برای APIهای camelCase

کلاینت‌های JavaScript/TypeScript معمولاً کلیدهای `camelCase` (`guestName`، `checkIn`) را ترجیح می‌دهند، در حالی که کد پایتون `snake_case` (`guest_name`، `check_in`) است. ترکیب `Field(alias="guestName")` و `ConfigDict(populate_by_name=True)` هر دو استاندارد را هم‌زمان پوشش می‌دهد.

---

## ۴. به‌روزرسانی جزئی (`PATCH`) با `exclude_unset=True`

یک باگ کلاسیک در پیاده‌سازی `PATCH` این است که چگونه تفاوت دو حالت زیر را تشخیص دهیم:
1. کلاینت کلید `"website"` را **ارسال نکرده است** (یعنی: *تغییرش نده*)، در برابر
2. کلاینت صریحاً `"website": null` **ارسال کرده است** (یعنی: *مقدار قبلی را پاک کن*).

Pydantic v2 نام تمام فیلدهایی که واقعاً در ورودی بوده‌اند را در `model.model_fields_set` ذخیره می‌کند. فراخوانی:

```python
updates = patch.model_dump(exclude_unset=True)
```

دقیقاً فقط کلیدهایی را برمی‌گرداند که کلاینت فرستاده است — یعنی مقدار صریح `None` حفظ می‌شود، اما فیلدهای پیش‌فرض ارسال‌نشده کنار گذاشته می‌شوند!

---

## ۵. اتحادهای متمایزشده (Discriminated Unions)

وقتی یک اندپوینت چند ساختار بدنه متفاوت می‌پذیرد (مثلاً پرداخت کارتی `CardPayment` در برابر انتقال بانکی `BankPayment` یا رویدادهای Webhook)، از Union ساده (`CardPayment | BankPayment`) پرهیز کنید؛ چون Pydantic ناچار است همه شاخه‌ها را یکی‌یکی امتحان کند و پیام خطای شلوغی می‌دهد.

به‌جای آن از یک فیلد تگ `Literal` و `Field(discriminator="method")` استفاده کنید:

```python
PaymentPayload = Annotated[CardPayment | BankPayment, Field(discriminator="method")]
```

مزایا:
- **توزیع با پیچیدگی `O(1)`**: Pydantic مقدار `"method"` را یک بار می‌خواند و فقط مدل متناظر را اعتبارسنجی می‌کند.
- **خطاهای شفاف**: تگ نامعتبر خطای `union_tag_invalid` می‌دهد و کمبود فیلد فقط برای شاخه انتخاب‌شده گزارش می‌شود.
- **اسکیمای تمیز OpenAPI 3.1**: ساختار `oneOf` همراه با شیء `discriminator.mapping` تولید می‌شود.

---

## ۶. مثال‌های قابل اجرا

### مثال ۰۰۱: مدل‌های تو در تو و `ConfigDict` سخت‌گیرانه
- **فایل**: [examples/001_pydantic_models_and_nested_bodies.py](./examples/001_pydantic_models_and_nested_bodies.py)
- **هدف**: اعتبارسنجی مدل ترکیبی `CreateOrderRequest` شامل `ShippingAddress` تو در تو، لیست `OrderLineItem` با `Decimal`، حذف خودکار فاصله‌ها و رد فیلدهای اضافی (`extra="forbid"`).
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples\001_pydantic_models_and_nested_bodies.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/003_Request_Body_and_Pydantic_v2/examples/001_pydantic_models_and_nested_bodies.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_pydantic_models_and_nested_bodies:app --app-dir 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  POST /orders (valid) -> 201 {'customer_email': 'ada@example.com', 'ship_to_city': 'Berlin', 'item_count': 2, 'subtotal': '2550.00'}
  POST /orders (extra field) -> 422 extra_forbidden
  POST /orders (empty items) -> 422 too_short
  All Chapter 003 Example 001 checks passed.
  ```
- **محدودیت‌ها**: برای `customer_email` از الگوی Regex استفاده شده است تا بدون نصب بسته `email-validator` اجرا شود.

### مثال ۰۰۲: اعتبارسنج‌های سفارشی، نام مستعار و `@computed_field`
- **فایل**: [examples/002_custom_validators_and_computed_fields.py](./examples/002_custom_validators_and_computed_fields.py)
- **هدف**: نمایش نرمال‌سازی کد تخفیف با `@field_validator`، بررسی بازه تاریخ با `@model_validator(mode="after")`، نام‌های مستعار camelCase و محاسبه مبلغ کل با `@computed_field`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples\002_custom_validators_and_computed_fields.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/003_Request_Body_and_Pydantic_v2/examples/002_custom_validators_and_computed_fields.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_custom_validators_and_computed_fields:app --app-dir 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  POST /bookings (valid + promo) -> 200 {'guest_name': 'Grace Hopper', 'nights': 4, 'nightly_rate': 200.0, 'discount_percent': 15.0, 'total_price': 680.0}
  POST /bookings (invalid dates) -> 422 date invariant caught
  POST /bookings (invalid promo) -> 422 promo validator caught
  All Chapter 003 Example 002 checks passed.
  ```
- **محدودیت‌ها**: برای سادگی در خلاصه رزرو از `float` استفاده شده؛ در سیستم‌های مالی واقعی از `Decimal` یا واحد صحیح (سنت/ریال) استفاده کنید.

### مثال ۰۰۳: به‌روزرسانی `PATCH` و اتحادهای متمایزشده (Discriminated Unions)
- **فایل**: [examples/003_partial_updates_and_discriminated_unions.py](./examples/003_partial_updates_and_discriminated_unions.py)
- **هدف**: نمایش `PATCH` با `model_dump(exclude_unset=True)` و اتحاد متمایزشده (`CardPayment | BankPayment`) بر پایه فیلد `method`.
- **دستور اجرا (ویندوز)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples\003_partial_updates_and_discriminated_unions.py
  ```
- **دستور اجرا (لینوکس/مک‌اواس)**:
  ```bash
  python3.12 094_FastAPI/003_Request_Body_and_Pydantic_v2/examples/003_partial_updates_and_discriminated_unions.py
  ```
- **اجرای اختیاری با سرور زنده**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_partial_updates_and_discriminated_unions:app --app-dir 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples --reload
  ```
- **خروجی مورد انتظار**:
  ```text
  PATCH /profiles/u-1 -> 200 {'updated_fields': ['bio', 'website'], 'profile': {'display_name': 'Sara', 'bio': 'Staff Systems Architect', 'website': None}}
  POST /payments (card) -> 202 {'status': 'queued', 'channel': 'card_gateway', 'reference': 'card-****4242', 'amount_cents': 2500}
  POST /payments (bank) -> 202 {'status': 'queued', 'channel': 'sepa_gateway', 'reference': 'iban-DE8937***', 'amount_cents': 9900}
  POST /payments (invalid tag) -> 422 union_tag_invalid
  All Chapter 003 Example 003 checks passed.
  ```
- **محدودیت‌ها**: تغییرات روی یک دیکشنری درون‌حافظه‌ای اعمال می‌شود؛ در سیستم واقعی از تراکنش دیتابیس استفاده می‌شود.

---

## ۷. اشتباهات رایج و تله‌ها

1. **استفاده از `exclude_none=True` به‌جای `exclude_unset=True` در `PATCH`**: با `exclude_none=True` کلاینت هرگز نمی‌تواند یک فیلد اختیاری را با ارسال `null` پاک کند. همیشه از `exclude_unset=True` استفاده کنید.
2. **ترکیب APIهای قدیمی Pydantic v1 با v2**: متدهای `.dict()`، `.json()`، کلاس داخلی `class Config:` و `@validator` منسوخ شده‌اند. همیشه از `.model_dump()`، `.model_dump_json()`، `ConfigDict` و `@field_validator` استفاده کنید.
3. **مقدار پیش‌فرض تغییرپذیر (Mutable Default)**: همیشه `tags: list[str] = Field(default_factory=list)` بنویسید تا لیست‌ها بین نمونه‌ها به اشتراک گذاشته نشوند.
4. **اجرای کوئری دیتابیس داخل Validatorهای Pydantic**: اعتبارسنج‌ها همگام هستند و در لایه تجزیه ورودی اجرا می‌شوند. اعتبارسنج‌ها را خالص (فرمت، بازه و قوانین بین‌فیلدی) نگه دارید و بررسی یکتایی در دیتابیس را در لایه سرویس یا وابستگی انجام دهید.

---

## ۸. تمرین‌های عملی

1. **اعتبارسنجی تاریخ شروع رزرو**: مدل `BookingRequest` در مثال ۰۰۲ را طوری گسترش دهید که تاریخ `check_in` نتواند قدیمی‌تر از تاریخ امروز (یا یک تاریخ مرجع ثابت برای تست قطعی) باشد.
2. **افزودن روش پرداخت سوم**: مدل `WalletPayment` با `method: Literal["wallet"]`، `wallet_id: str` و `amount_cents: int` را به `PaymentPayload` در مثال ۰۰۳ اضافه کنید و یک تست `TestClient` برای آن بنویسید.
3. **جلوگیری از `null` شدن فیلدهای غیرقابل پاک شدن در `PATCH`**: اندپوینت `patch_profile` در مثال ۰۰۳ را طوری اصلاح کنید که ارسال `{"display_name": null}` با `422` رد شود (راهنما: در `@model_validator` بررسی کنید اگر `"display_name"` در `self.model_fields_set` است، مقدارش `None` نباشد).

---

[→ قبلی: فصل ۰۰۲](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_Persian.md) | [بعدی: فصل ۰۰۴ — پاسخ‌ها، کدهای وضعیت و هدرها ←](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_Persian.md)

</div>
