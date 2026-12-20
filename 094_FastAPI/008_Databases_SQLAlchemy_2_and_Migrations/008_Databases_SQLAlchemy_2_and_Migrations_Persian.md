<div dir="rtl">

[English](./008_Databases_SQLAlchemy_2_and_Migrations_English.md) | [فهرست سرفصل‌ها](../README_Persian.md) | [فصل قبلی: فصل ۰۰۷ - هم‌زمانی ناهمگام، وظایف پس‌زمینه و چرخه حیات](../007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_Persian.md) | [فصل بعدی: فصل ۰۰۹ - احراز هویت، مجوزدهی و امنیت](../009_Authentication_Authorization_and_Security/009_Authentication_Authorization_and_Security_Persian.md)

# فصل ۰۰۸: پایگاه‌داده، SQLAlchemy 2.0 و مهاجرت‌ها با Alembic

بیشتر سرویس‌های واقعی FastAPI وضعیت خود را در یک پایگاه‌داده رابطه‌ای مانند PostgreSQL، MySQL یا SQLite ذخیره می‌کنند. **SQLAlchemy 2.0** یک رابط مدرن و کاملاً تایپ‌شده (`DeclarativeBase`، `Mapped[T]`، `mapped_column` و کوئری‌های یکپارچه `select()`) معرفی کرده است که به‌صورت طبیعی با Pydantic v2 و ابزارهای بررسی نوع (`mypy` / `pyright`) هماهنگ می‌شود. ترکیب آن با **Alembic** برای مهاجرت‌های نسخه‌بندی‌شده طرحواره (Schema Migrations)، تکامل قابل پیش‌بینی پایگاه‌داده، یکپارچگی تراکنشی قوی و کارایی پایدار کوئری‌ها را به ارمغان می‌آورد.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. مدل‌های ORM تایپ‌شده SQLAlchemy 2.0 را با `DeclarativeBase`، `Mapped` و `mapped_column` تعریف کنید و آن‌ها را با `ConfigDict(from_attributes=True)` در Pydantic v2 سریال‌سازی نمایید.
2. نشست‌های پایگاه‌داده را به‌ازای هر درخواست با وابستگی‌های `yield` در FastAPI به‌طور ایمن مدیریت کنید و تفاوت معماری **همگام** (`Session` + مسیرهای `def`) و **ناهمگام** (`AsyncSession` + `asyncpg`/`aiosqlite` + مسیرهای `async def`) را بشناسید.
3. کوئری‌های دسترسی به داده را از منطق کسب‌وکار با الگوهای **Repository** و **Service** جدا کنید و اتمی‌بودن تراکنش‌ها و Rollback ایمن را تضمین نمایید.
4. مشکل **کوئری N+1** را با شنودگر رویدادهای موتور SQLAlchemy شناسایی و با `selectinload` / `joinedload` برطرف کنید.
5. مهاجرت‌های طرحواره با **Alembic** (`init`، `revision --autogenerate`، `upgrade head`، `downgrade`) را برای محیط تولید پیکربندی و اجرا کنید.

---

## ۱. مدل‌های مدرن SQLAlchemy 2.0 و وابستگی Session

### مدل‌های ORM تایپ‌شده (`DeclarativeBase` + `Mapped`)

در SQLAlchemy 2.0، استفاده قدیمی از `Column(...)` جای خود را به `Mapped[...]` و `mapped_column(...)` داده است تا IDE و تایپ‌چکر دقیقاً بدانند هر فیلد `int`، `str` یا `str | None` است:

```python
from sqlalchemy import Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProductModel(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
```

### مقایسه SQLAlchemy همگام و ناهمگام در FastAPI

هر دو معماری در محیط تولید معتبرند؛ قانون طلایی این است که **هرگز آن‌ها را به‌اشتباه با هم ترکیب نکنید**:

