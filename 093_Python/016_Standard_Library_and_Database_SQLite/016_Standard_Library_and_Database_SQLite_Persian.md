<div dir="rtl">

# فصل ۰۱۶: ابزارهای ضروری کتابخانه استاندارد و پایگاه داده SQLite

**زبان:** فارسی | [English](./016_Standard_Library_and_Database_SQLite_English.md)  
**مسیر یابی:** [فهرست دوره](../README_Persian.md) | [← فصل قبلی: فصل ۰۱۵ — تست‌نویسی، لاگ‌گیری و اشکال‌زدایی](../015_Testing_Logging_and_Debugging/015_Testing_Logging_and_Debugging_Persian.md) | [فصل بعدی: فصل ۰۱۷ — ساختار درونی پایتون، حافظه و کارایی →](../017_Python_Internals_Memory_and_Performance/017_Python_Internals_Memory_and_Performance_Persian.md)

---

## ۱. فلسفه «باتری در داخل جعبه» (Batteries Included) در پایتون

یک مهندس ارشد پایتون می‌داند چه زمانی **نباید** وابستگی خارجی به پروژه اضافه کند. کتابخانه استاندارد پایتون بخش بزرگی از نیازهای روزمره بک‌اند و اتوماسیون را با ماژول‌های آزموده‌شده و سریع (پیاده‌سازی‌شده به زبان C) پوشش می‌دهد:

- **زمان و مناطق زمانی:** `datetime` و `zoneinfo` (مناطق زمانی IANA از پایتون ۳.۹ به بعد؛ در ویندوز در صورت نیاز همراه بسته `tzdata`).
- **امنیت و رمزنگاری:** `secrets` (تولید توکن امن CSPRNG)، `hashlib` (`sha256`، `scrypt`، `pbkdf2_hmac`) و `hmac` (مقایسه زمان-ثابت برای جلوگیری از حملات زمانی).
- **پایگاه داده رابطه‌ای:** `sqlite3` (پایگاه داده SQL توکار با تضمین ACID بدون نیاز به راه‌اندازی سرور).
- **ابزارهای خط فرمان (CLI):** `argparse` (زیردستورها، پرچم‌های تایپ‌شده و تولید خودکار `--help`).
- **سیستم و متن:** `pathlib`، `subprocess`، `shutil`، `tempfile`، `re`، `json`، `csv` و `urllib.request`.

---

## ۲. تاریخ و زمان آگاه از منطقه زمانی (`datetime`) و امنیت (`secrets`، `hashlib`، `hmac`)

### قانون طلایی `datetime`: همیشه در UTC آگاه ذخیره و محاسبه کنید

یک `datetime` **ساده (Naive)** مقدار `tzinfo is None` دارد و هنگام تغییر ساعت تابستانی (DST) و بین سرورهای مختلف دچار ابهام می‌شود. همیشه از زمان‌های **آگاه به منطقه زمانی UTC (Timezone-Aware)** استفاده کنید:

```python
from datetime import datetime, timedelta, timezone

now_utc = datetime.now(timezone.utc)  # Works on Python 3.10, 3.11, and 3.12+
expires_at = now_utc + timedelta(minutes=30)
```

> **هشدار منسوخ شدن:** `datetime.utcnow()` از پایتون ۳.۱۲ منسوخ شده است، زیرا یک شیء **Naive** تولید می‌کند که وانمود می‌کند UTC است! همیشه از `datetime.now(timezone.utc)` استفاده کنید. *(در پایتون ۳.۱۱+ میانبر `datetime.UTC` نیز موجود است، اما `timezone.utc` روی ۳.۱۰ به بالا کاملاً سازگار است.)*

### پارس ایمن رشته‌های ISO-8601 در پایتون ۳.۱۰ و ۳.۱۲

در پایتون ۳.۱۱ به بعد، `datetime.fromisoformat("2026-05-15T14:30:00Z")` پسوند `"Z"` را به‌صورت بومی می‌فهمد، اما در پایتون ۳.۱۰ خطای `ValueError` می‌دهد. تبدیل پسوند `"Z"` به `"+00:00"` سازگاری را روی هر دو نسخه تضمین می‌کند.

### تولید امن توکن و هش کردن گذرواژه

