# Chapter 008: Databases: PostgreSQL, SQLx, and SeaORM

[Persian](008_Databases_PostgreSQL_SQLx_and_SeaORM_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 007: Tower Middleware and Layers](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_English.md) · [Next: Chapter 009 — Authentication, JWT, RBAC, and Security →](../009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Compare Rust's three leading PostgreSQL ecosystems — **`SQLx`**, **`SeaORM`**, and **`Diesel` + `diesel-async`** — and choose the right data access layer for your team and workload.
2. Build production PostgreSQL repositories with **`SQLx`**: tuned `PgPoolOptions`, compile-time checked `query_as!`, offline `.sqlx/` builds, atomic transactions, `sqlx migrate`, and PostgreSQL `JSONB`/`UUID`/`ARRAY` types.
3. Model async entities, relations, eager loading (**N+1 query prevention** with `find_with_related`), and programmatic migrations with **`SeaORM`**.
4. Implement the **Repository + Unit of Work** pattern cleanly inside Axum 0.8 and translate PostgreSQL **SQLSTATE** errors (`23505`, `23503`) into semantic HTTP `AppError` responses.

---

## 1. Choosing a Rust PostgreSQL Stack: SQLx vs. SeaORM vs. Diesel

| Dimension | **SQLx (0.8)** | **SeaORM (1.x)** | **Diesel (2.x) + `diesel-async`** |
| :--- | :--- | :--- | :--- |
| **Abstraction Style** | Async SQL toolkit (write real SQL, zero ORM magic) | Full async ActiveRecord / DataMapper ORM (built on SQLx) | Compile-time typed Rust Query Builder DSL + ORM |
| **Compile-Time Checking** | `query!` / `query_as!` checked against live PostgreSQL (or offline `.sqlx/` JSON cache) | Runtime SQL generation; strongly typed column enums & models | Checked purely in Rust's type system via `schema.rs` (no live DB needed at compile time!) |
| **Complex SQL (CTEs, Window Functions, Lateral Joins, JSONB ops)** | **First-class** — full power of PostgreSQL SQL | Possible via `Statement::from_sql_and_values`, slightly verbose | Possible via `sql_query`, though DSL gets complex for deep CTEs |
| **Relations & N+1 Prevention** | Manual `JOIN` / `WHERE id = ANY($1)` batching | Built-in `find_with_related` & `find_also_related` loaders | Built-in `belonging_to` + `grouped_by` batching |
| **Migrations** | Pure SQL files (`sqlx migrate run` / `sqlx::migrate!`) | Rust code migrations (`sea-orm-migration`, DB-portable) | Pure SQL files (`diesel migration run` / `diesel_migrations`) |
| **Async Support** | Native Tokio async from day one | Native Tokio async (uses SQLx pools underneath) | Via `diesel-async` + `deadpool` / `bb8` async pool |
| **Compile Speed** | Fast (macros are lightweight) | Moderate | Slowest (heavy trait/type-level checking) |
| **Best Fit** | High-performance APIs, teams fluent in SQL, PostgreSQL-specific features | Rapid CRUD development, multi-entity graphs, teams coming from Prisma/TypeORM/EF Core | Teams wanting strict Rust-DSL schema checking without running Postgres during `cargo check` |

---

## 2. Production PostgreSQL with `SQLx`

### 2.1 Connection Pool Tuning (`PgPoolOptions`)

Never use a raw unconfigured pool in production. Tune limits to match your PostgreSQL `max_connections` budget (remembering multiple app replicas share the same database):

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

### 2.2 Compile-Time Checked Queries (`query_as!`) & PostgreSQL Native Types

SQLx shines with PostgreSQL-native data types: **`UUID`**, **`JSONB`** (`sqlx::types::Json<T>`), **`TEXT[]`** (`Vec<String>`), **`TIMESTAMPTZ`**, and custom PostgreSQL **`ENUM`** types:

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

> **CI/Docker Offline Mode (`SQLX_OFFLINE=true`):** Run `cargo sqlx prepare --workspace` locally against your dev database to generate `.sqlx/*.json` metadata files and commit them to Git. In Docker builds and CI pipelines, set `ENV SQLX_OFFLINE=true` so `cargo build --release` verifies every SQL query with **zero database connection required**!

### 2.3 Atomic Transactions & Automatic Rollback on Drop

In SQLx, a `Transaction<'_, Postgres>` **automatically rolls back if dropped before `.commit().await`** — making `?` early returns completely panic-safe and leak-free:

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

## 3. Async ORM Modeling with `SeaORM`

When your domain has dozens of relational entities and dynamic filter combinations, **SeaORM** eliminates repetitive SQL boilerplate while remaining 100% async on top of SQLx.

### 3.1 Entities, Relations, and N+1 Query Prevention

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

#### Avoiding the N+1 Query Trap

Never loop over users and query orders inside the loop (`1 + N` round-trips). Use **`find_with_related`** (which executes a single `LEFT JOIN` or batched `IN (...)` query):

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

### 3.2 Programmatic Migrations (`sea-orm-migration`)

SeaORM migrations are written in Rust using `sea-query` (`Table::create()...`), giving compile-time schema definitions and seamless support for PostgreSQL, MySQL, and SQLite:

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

## 4. `Diesel` + `diesel-async` in Axum 0.8

Traditional Diesel is synchronous, which **blocks Tokio worker threads** unless wrapped in `spawn_blocking`. For modern Axum 0.8 backends that prefer Diesel's zero-database compile-time DSL, use **`diesel-async`** paired with **`deadpool`**:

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

## 5. Translating PostgreSQL SQLSTATE Errors Cleanly into `AppError`

Never bubble raw `sqlx::Error` directly to HTTP clients. Inspect PostgreSQL's standard 5-character **SQLSTATE** code to map database constraints cleanly to semantic HTTP statuses:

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

## 6. Runnable Example

The companion example implements a clean, self-contained **Repository & Transactional Unit-of-Work** Axum 0.8 API (`accounts` & atomic `POST /transfers`) demonstrating optimistic rollback on insufficient funds, duplicate constraint mapping (`409 Conflict`), and deterministic locking — runnable immediately with zero external PostgreSQL daemon required.

- **Source File:** [008_repository_pattern_and_transactions.rs](../examples/src/bin/008_repository_pattern_and_transactions.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 008_repository_pattern_and_transactions -- --serve
```

### Expected Output (Default Self-Test Mode)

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

## 7. Common Mistakes & Pitfalls

1. **Holding a PostgreSQL transaction open across an external HTTP call:**
   - **Symptom:** Connection pool exhausts quickly under traffic and row locks cause cascading timeouts.
   - **Fix:** Keep database transactions ultra-short (pure SQL reads/writes only). Perform external payment/email API calls outside the transaction using the **Transactional Outbox** pattern.
2. **N+1 queries inside an async loop:**
   - **Symptom:** Listing 100 orders executes 101 database round-trips, multiplying p99 latency by 50x.
   - **Fix:** Use `JOIN`, `WHERE id = ANY($1)` (SQLx), or `find_with_related` (SeaORM).
3. **Locking rows in arbitrary order inside concurrent transactions:**
   - **Symptom:** PostgreSQL `40P01 deadlock detected` errors under concurrent transfers.
   - **Fix:** Always sort locked primary keys (`ORDER BY id FOR UPDATE`) deterministically.
4. **Forgetting `cargo sqlx prepare` before Docker/CI builds:**
   - **Symptom:** `error: set DATABASE_URL to use query macros online, or run cargo sqlx prepare`.
   - **Fix:** Regenerate `.sqlx/` whenever migrations or queries change and run `SQLX_OFFLINE=true cargo check` in CI.

---

## 8. Practice Exercises

1. **Idempotent Transfer Key:** Add an `idempotency_key: Uuid` field to `POST /transfers` (with a `UNIQUE` index in PostgreSQL) so retrying the same transfer after a network timeout returns the original result instead of double-charging the sender.
2. **Cursor-Based Pagination in SQLx:** Replace `OFFSET`/`LIMIT` pagination on `orders` with keyset (cursor) pagination (`WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT $3`) so deep pages stay $O(\log N)$ instead of $O(N)$.
3. **SeaORM `find_with_related` Benchmark:** Model `Author` (1) → `Post` (N) in SeaORM, seed 50 authors with 10 posts each, and compare query count using `tracing` SQL logs between a naive `for` loop and `.find_with_related(post::Entity)`.

---

[← Chapter 007](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 009 — Authentication, JWT, RBAC, and Security →](../009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_English.md)
