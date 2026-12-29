<div dir="rtl">

# فصل ۰۰۸: پایگاه‌های داده: PostgreSQL، SQLx و SeaORM

[English](008_Databases_PostgreSQL_SQLx_and_SeaORM_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۷: میان‌افزارهای Tower و لایه‌ها](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_Persian.md) · [بعدی: فصل ۰۰۹ — احراز هویت، JWT، RBAC و امنیت ←](../009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. سه اکوسیستم اصلی کار با PostgreSQL در Rust — یعنی **`SQLx`**، **`SeaORM`** و **`Diesel` + `diesel-async`** — را عمیقاً مقایسه کنید و بهترین گزینه را برای تیم و معماری خود برگزینید.
2. ریپازیتوری‌های پروداکشن PostgreSQL را با **`SQLx`** بسازید: تنظیم دقیق `PgPoolOptions`، کوئری‌های بررسی‌شده در زمان کامپایل (`query_as!`)، حالت آفلاین `.sqlx/`، تراکنش‌های اتمیک، `sqlx migrate` و انواع بومی `JSONB`/`UUID`/`ARRAY`.
3. مدل‌های Async، روابط، بارگذاری یکجا (**جلوگیری از معضل N+1** با `find_with_related`) و مایگریشن‌های کدبیس را در **`SeaORM`** پیاده‌سازی نمایید.
4. الگوی **Repository + Unit of Work** را به‌شکل تمیز در Axum 0.8 پیاده کنید و کدهای **SQLSTATE** پستگرس (`23505`، `23503`) را به `AppError`های معنادار HTTP ترجمه نمایید.

---

## ۱. مقایسه پشته PostgreSQL در Rust: مقایسه SQLx، SeaORM و Diesel

| معیار | **SQLx (0.8)** | **SeaORM (1.x)** | **Diesel (2.x) + `diesel-async`** |
| :--- | :--- | :--- | :--- |
| **سبک انتزاع** | جعبه‌ابزار Async SQL (نوشتن SQL واقعی بدون جادوی ORM) | ORM کامل Async با سبک ActiveRecord / DataMapper (روی SQLx) | Query Builder کاملاً تایپ‌شده در زمان کامپایل + ORM |
| **بررسی زمان کامپایل** | ماکروهای `query!` و `query_as!` در برابر PostgreSQL زنده (یا کش آفلاین `.sqlx/`) | تولید SQL در زمان اجرا؛ ستون‌ها و مدل‌ها کاملاً تایپ‌شده | بررسی کاملاً داخل سیستم نوع Rust از طریق `schema.rs` (بدون نیاز به دیتابیس زنده هنگام کامپایل!) |
| **کوئری‌های پیچیده SQL (CTE، Window Function، عملگرهای JSONB)** | **درجه یک** — تمام قدرت بومی PostgreSQL | ممکن با `Statement::from_sql_and_values` (کمی پرکدتر) | ممکن با `sql_query`، اما DSL در CTEهای عمیق پیچیده می‌شود |
| **روابط و پیشگیری از N+1** | دستی با `JOIN` یا `WHERE id = ANY($1)` | آماده با `find_with_related` و `find_also_related` | آماده با `belonging_to` و `grouped_by` |
| **مایگریشن‌ها** | فایل‌های SQL خالص (`sqlx migrate run` / `sqlx::migrate!`) | کد Rust با `sea-orm-migration` (قابل حمل بین دیتابیس‌ها) | فایل‌های SQL خالص (`diesel migration run`) |
| **پشتیبانی Async** | بومی روی Tokio از روز اول | بومی روی Tokio (در زیرلایه از Poolهای SQLx استفاده می‌کند) | از طریق `diesel-async` + Poolهای `deadpool` / `bb8` |
| **سرعت کامپایل** | سریع (ماکروهای سبک) | متوسط | کندترین (بررسی‌های سنگین در سطح Trait) |
| **بهترین کاربرد** | APIهای پرسرعت، تیم‌های مسلط به SQL، امکانات خاص PostgreSQL | توسعه سریع CRUD، گراف‌های چندجدولی، تیم‌های آشنا با Prisma/EF Core | تیم‌هایی که بررسی DSL اسکیما بدون نیاز به دیتابیس در `cargo check` می‌خواهند |

---

## ۲. استفاده پروداکشن از PostgreSQL با `SQLx`

### ۲.۱ تنظیم دقیق Connection Pool (`PgPoolOptions`)

در محیط پروداکشن هرگز از Pool با تنظیمات پیش‌فرض بدون کنترل استفاده نکنید. سقف اتصالات را متناسب با `max_connections` سرور PostgreSQL (تقسیم بر تعداد Replicaهای اپلیکیشن) تنظیم کنید:

```rust
use std::time::Duration;
use sqlx::{PgPool, postgres::PgPoolOptions};

pub async fn create_pg_pool(database_url: &str) -> Result<PgPool, sqlx::Error> {
    let pool = PgPoolOptions::new()
        // Keep well below Postgres `max_connections / replica_count`
        .max_connections(20)
        .min_connections(2)
        // Fail fast instead of hanging HTTP handlers forever under pool saturation
        .acquire_timeout(Duration::from_secs(5))
        // Recycle idle/old connections gracefully across load balancers & RDS failovers
        .idle_timeout(Duration::from_secs(300))
        .max_lifetime(Duration::from_secs(1800))
        .test_before_acquire(true)
        .connect(database_url)
        .await?;

    // Run embedded migrations automatically on startup (optional in multi-replica clusters;
    // prefer a dedicated release/init job for large zero-downtime migrations)
    sqlx::migrate!("./migrations").run(&pool).await?;

    Ok(pool)
}
```

### ۲.۲ کوئری‌های بررسی‌شده در زمان کامپایل (`query_as!`) و انواع بومی PostgreSQL

SQLx پشتیبانی فوق‌العاده‌ای از انواع بومی PostgreSQL دارد: **`UUID`**، **`JSONB`** (`sqlx::types::Json<T>`)، آرایه‌های **`TEXT[]`** (`Vec<String>`)، **`TIMESTAMPTZ`** و **`ENUM`**های اختصاصی دیتابیس:

```sql
-- migrations/20250101000001_create_orders.sql
CREATE TYPE order_status AS ENUM ('pending', 'paid', 'cancelled');

CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status      order_status NOT NULL DEFAULT 'pending',
    total_cents BIGINT NOT NULL CHECK (total_cents >= 0),
    tags        TEXT[] NOT NULL DEFAULT '{}',
    metadata    JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_orders_customer_created ON orders (customer_id, created_at DESC);
```

```rust
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Type, types::Json};
use uuid::Uuid;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Type)]
#[sqlx(type_name = "order_status", rename_all = "snake_case")]
pub enum OrderStatus {
    Pending,
    Paid,
    Cancelled,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OrderMetadata {
    pub coupon_code: Option<String>,
    pub source_channel: String,
}

#[derive(Debug, Serialize)]
pub struct OrderRow {
    pub id: Uuid,
    pub customer_id: Uuid,
    pub status: OrderStatus,
    pub total_cents: i64,
    pub tags: Vec<String>,
    pub metadata: Json<OrderMetadata>,
    pub created_at: DateTime<Utc>,
}

pub async fn insert_order(
    pool: &PgPool,
    customer_id: Uuid,
    total_cents: i64,
    tags: &[String],
    metadata: OrderMetadata,
) -> Result<OrderRow, sqlx::Error> {
    let order_id = Uuid::new_v4();

    // Checked at compile time against PostgreSQL (or `.sqlx/` offline cache)!
    sqlx::query_as!(
        OrderRow,
        r#"
        INSERT INTO orders (id, customer_id, total_cents, tags, metadata)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING
            id,
            customer_id,
            status AS "status: OrderStatus",
            total_cents,
            tags,
            metadata AS "metadata: Json<OrderMetadata>",
            created_at
        "#,
        order_id,
        customer_id,
        total_cents,
        tags,
        Json(metadata) as Json<OrderMetadata>,
    )
    .fetch_one(pool)
    .await
}
```

> **بیلد آفلاین در Docker و CI (`SQLX_OFFLINE=true`):** به‌صورت محلی روی دیتابیس توسعه دستور `cargo sqlx prepare --workspace` را اجرا کنید تا فایل‌های متادیتای `.sqlx/*.json` تولید شوند و آن‌ها را در Git ذخیره کنید. در Dockerfile و CI با تنظیم `ENV SQLX_OFFLINE=true`، دستور `cargo build --release` تمام کوئری‌های SQL را **بدون نیاز به اتصال به دیتابیس زنده** در زمان کامپایل راستی‌آزمایی می‌کند!

### ۲.۳ تراکنش‌های اتمیک و Rollback خودکار هنگام `Drop`

در SQLx، یک `Transaction<'_, Postgres>` اگر پیش از `.commit().await` از محدوده خارج (`Drop`) شود، **به‌صورت خودکار Rollback می‌شود** — بنابراین خروج زودهنگام با عملگر `?` کاملاً ایمن است:

```rust
use sqlx::PgPool;
use uuid::Uuid;

pub async fn transfer_funds(
    pool: &PgPool,
    from_account: Uuid,
    to_account: Uuid,
    amount_cents: i64,
) -> Result<(), sqlx::Error> {
    let mut tx = pool.begin().await?;

    // Lock accounts in deterministic UUID order to prevent deadlocks!
    let (first, second) = if from_account < to_account {
        (from_account, to_account)
    } else {
        (to_account, from_account)
    };

    sqlx::query!(
        "SELECT id FROM accounts WHERE id IN ($1, $2) ORDER BY id FOR UPDATE",
        first,
        second
    )
    .fetch_all(&mut *tx)
    .await?;

    let debited = sqlx::query!(
        r#"
        UPDATE accounts
        SET balance_cents = balance_cents - $1
        WHERE id = $2 AND balance_cents >= $1
        "#,
        amount_cents,
        from_account
    )
    .execute(&mut *tx)
    .await?;

    if debited.rows_affected() == 0 {
        // Returning Err drops `tx`, triggering automatic ROLLBACK
        return Err(sqlx::Error::RowNotFound);
    }

    sqlx::query!(
        "UPDATE accounts SET balance_cents = balance_cents + $1 WHERE id = $2",
        amount_cents,
        to_account
    )
    .execute(&mut *tx)
    .await?;

    tx.commit().await?;
    Ok(())
}
```

---

## ۳. مدل‌سازی غیرهمگام با `SeaORM`

زمانی که دامنه شما شامل ده‌ها موجودیت رابطه‌ای و فیلترهای پویای متعدد است، **SeaORM** کدهای تکراری SQL را حذف می‌کند در حالی که ۱۰۰٪ غیرهمگام روی SQLx اجرا می‌شود.

### ۳.۱ موجودیت‌ها، روابط و پیشگیری از کوئری‌های N+1

```rust
use sea_orm::entity::prelude::*;

// --- entity/user.rs ---
#[derive(Clone, Debug, PartialEq, Eq, DeriveEntityModel)]
#[sea_orm(table_name = "users")]
pub struct Model {
    #[sea_orm(primary_key, auto_increment = false)]
    pub id: Uuid,
    #[sea_orm(unique)]
    pub email: String,
}

#[derive(Copy, Clone, Debug, EnumIter, DeriveRelation)]
pub enum Relation {
    #[sea_orm(has_many = "super::order::Entity")]
    Orders,
}

impl Related<super::order::Entity> for Entity {
    fn to() -> RelationDef {
        Relation::Orders.def()
    }
}

impl ActiveModelBehavior for ActiveModel {}
```

#### جلوگیری از تله N+1

هرگز درون یک حلقه روی کاربران، سفارش‌های هر کاربر را جداگانه کوئری نزنید (`1 + N` رفت‌وبرگشت شبکه). از **`find_with_related`** استفاده کنید (که یک `LEFT JOIN` یا کوئری دسته‌ای `IN (...)` اجرا می‌کند):

```rust
use sea_orm::{DatabaseConnection, DbErr, EntityTrait, QueryOrder, TransactionTrait};

pub async fn list_users_with_orders(
    db: &DatabaseConnection,
) -> Result<Vec<(user::Model, Vec<order::Model>)>, DbErr> {
    // Executes efficiently in 1 query (JOIN), NOT N+1 queries!
    user::Entity::find()
        .find_with_related(order::Entity)
        .order_by_asc(user::Column::Email)
        .all(db)
        .await
}

pub async fn create_user_and_welcome_order(
    db: &DatabaseConnection,
    email: String,
) -> Result<Uuid, DbErr> {
    db.transaction::<_, Uuid, DbErr>(|txn| {
        Box::pin(async move {
            let user_id = Uuid::new_v4();
            let new_user = user::ActiveModel {
                id: sea_orm::Set(user_id),
                email: sea_orm::Set(email),
            };
            new_user.insert(txn).await?;
            // Insert related records on the exact same `txn` handle...
            Ok(user_id)
        })
    })
    .await
    .map_err(|err| match err {
        sea_orm::TransactionError::Connection(e) | sea_orm::TransactionError::Transaction(e) => e,
    })
}
```

### ۳.۲ مایگریشن‌های برنامه‌نویسی‌شده (`sea-orm-migration`)

مایگریشن‌های SeaORM با کد Rust و `sea-query` (`Table::create()...`) نوشته می‌شوند و از ایمنی زمان کامپایل و قابلیت حمل روی PostgreSQL، MySQL و SQLite برخوردارند:

```rust
use sea_orm_migration::prelude::*;

#[derive(DeriveMigrationName)]
pub struct Migration;

#[async_trait::async_trait]
impl MigrationTrait for Migration {
    async fn up(&self, manager: &SchemaManager) -> Result<(), DbErr> {
        manager
            .create_table(
                Table::create()
                    .table(Users::Table)
                    .if_not_exists()
                    .col(ColumnDef::new(Users::Id).uuid().not_null().primary_key())
                    .col(ColumnDef::new(Users::Email).string().not_null().unique_key())
                    .to_owned(),
            )
            .await
    }

    async fn down(&self, manager: &SchemaManager) -> Result<(), DbErr> {
        manager
            .drop_table(Table::drop().table(Users::Table).to_owned())
            .await
    }
}

#[derive(DeriveIden)]
enum Users {
    Table,
    Id,
    Email,
}
```

---

## ۴. استفاده از `Diesel` + `diesel-async` در Axum 0.8

نسخه سنتی Diesel همگام (Synchronous) است و در صورت اجرای مستقیم روی Tokio، **نخ‌های Worker را مسدود می‌کند** مگر اینکه داخل `spawn_blocking` برود. برای پروژه‌های مدرن Axum 0.8 که DSL بررسی‌شده در زمان کامپایل Diesel را می‌پسندند، از **`diesel-async`** همراه با Pool ناهمگام **`deadpool`** استفاده کنید:

```rust
use diesel::prelude::*;
use diesel_async::{
    AsyncPgConnection, RunQueryDsl,
    pooled_connection::{AsyncDieselConnectionManager, deadpool::Pool},
};
use uuid::Uuid;

// Generated by `diesel print-schema` into `src/schema.rs`
diesel::table! {
    users (id) {
        id -> Uuid,
        email -> Text,
    }
}

#[derive(Queryable, Selectable)]
#[diesel(table_name = users)]
#[diesel(check_for_backend(diesel::pg::Pg))]
pub struct UserRecord {
    pub id: Uuid,
    pub email: String,
}

pub type DieselPool = Pool<AsyncPgConnection>;

pub fn build_diesel_pool(database_url: &str) -> Result<DieselPool, Box<dyn std::error::Error>> {
    let config = AsyncDieselConnectionManager::<AsyncPgConnection>::new(database_url);
    let pool = Pool::builder(config).max_size(20).build()?;
    Ok(pool)
}

pub async fn find_user_by_email(
    pool: &DieselPool,
    target_email: &str,
) -> Result<Option<UserRecord>, Box<dyn std::error::Error + Send + Sync>> {
    let mut conn = pool.get().await?;
    let user = users::table
        .filter(users::email.eq(target_email))
        .select(UserRecord::as_select())
        .first(&mut conn)
        .await
        .optional()?;
    Ok(user)
}
```

---

## ۵. نگاشت تمیز کدهای SQLSTATE پستگرس به `AppError`

هرگز خطای خام `sqlx::Error` را مستقیم به کلاینت HTTP نفرستید. کد ۵ کاراکتری استاندارد **SQLSTATE** پستگرس را بررسی کنید و محدودیت‌های دیتابیس را به کد وضعیت HTTP معنادار تبدیل نمایید:

```rust
use sqlx::Error as SqlxError;

pub enum DomainDbError {
    NotFound,
    UniqueConflict { constraint: Option<String> },
    ForeignKeyViolation,
    Unexpected(SqlxError),
}

impl From<SqlxError> for DomainDbError {
    fn from(err: SqlxError) -> Self {
        match err {
            SqlxError::RowNotFound => Self::NotFound,
            SqlxError::Database(ref db_err) => match db_err.code().as_deref() {
                // 23505: unique_violation -> HTTP 409 Conflict
                Some("23505") => Self::UniqueConflict {
                    constraint: db_err.constraint().map(ToOwned::to_owned),
                },
                // 23503: foreign_key_violation -> HTTP 400 / 422
                Some("23503") => Self::ForeignKeyViolation,
                _ => Self::Unexpected(err),
            },
            other => Self::Unexpected(other),
        }
    }
}
```

---

## ۶. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل یک API کامل و مستقل با الگوی **Repository و Unit of Work تراکنشی** در Axum 0.8 (`accounts` و انتقال وجه اتمیک `POST /transfers`) پیاده‌سازی می‌کند که Rollback خودکار در صورت کمبود موجودی، خطای تکراری (`409 Conflict`) و قفل‌گذاری قطعی را بدون نیاز به اجرای سرور PostgreSQL خارجی به‌صورت درون‌فرآیندی تست می‌کند.

- **فایل منبع:** [008_repository_pattern_and_transactions.rs](../examples/src/bin/008_repository_pattern_and_transactions.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 008: Repository Pattern & Atomic Transactions ===
POST /accounts (alice, $500)    -> 201 Created
POST /accounts (bob, $100)      -> 201 Created
POST /accounts (duplicate)      -> 409 Conflict
POST /transfers ($150 a -> b)   -> 200 OK (balances updated atomically)
POST /transfers ($9999 a -> b)  -> 422 Unprocessable Entity (transaction rolled back!)
GET  /accounts                  -> 200 OK (alice=350, bob=250 verified)
All Chapter 008 self-tests passed!
```

---

## ۷. اشتباهات رایج و تله‌ها

1. **باز نگه داشتن تراکنش PostgreSQL هنگام فراخوانی API خارجی (HTTP):**
   - **نشانه:** Pool اتصالات زیر ترافیک خیلی سریع پر می‌شود و قفل سطرها باعث Timeout زنجیره‌ای می‌گردد.
   - **راه‌حل:** تراکنش‌ها را فوق‌العاده کوتاه (صرفاً خواندن و نوشتن SQL) نگه دارید و فراخوانی‌های پرداخت/ایمیل را با الگوی **Transactional Outbox** خارج از تراکنش انجام دهید.
2. **اجرای کوئری‌های N+1 درون یک حلقه Async:**
   - **نشانه:** فهرست کردن ۱۰۰ سفارش باعث ۱۰۱ رفت‌وبرگشت به دیتابیس و ۵۰ برابر شدن تأخیر p99 می‌شود.
   - **راه‌حل:** از `JOIN`، `WHERE id = ANY($1)` در SQLx یا `find_with_related` در SeaORM استفاده کنید.
3. **قفل کردن سطرها با ترتیب نامنظم در تراکنش‌های همزمان:**
   - **نشانه:** خطای `40P01 deadlock detected` از PostgreSQL در انتقال‌های همزمان.
   - **راه‌حل:** کلیدهای اصلی مورد قفل را همیشه با ترتیب قطعی (`ORDER BY id FOR UPDATE`) قفل کنید.
4. **فراموش کردن `cargo sqlx prepare` پیش از بیلد Docker/CI:**
   - **نشانه:** خطای کامپایل `set DATABASE_URL to use query macros online, or run cargo sqlx prepare`.
   - **راه‌حل:** پس از هر تغییر مایگریشن یا کوئری، پوشه `.sqlx/` را بازتولید کنید و در CI دستور `SQLX_OFFLINE=true cargo check` را اجرا نمایید.

---

## ۸. تمرین‌های عملی

1. **کلید Idempotency برای انتقال وجه:** فیلد `idempotency_key: Uuid` را به `POST /transfers` اضافه کنید (با ایندکس `UNIQUE` در PostgreSQL) تا تکرار یک درخواست پس از Timeout شبکه به‌جای کسر مجدد موجودی، همان نتیجه اولیه را برگرداند.
2. **صفحه‌بندی Cursor-Based در SQLx:** صفحه‌بندی `OFFSET`/`LIMIT` روی جدول `orders` را با Keyset Pagination (`WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT $3`) جایگزین کنید تا صفحات عمیق به‌جای $O(N)$ در زمان $O(\log N)$ اجرا شوند.
3. **مقایسه `find_with_related` در SeaORM:** رابطه `Author` (۱) ← `Post` (N) را در SeaORM مدل کنید، ۵۰ نویسنده با هرکدام ۱۰ پست بسازید و تعداد کوئری‌های ثبت‌شده در لاگ SQL را بین یک حلقه ساده و `.find_with_related(post::Entity)` مقایسه کنید.

---

[→ فصل ۰۰۷](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۹ — احراز هویت، JWT، RBAC و امنیت ←](../009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_Persian.md)

</div>