1. **هرگز از ماژول `random` برای توکن، کلید API یا لینک بازیابی رمز استفاده نکنید** — `random` قابل پیش‌بینی است. همیشه از **`secrets.token_urlsafe(32)`** یا **`secrets.token_hex(16)`** بهره ببرید.
2. **هرگز گذرواژه را با `hashlib.sha256()` ساده هش نکنید** — SHA-256 عمداً بسیار سریع است و در برابر حملات Brute-Force با GPU آسیب‌پذیر است. از یک تابع مشتق کلید حافظه‌بر مانند **`hashlib.scrypt`** (موجود در کتابخانه استاندارد) همراه با نمک تصادفی یکتا برای هر کاربر (`secrets.token_bytes(16)`) استفاده کنید.
3. **هرگز هش‌ها یا توکن‌های امنیتی را با `==` مقایسه نکنید** — عملگر `==` در اولین بایت متفاوت متوقف می‌شود و اطلاعات زمانی (Timing Attack) نشت می‌دهد. همیشه از **`hmac.compare_digest(a, b)`** استفاده کنید.

---

## ۳. پایگاه داده رابطه‌ای با `sqlite3`

پایتون به‌صورت توکار **SQLite** (پراستفاده‌ترین پایگاه داده رابطه‌ای ACID جهان) را همراه خود دارد. SQLite درون همان فرایند اجرا می‌شود، کل دیتابیس را در یک فایل قابل حمل (یا `:memory:` برای تست‌های سریع) نگهداری می‌کند و از تراکنش‌ها، محدودیت‌ها، ایندکس‌ها، CTE و توابع پنجره‌ای پشتیبانی می‌نماید.

### بهترین شیوه‌های ضروری

1. **همیشه از کوئری‌های پارامتریک (`?` یا `:name`) استفاده کنید:**
   ```python
   # SAFE: SQLite binds the string as data, never executable SQL
   row = conn.execute("SELECT * FROM accounts WHERE owner = ?", (user_input,)).fetchone()

   # DANGEROUS: NEVER build SQL with f-strings or + concatenation!
   # conn.execute(f"SELECT * FROM accounts WHERE owner = '{user_input}'")
   ```
2. **دسترسی نام‌دار به ستون‌ها (`sqlite3.Row`):** با تنظیم `conn.row_factory = sqlite3.Row` می‌توانید به‌جای اندیس شکننده `row[2]` بنویسید `row["balance_cents"]`.
3. **تراکنش‌های اتمی با `with conn:`:** خروج عادی از بلوک `with conn:` دستور `COMMIT` اجرا می‌کند و وقوع هر استثنا درون آن به‌صورت خودکار `ROLLBACK` می‌زند تا عملیات چندمرحله‌ای (مثل انتقال وجه) کاملاً اتمی بمانند. *(نکته مهم: بلوک `with conn:` اتصال را نمی‌بندد! همیشه در بلوک `finally` متد `conn.close()` را صدا بزنید.)*
4. **فعال‌سازی صریح کلید خارجی:** SQLite به‌صورت پیش‌فرض کلیدهای خارجی را برای سازگاری قدیمی خاموش نگه می‌دارد؛ در هر اتصال تازه `conn.execute("PRAGMA foreign_keys = ON;")` را اجرا کنید.
5. **فعال‌سازی حالت WAL برای دیتابیس‌های فایلی:** اجرای `PRAGMA journal_mode = WAL;` اجازه می‌دهد خوانندگان و نویسنده هم‌زمان بدون قفل شدن‌های مکرر کار کنند.

---

## ۴. ساخت ابزارهای CLI نگهداری‌پذیر با `argparse`

ماژول `argparse` امکان ساخت ابزارهای خط فرمان حرفه‌ای با زیردستورها (شبیه `git commit` یا `docker run`)، تبدیل خودکار نوع، اعتبارسنجی گزینه‌ها (`choices`) و تولید خودکار راهنمای `-h/--help` را می‌دهد.

### الگوی معماری برای CLI قابل تست