| حالت | نمونه درایورها | نوع مسیر FastAPI | زمان مناسب استفاده |
| :--- | :--- | :--- | :--- |
| **SQLAlchemy 2.0 همگام** | `sqlite3`، `psycopg` (sync)، `psycopg2`، `pymysql` | مسیرهای معمولی `def` (اجرا در استخر ترد AnyIO) | دیباگ ساده‌تر، کد تراکنشی سرراست، اغلب سرویس‌های CRUD با هم‌زمانی متوسط. |
| **SQLAlchemy 2.0 ناهمگام** | `asyncpg` (PostgreSQL)، `aiosqlite` (SQLite)، `aiomysql` | مسیرهای `async def` (اجرا روی Event Loop) | میکروسرویس‌های I/O-bound با هم‌زمانی بالا، WebSocket/SSE متصل به پایگاه‌داده، پشته یکپارچه async. |

#### وابستگی Session همگام (استفاده‌شده در مثال‌های قابل اجرا)

```python
from collections.abc import Iterator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

engine = create_engine("sqlite:///./app.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

#### راه‌اندازی Session ناهمگام (`asyncpg` / `aiosqlite`)

> **نکته محیطی:** در این محیط آفلاین، درایورهای اختیاری `aiosqlite` و `asyncpg` به‌صورت پیش‌فرض نصب نیستند (`pip install sqlalchemy[asyncio] aiosqlite asyncpg`). الگوی زیر دقیقاً نحوه راه‌اندازی استاندارد Async در محیط تولید را نشان می‌دهد:

```python
from collections.abc import AsyncIterator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# PostgreSQL production URL: "postgresql+asyncpg://user:pass@localhost:5432/mydb"
# Local SQLite async URL:    "sqlite+aiosqlite:///./app.db"
async_engine = create_async_engine(
    "postgresql+asyncpg://user:pass@localhost:5432/mydb",
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_async_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session
```

> **چرا `expire_on_commit=False` حیاتی است؟** به‌صورت پیش‌فرض، SQLAlchemy پس از `commit()` تمام فیلدهای شیء ORM را منقضی (Expire) می‌کند. در حالت Async، خواندن فیلد منقضی‌شده باعث تلاش برای بارگذاری تنبل (Lazy Load) ضمنی می‌شود که فوراً خطای `MissingGreenlet` پرتاب می‌کند! تنظیم `expire_on_commit=False` این دسته از باگ‌ها را کاملاً از بین می‌برد.

---

## ۲. الگوی Repository، لایه Service و تراکنش‌های اتمی

نوشتن مستقیم کوئری‌های SQLAlchemy و فراخوانی `db.commit()` داخل مسیرهای FastAPI، لایه HTTP را به جزئیات ذخیره‌سازی گره می‌زند و عملیات چندمرحله‌ای را شکننده می‌کند.

معماری تمیز شامل سه لایه همکار است:

```text
FastAPI Endpoint (HTTP layer: validation, status codes, error translation)
       │
       ▼
Service Layer (Business rules + Transaction boundary: commit / rollback)
       │
       ▼
Repository Layer (Encapsulated SQLAlchemy queries: add / flush / select)
```

### قانون طلایی مرز تراکنش‌ها (Transaction Boundaries)

- **کلاس‌های Repository فقط `session.flush()` صدا می‌زنند، نه `session.commit()`.** فراخوانی `flush()` دستورات SQL را درون تراکنش باز ارسال می‌کند تا کلیدهای اصلی تولیدی (`id`) و خطاهای قید (Constraint) بلافاصله مشخص شوند بدون آنکه تراکنش پیش از موعد نهایی شود.
- **لایه Service (یا Unit of Work) مالک `session.commit()` و `session.rollback()` است.** اگر گام اول (برداشت از حساب A) موفق شود اما گام دوم (واریز به حساب B) خطا دهد، اجرای Rollback تضمین می‌کند **هیچ‌یک** از تغییرات در پایگاه‌داده ثبت نگردد.

---

## ۳. روابط (Relationships) و رفع مشکل کوئری N+1

فرض کنید ۵ نویسنده (Author) را می‌خوانید و لیست کتاب‌های (`books`) هر نویسنده را به JSON تبدیل می‌کنید. با راهبرد پیش‌فرض `lazy="select"` در SQLAlchemy:

1. کوئری ۱: `SELECT * FROM authors` (۵ ردیف برمی‌گرداند)
2. کوئری ۲: `SELECT * FROM books WHERE author_id = 1`
3. کوئری ۳: `SELECT * FROM books WHERE author_id = 2`
4. ...
5. کوئری ۶: `SELECT * FROM books WHERE author_id = 5`

برای ۵۰۰ نویسنده، یک درخواست ساده HTTP باعث **۵۰۱ رفت‌وبرگشت پایگاه‌داده** می‌شود! بدتر آنکه در `AsyncSession`، بارگذاری تنبل ضمنی به‌کلی با خطای `MissingGreenlet` شکست می‌خورد.

### راهبردهای بارگذاری مشتاقانه (Eager Loading) در SQLAlchemy 2.0

| گزینه | SQL تولیدشده | بهترین کاربرد |
| :--- | :--- | :--- |
| `selectinload(Author.books)` | ۲ کوئری: `SELECT authors ...` و سپس `SELECT books WHERE author_id IN (...)` | **مجموعه‌های یک‌به‌چند (One-to-Many) و چندبه‌چند (Many-to-Many)** (از تکثیر کارتزین ردیف‌ها جلوگیری می‌کند). |
| `joinedload(Book.author)` | ۱ کوئری با `LEFT OUTER JOIN` | **روابط چندبه‌یک (Many-to-One) و یک‌به‌یک (One-to-One)** (در صورت استفاده با مجموعه باید `.unique()` صدا زده شود). |
| `raiseload("*")` | در صورت دسترسی تصادفی به رابطه بارگذاری‌نشده، `InvalidRequestError` پرتاب می‌کند | کشف سریع باگ‌های N+1 در طول توسعه و تست‌های خودکار! |

```python
from sqlalchemy import select
from sqlalchemy.orm import selectinload

stmt = (
    select(AuthorModel)
    .options(selectinload(AuthorModel.books))
    .order_by(AuthorModel.id)
)
authors = list(db.scalars(stmt).all())
```

---

## ۴. مهاجرت طرحواره پایگاه‌داده با Alembic

هرگز در محیط تولید به `Base.metadata.create_all(bind=engine)` تکیه نکنید: متد `create_all()` **توانایی** تغییر جداول موجود، افزودن ستون، ساخت ایندکس روی جداول قدیمی یا بازگردانی ایمن تغییرات طرحواره را ندارد.

**Alembic** (که در این محیط با نسخه `1.15.2` نصب است) ابزار رسمی مهاجرت تیم SQLAlchemy است.

### گردش‌کار استاندارد Alembic

1. **مقداردهی اولیه یک‌باره در ریشه پروژه:**
   ```powershell
   cmd /c py -3.12 -m alembic init migrations
   ```
   *(برای موتورهای ناهمگام از `alembic init -t async migrations` استفاده کنید.)*

2. **اتصال `migrations/env.py` به `Base.metadata` و آدرس پایگاه‌داده:**
   ```python
   # Inside migrations/env.py
   from app.db.base import Base
   from app.models import product, account  # Ensure all models are imported!

   target_metadata = Base.metadata
   ```

3. **تولید خودکار فایل مهاجرت پس از هر تغییر در مدل‌های ORM:**
   ```powershell
   cmd /c py -3.12 -m alembic revision --autogenerate -m "add_products_table"
   ```
   همیشه **فایل پایتون تولیدشده** در `migrations/versions/` را بازبینی کنید—تولید خودکار جداول و ستون‌های جدید/حذف‌شده را به‌خوبی تشخیص می‌دهد، اما تغییر نام ستون‌ها، پر کردن داده‌های قبلی (Backfill) و قیدهای پیچیده نیازمند بررسی دستی هستند.

4. **اعمال مهاجرت‌ها به جلو یا بازگردانی به عقب:**
   ```powershell
   cmd /c py -3.12 -m alembic upgrade head
   cmd /c py -3.12 -m alembic downgrade -1
   cmd /c py -3.12 -m alembic current
   cmd /c py -3.12 -m alembic history --verbose
   ```

> **نکته تولیدی:** دستور `alembic upgrade head` را به‌عنوان یک مرحله مستقل استقرار (مانند Init Container در Kubernetes یا گام Release در CI/CD) اجرا کنید و **هرگز** آن را داخل `lifespan` چندین کارگر هم‌زمان Uvicorn قرار ندهید، زیرا باعث رقابت قفل (Lock Race) بین کارگرها می‌شود.

---

## ۵. مثال‌های قابل اجرا

تمامی مثال‌های زیر از SQLAlchemy 2.0 همگام روی SQLite درون‌حافظه‌ای (`sqlite:///:memory:` با `StaticPool`) استفاده می‌کنند تا بدون نیاز به راه‌اندازی سرور پایگاه‌داده خارجی به‌صورت آفلاین اجرا شوند.

| شماره | فایل | موضوع و هدف مثال | دستور اجرا (ویندوز) |
| :--- | :--- | :--- | :--- |
| ۰۰۱ | [`001_sqlalchemy2_models_and_crud_api.py`](./examples/001_sqlalchemy2_models_and_crud_api.py) | مدل تایپ‌شده `DeclarativeBase` / `Mapped` در SQLAlchemy 2.0، وابستگی `yield` به نام `get_db()`، مسیرهای کامل CRUD (`POST`، `GET`، `PATCH`، `DELETE`) و مدیریت تکراری‌بودن SKU. | `cmd /c py -3.12 094_FastAPI/008_Databases_SQLAlchemy_2_and_Migrations/examples/001_sqlalchemy2_models_and_crud_api.py` |
| ۰۰۲ | [`002_repository_pattern_and_transactions.py`](./examples/002_repository_pattern_and_transactions.py) | ترکیب `AccountRepository` و `TransferService` با Commit/Rollback اتمی صریح؛ شبیه‌سازی کرش میانه تراکنش و اثبات حفظ کامل موجودی حساب‌ها. | `cmd /c py -3.12 094_FastAPI/008_Databases_SQLAlchemy_2_and_Migrations/examples/002_repository_pattern_and_transactions.py` |
| ۰۰۳ | [`003_relationships_and_n_plus_1_prevention.py`](./examples/003_relationships_and_n_plus_1_prevention.py) | رابطه یک‌به‌چند `Author -> Book` همراه با شمارنده SQL روی رویداد `before_cursor_execute` برای اثبات اجرای `6` کوئری در حالت Lazy (N+1) در برابر `2` کوئری با `selectinload`. | `cmd /c py -3.12 094_FastAPI/008_Databases_SQLAlchemy_2_and_Migrations/examples/003_relationships_and_n_plus_1_prevention.py` |

### خروجی مورد انتظار و محدودیت‌ها

- **خروجی مورد انتظار:** هر اسکریپت تست‌های کامل HTTP را با `TestClient` اجرا می‌کند، موجودیت‌های ساخته‌شده / موجودی‌های پس از Rollback / تعداد کوئری‌های SQL (`lazy=6` در برابر `eager=2`) را چاپ کرده و با کد خروج `0` پایان می‌یابد.
- **محدودیت‌ها:** SQLite از قفل بدبینانه سطح ردیف (`SELECT ... FOR UPDATE`) مانند PostgreSQL پشتیبانی نمی‌کند. در سیستم‌های مالی پرترافیک روی PostgreSQL (مثال ۰۰۲)، باید از `.with_for_update()` با ترتیب ثابت بر اساس `AccountModel.id` برای جلوگیری از Lost Update و Deadlock استفاده کنید.

---

## ۶. اشتباهات رایج و تله‌ها

1. **استفاده از مسیرهای `async def` همراه با `Session` همگام SQLAlchemy:** در هر کوئری کل حلقه رویداد را مسدود می‌کند! SQLAlchemy همگام را با مسیرهای `def` جفت کنید یا برای مسیرهای `async def` به `AsyncSession` و `asyncpg`/`aiosqlite` مهاجرت نمایید.
2. **فراخوانی `commit()` داخل متدهای Repository:** وقتی یک سرویس در یک عملیات کسب‌وکار دو Repository را صدا می‌زند، اتمی‌بودن را می‌شکند. داخل Repository از `flush()` و در مرز Service از `commit()`/`rollback()` استفاده کنید.
3. **فراموش کردن `StaticPool` همراه با `sqlite:///:memory:`:** بدون `StaticPool` هر اتصال جدید یک پایگاه‌داده درون‌حافظه‌ای خالی و مجزا می‌سازد و خطای گیج‌کننده `no such table` بین تردها رخ می‌دهد.
4. **نادیده گرفتن کوئری‌های N+1 در محیط توسعه:** داده‌های تست کوچک تأخیر N+1 را پنهان می‌کنند تا زمانی که محیط تولید به هزاران ردیف برسد. تعداد کوئری‌ها را در تست‌ها اندازه‌گیری کنید یا روی روابط `lazy="raise"` بگذارید.
5. **فراموش کردن ایمپورت مدل‌ها در `alembic/env.py`:** باعث می‌شود دستور `alembic revision --autogenerate` فایل مهاجرت خالی بسازد، چون جداول در `Base.metadata` ثبت نشده‌اند.
6. **ذخیره مبالغ مالی با نوع `float`:** خطای گرد کردن ممیز شناور دودویی جمع‌های مالی را خراب می‌کند (`0.1 + 0.2 != 0.3`). مبالغ پولی را همیشه به‌صورت عدد صحیح در کوچک‌ترین واحد (`price_cents: int`) یا `NUMERIC` / `Decimal` ذخیره کنید.

---

## ۷. تمرین‌های عملی

1. **کنترل هم‌زمانی خوش‌بینانه (Optimistic Locking):** ستون `version: Mapped[int]` را به `ProductModel` در فایل `001_sqlalchemy2_models_and_crud_api.py` اضافه کنید و اگر کلاینت در درخواست `PATCH` شماره نسخه قدیمی فرستاد، پاسخ `409 Conflict` برگردانید.
2. **ترتیب ایمن در برابر Deadlock در انتقال وجه:** متد `TransferService.transfer` در فایل `002_repository_pattern_and_transactions.py` را طوری ارتقا دهید که دو حساب را همیشه به ترتیب صعودی `id` (`min(from_id, to_id)` و سپس `max(from_id, to_id)`) واکشی کند؛ همچنین یک مسیر `/ledger` برای نمایش تمام ردیف‌های `LedgerEntryModel` بسازید و اثبات کنید تراکنش Rollback‌شده هیچ ردیفی در دفتر کل ثبت نمی‌کند.
3. **اجبار صفر بارگذاری تنبل با `raiseload`:** مسیر سومی به نام `/authors/strict` به فایل `003_relationships_and_n_plus_1_prevention.py` اضافه کنید که فقط از `.options(raiseload("*"))` استفاده کند و ببینید دسترسی به `author.books` خطا می‌دهد؛ سپس آن را با ترکیب `selectinload(AuthorModel.books)` و `raiseload("*")` اصلاح نمایید.

---

## منابع رسمی

- [آموزش یکپارچه رسمی SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/tutorial/)
- [مستندات AsyncIO در SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [تکنیک‌های بارگذاری روابط در SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html)
- [آموزش رسمی Alembic](https://alembic.sqlalchemy.org/en/latest/tutorial.html)

</div>