هرگز در اعماق منطق برنامه مستقیماً سراغ `sys.argv` نروید. به‌جای آن:
1. ساخت پارسر را در تابع خالص `build_parser() -> argparse.ArgumentParser` جدا کنید.
2. در `main(argv: Sequence[str] | None = None)` آرگومان‌ها را به‌صورت صریح بپذیرید و به `parser.parse_args(argv)` بدهید.
3. کد خروج صحیح (`0` برای موفقیت، غیرصفر برای خطا) برگردانید و در بخش `if __name__ == "__main__":` دستور `raise SystemExit(main())` را اجرا کنید.

این الگو تست‌نویسی هر زیردستور CLI را بدون نیاز به اجرای زیرفرایند فوق‌العاده ساده می‌کند.

---

## ۵. نگاهی سریع به سایر ماژول‌های ارزشمند کتابخانه استاندارد

- **`subprocess.run([...], check=True, capture_output=True, text=True)`:** همیشه آرگومان‌ها را به شکل `list[str]` بفرستید و از `shell=True` با ورودی غیرمطمئن برای جلوگیری از تزریق دستور پرهیز کنید.
- **`tempfile.TemporaryDirectory()`:** پوشه موقت می‌سازد و حتی در صورت رخداد خطا آن را به‌صورت خودکار پاک می‌کند.
- **`re.compile(...)`:** عبارات باقاعده پرکاربرد درون حلقه‌ها را از قبل کامپایل کنید و همیشه از رشته‌های خام `r"\d{4}-\d{2}-\d{2}"` بهره ببرید.
- **`decimal.Decimal`:** برای محاسبات مالی همیشه از `Decimal` یا سنت صحیح (`int`) استفاده کنید، نه `float` دودویی.

---

## ۶. مثال‌های قابل اجرا

تمامی مثال‌ها فقط از کتابخانه استاندارد استفاده می‌کنند و روی پایتون ۳.۱۰ و ۳.۱۲ اجرا می‌شوند.

### مثال ۰۰۱: [001_datetime_timezones_and_secrets.py](./examples/001_datetime_timezones_and_secrets.py)
- **هدف:** نمایش ساخت زمان آگاه به UTC، محاسبات `timedelta`، تبدیل به منطقه زمانی با آفست ثابت، پارس ایمن ISO-8601 در پایتون ۳.۱۰ و ۳.۱۲، تولید توکن با `secrets.token_urlsafe` و هش/بررسی گذرواژه با `hashlib.scrypt` و `hmac.compare_digest`.
- **اجرا در ویندوز:** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/001_datetime_timezones_and_secrets.py`
- **اجرا در لینوکس/مک:** `python3 016_Standard_Library_and_Database_SQLite/examples/001_datetime_timezones_and_secrets.py`
- **ورودی:** رشته ISO و گذرواژه نمونه درون اسکریپت.
- **خلاصه خروجی مورد انتظار:** چاپ زمان فعلی UTC، زمان انقضای ۳۰ دقیقه بعد، نمایش UTC+03:30، پارس رشته ISO، توکن‌های امن و نتیجه `True`/`False` در بررسی گذرواژه.
- **محدودیت‌ها:** از آفست ثابت (`timezone(timedelta(...))`) به‌جای `zoneinfo.ZoneInfo("Asia/Tehran")` استفاده شده تا روی سیستم‌های ویندوز بدون نصب بسته اختیاری `tzdata` بدون خطا اجرا شود.

### مثال ۰۰۲: [002_sqlite3_crud_and_transactions.py](./examples/002_sqlite3_crud_and_transactions.py)
- **هدف:** نمایش ساخت جدول در SQLite حافظه‌ای (`:memory:`)، عملیات CRUD پارامتریک، استفاده از `sqlite3.Row`، خنثی‌سازی حمله SQL Injection (`alice' OR '1'='1`)، انتقال وجه اتمی و بازگشت خودکار (Rollback) هنگام خطا.
- **اجرا در ویندوز:** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/002_sqlite3_crud_and_transactions.py`
- **اجرا در لینوکس/مک:** `python3 016_Standard_Library_and_Database_SQLite/examples/002_sqlite3_crud_and_transactions.py`
- **ورودی:** پایگاه داده موقت در حافظه (`:memory:`، بدون ایجاد هیچ فایل اضافه روی دیسک).
- **خلاصه خروجی مورد انتظار:** تأیید خروجی `None` برای ورودی تزریقی، انتقال موفق ۲٬۵۰۰ سنت (`alice=7500`، `bob=7500`)، حفظ موجودی ۷٬۵۰۰ برای آلیس پس از Rollback انتقال ناموفق و باقی ماندن ۱ ردیف پس از حذف.
- **محدودیت‌ها:** دیتابیس `:memory:` با بسته شدن اتصال پاک می‌شود؛ برای ذخیره دائمی یک مسیر فایل (`Path`) بدهید.

### مثال ۰۰۳: [003_argparse_cli_tool.py](./examples/003_argparse_cli_tool.py)
- **هدف:** پیاده‌سازی ابزار CLI چندزیردستوری قابل تست (`stats` و `filter`) با دریافت صریح `argv`؛ در صورت اجرا بدون آرگومان به‌صورت خودکار دموی داخلی را اجرا و تأیید می‌کند.
- **اجرای دموی خودکار در ویندوز:** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py`
- **اجرا با دستور دلخواه در ویندوز:** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py stats --numbers 10 20 30 --metric mean`
- **اجرا در لینوکس/مک:** `python3 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py`
- **ورودی:** بدون آرگومان (اجرای ۳ دستور نمونه) یا پرچم‌های استاندارد خط فرمان.
- **خلاصه خروجی مورد انتظار:** نمایش آمار (`count=4 | sum=84.00 | mean=21.00 | median=21.00`)، میانه (`median=15.00`)، اعداد فیلترشده (`matched=[10.0, 17.0, 25.0]`) و تأیید تمامی `assert`ها.
- **محدودیت‌ها:** ارسال آرگومان نامعتبر طبق رفتار استاندارد `argparse` پیام راهنما روی `stderr` چاپ کرده و با کد ۲ خارج می‌شود.

---

## ۷. اشتباهات رایج و تله‌ها

1. **استفاده از `datetime.utcnow()` یا ترکیب تاریخ‌های Naive و Aware:** باعث خطای `TypeError: can't subtract offset-naive and offset-aware datetimes` می‌شود. همیشه از `datetime.now(timezone.utc)` استفاده کنید.
2. **الحاق رشته‌ای ورودی کاربر درون SQL:** حتی نوشتن `LIKE f"%{query}%"` راه SQL Injection را باز می‌کند! پارامتر `("%" + query + "%",)` را امن پاس بدهید.
3. **فراموش کردن ویرگول در تاپل تک‌عضوی SQLite:** نوشتن `(user_id)` به‌جای `(user_id,)` تاپل نیست و خطا می‌دهد!
4. **تصور بسته شدن اتصال در `with sqlite3.connect(...) as conn:`:** این بلوک فقط تراکنش را Commit/Rollback می‌کند؛ همچنان باید `conn.close()` را صدا بزنید.
5. **استفاده از `random` به‌جای `secrets` برای توکن‌های امنیتی:** خروجی‌های `random` با مشاهده چند نمونه قبلی قابل پیش‌بینی هستند.
6. **استفاده از `shell=True` در `subprocess.run()` با ورودی‌های کاربر:** آسیب‌پذیری اجرای دستور دلخواه ایجاد می‌کند.

---

## ۸. تمرین‌های کوتاه

1. **کلیدهای خارجی و Join در SQLite:** دو جدول `users` و `tasks` (با `FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE`) در حافظه بسازید. `PRAGMA foreign_keys = ON;` را فعال کنید، مطمئن شوید درج تسک برای کاربر ناموجود `sqlite3.IntegrityError` می‌دهد و حذف کاربر باعث حذف خودکار تسک‌هایش می‌شود.
2. **تأیید امضای Webhook با HMAC:** با `hmac.new(secret_bytes, payload_bytes, hashlib.sha256).hexdigest()` و `hmac.compare_digest` دو تابع `sign_payload` و `verify_signature` بنویسید و پیام معتبر، دست‌کاری‌شده و کلید اشتباه را تست کنید.
3. **افزودن زیردستور `top` به `argparse`:** مثال ۰۰۳ را با زیردستور `top --numbers ... --k 2` (با کمک `heapq.nlargest`) گسترش دهید و بررسی کنید `k >= 1` باشد.

</div>
