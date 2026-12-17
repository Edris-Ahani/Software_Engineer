<div dir="rtl">

# فصل ۰۱۲ — PostgreSQL و SQL Server در پلتفرم‌های مدرن داده

> **مسیرنما:** [English](./012_PostgreSQL_and_SQL_Server_in_Data_Platforms_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل قادر خواهید بود:
- نقش دقیق **PostgreSQL** و **Microsoft SQL Server** را هم به‌عنوان منبع عملیاتی OLTP و هم به‌عنوان مخزن سرویس‌دهی کم‌تاخیر در پلتفرم‌های مدرن داده تبیین کنید.
- داده‌ها را به‌صورت امن و بدون آسیب به سرویس‌های عملیاتی استخراج کنید (Read Replicas، محدودسازی نرخ دسته‌ای، Timeout کوئری و Connection Pooling).
- پایپ‌لاین‌های **Change Data Capture (CDC)** را با مقایسه **Logical Replication (`pgoutput`) در PostgreSQL** (و جلوگیری از تورم WAL Slot!) در برابر **SQL Server CDC و Change Tracking** معماری کنید.
- پارتیشن‌بندی جداول بزرگ و استراتژی‌های ایندکس‌گذاری موثر (**B-Tree** و **BRIN** در Postgres؛ **Clustered و Columnstore Indexes** در SQL Server) را طراحی کنید.
- بارگذاری دسته‌ای پرسرعت (`COPY` در Postgres و `BULK INSERT` / `bcp` در SQL Server) را پیاده‌سازی کرده و هر دو موتور را با **Kafka / Debezium** و **ClickHouse** یکپارچه کنید.

### پیش‌نیازها
- آشنایی با الگوهای OLAP از [فصل ۰۱۱](../011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_Persian.md) و مبانی Kafka/CDC از [فصل‌های ۰۰۷ تا ۰۰۸](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_Persian.md).

---

## ۲. مفاهیم بنیادی و سازوکار داخلی

### ۲.۱ نقش منبع عملیاتی در برابر مصرف‌کننده تحلیلی
دیتابیس‌های رابطه‌ای مانند PostgreSQL و SQL Server همچنان ستون فقرات وضعیت تراکنشی کسب‌وکار (سفارش‌ها، صورتحساب، ثبت دستگاه‌ها، حساب کاربری) هستند. در یک پلتفرم داده دو نقش مجزا دارند:
1. **منبع عملیاتی بالادستی (System of Record):** تغییرات سطح ردیف را از طریق CDC به گذرگاه جریانی ارسال می‌کند تا مخازن تحلیلی (ClickHouse، Iceberg) در کمتر از یک ثانیه به‌روز بمانند.
2. **سرویس‌دهی عملیاتی پایین‌دستی (Reverse ETL / Point Lookups):** جداول خلاصه سمت مشتری یا امتیازهای ML را برای APIهایی که نیازمند جستجوی کلید اصلی در کمتر از `5 ms` با سازگاری ACID هستند ذخیره می‌کند.

### ۲.۲ استخراج امن داده بدون آسیب به OLTP
اجرای مستقیم `SELECT * FROM orders WHERE updated_at >= ...` روی دیتابیس اصلی OLTP باعث تخلیه Buffer Pool، رقابت قفل و اختلال در سرویس مشتریان می‌شود. چهار اصل ایمنی را همیشه رعایت کنید:
1. **استفاده از Read Replica (برای استخراج دسته‌ای):** اسنپ‌شات‌ها و Polling زمان‌بندی‌شده را به یک Read Replica فیزیکی مجزا هدایت کنید و در Postgres مقدار `max_standby_streaming_delay` (و در SQL Server ایزوله‌سازی Snapshot) را متعادل نگه دارید.
2. **صفحه‌بندی Keyset و کنترل نرخ (Throttling):** هرگز از `OFFSET 1000000` استفاده نکنید (در هر صفحه ۱ میلیون ردیف را اسکن و دور می‌ریزد). از صفحه‌بندی کلیدی (`WHERE id > last_seen_id ORDER BY id LIMIT 5000`) همراه با مکث کوتاه بین دسته‌ها استفاده کنید.
3. **Timeout سخت‌گیرانه و نقش کاربری مجزا:** برای Jobهای ETL کاربر مجزا با `statement_timeout = '30s'`، `lock_timeout = '5s'` و محدودیت `work_mem` (یا Resource Governor در SQL Server) تعریف کنید.
4. **مدیریت اتصالات (`PgBouncer` / `RDS Proxy`):** مانع شوید صدها کارگر Airflow یا Flink حد `max_connections` پستگرس را پر کنند (هر فرآیند بک‌اند پستگرس حدود ۵ تا ۱۰ مگابایت RAM مصرف می‌کند).

### ۲.۳ سازوکارهای CDC: مقایسه PostgreSQL و SQL Server

```text
[OLTP Primary: Postgres / SQL Server]
         |
         +--> [Transaction Log: WAL (pgoutput) / LDF (Capture Agent)]
                      |
                      v  (Zero polling queries on hot tables!)
            [Debezium Kafka Connect] --> [Kafka Topics: db.public.orders]
                                                |
                         +----------------------+----------------------+
                         v                                             v
               [Flink Enrichment]                       [ClickHouse ReplacingMergeTree]
```

| ویژگی | PostgreSQL Logical Replication (`pgoutput`) | SQL Server CDC | SQL Server Change Tracking (CT) |
| :--- | :--- | :--- | :--- |
| **سازوکار داخلی** | رمزگشایی جریان باینری **WAL** از طریق **Replication Slot** (`wal_level = logical`). | جاب SQL Agent لاگ تراکنش (**LDF**) را در جداول آینه‌ای `_CT` می‌نویسد. | ثبت سبک و همگام **فقط کلیدهای اصلی تغییریافته** (بدون مقادیر قدیم/جدید ستون‌ها). |
| **ثبت تاریخچه کامل تغییرات؟** | بله (مقادیر دقیق `before`/`after` با `REPLICA IDENTITY FULL` در صورت نیاز). | بله (تمامی به‌روزرسانی‌های میانی به‌صورت ناهمگام ثبت می‌شوند). | خیر (فقط آخرین وضعیت هنگام Join با جدول اصلی). |
| **ریسک عملیاتی اصلی** | **تورم WAL Slot!** اگر Debezium متوقف شود، پستگرس فایل‌های WAL را تا پرشدن ۱۰۰٪ دیسک نگه می‌دارد و سرور کرش می‌کند! | اگر Capture Agent متوقف شود فایل `LDF` کوتاه نمی‌شود؛ سربار I/O اضافی برای جداول `_CT`. | سربار ناچیز، اما تغییرات میانی بین دو Polling از دست می‌رود. |
| **راهکار پیشگیری** | تنظیم `max_slot_wal_keep_size` (PG 13+)، پایش `pg_replication_slots` و جدول Heartbeat! | هشدار روی `sys.dm_cdc_errors` و بررسی `log_reuse_wait_desc`. | تنظیم بازه نگهداری بزرگ‌تر از حداکثر زمان قطعی پایپ‌لاین. |

### ۲.۴ پارتیشن‌بندی جداول بزرگ و استراتژی‌های ایندکس‌گذاری
- **پارتیشن‌بندی:** هر دو موتور PostgreSQL (`PARTITION BY RANGE (created_at)`) و SQL Server (Partition Functions/Schemes) امکان حذف آنی داده‌های قدیمی با `DROP TABLE` / `SWITCH PARTITION` را می‌دهند و از طوفان Vacuum یا پرشدن لاگ تراکنش ناشی از `DELETE`های میلیون‌ردیفی جلوگیری می‌کنند.
- **ایندکس‌گذاری در PostgreSQL:**
  - **B-Tree:** پیش‌فرض برای فیلترهای دقیق تساوی/بازه و کلیدهای اصلی/خارجی، اما حجیم (`O(N)` ورودی).
  - **BRIN (Block Range Index):** فقط کمینه/بیشینه هر ۱۲۸ صفحه دیسک (~۱ مگابایت) را نگه می‌دارد. برای جداول سری‌زمانی الحاقی (`created_at`)، ایندکس BRIN حدود **۱۰۰۰ برابر کوچک‌تر** از B-Tree است و ۹۹٪ بلاک‌ها را رد می‌کند!
  - **Partial Indexes:** با ایندکس جزئی (`WHERE status = 'PENDING'`) ایندکس صف‌های فعال را بسیار کوچک در RAM نگه دارید.
- **ایندکس‌گذاری در SQL Server:**
  - **Clustered Index:** ترتیب فیزیکی ذخیره جدول در B-Tree را تعیین می‌کند (کلید باریک، ثابت و افزایشی مانند `BIGINT IDENTITY` انتخاب کنید تا Page Split رخ ندهد).
  - **Columnstore Index (Clustered / Nonclustered):** داده‌ها را در Rowgroupهای ستونی فشرده (۱ میلیون ردیفی) ذخیره می‌کند و SQL Server را بدون آسیب به درج‌های OLTP به یک موتور ترکیبی HTAP کارآمد تبدیل می‌سازد.

### ۲.۵ بارگذاری دسته‌ای پرسرعت و یکپارچه‌سازی با پلتفرم داده
- **`COPY` در PostgreSQL:** لایه تجزیه SQL را دور می‌زند و مستقیم روی صفحات جدول می‌نویسد (`COPY tbl FROM STDIN WITH (FORMAT binary)`). سرعتی معادل ۱۰۰ تا ۵۰۰ هزار ردیف در ثانیه دارد؛ مرتبه‌ها سریع‌تر از `INSERT`های تکی.
- **`BULK INSERT` / `bcp` / `SqlBulkCopy` در SQL Server:** با `TABLOCK` و مدل بازیابی `SIMPLE`/`BULK_LOGGED` بارگذاری موازی با حداقل لاگ‌برداری (Minimally Logged) انجام می‌دهد.
- **یکپارچه‌سازی با ClickHouse:**
  1. **آینه لحظه‌ای (توصیه‌شده):** `Postgres/SQL Server -> Debezium -> Kafka -> ClickHouse ReplacingMergeTree(ver)` با استفاده از `_lsn` / `_ts_ms` به‌عنوان ستون نسخه و پرچم `_is_deleted` برای حذف‌های نرم.
  2. **جستجوی مستقیم فدرال:** تابع جدولی `postgresql(...)` یا `PostgreSQL Dictionary` در ClickHouse جداول ابعادی کوچک (مثل `devices`) را برای Joinهای فوق‌سریع در RAM کش می‌کند.

---

## ۳. پیکربندی‌های محیط عملیاتی و مثال‌های کد

### ۳.۱ Logical Replication، پارتیشن‌بندی، ایندکس BRIN و پایش WAL در PostgreSQL
```sql
-- 1. Required postgresql.conf settings for safe Debezium CDC (restart required)
-- wal_level = logical
-- max_replication_slots = 10
-- max_wal_senders = 10
-- max_slot_wal_keep_size = '20GB'  -- CRITICAL safety cap preventing disk exhaustion!

-- 2. Partitioned append-only event/audit table with BRIN index
CREATE TABLE public.device_commands (
    command_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    device_id    TEXT NOT NULL,
    command_type TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'PENDING',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (command_id, created_at)
) PARTITION BY RANGE (created_at);

CREATE TABLE public.device_commands_2026_12
    PARTITION OF public.device_commands
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

-- Tiny BRIN index (~48 KB instead of hundreds of MB for B-Tree) on append-only timestamp
CREATE INDEX idx_device_commands_created_brin
    ON public.device_commands USING BRIN (created_at) WITH (pages_per_range = 64);

-- Partial B-Tree index covering only active pending rows
CREATE INDEX idx_device_commands_pending
    ON public.device_commands (device_id, created_at)
    WHERE status = 'PENDING';

-- 3. Create publication for Debezium pgoutput connector
CREATE PUBLICATION dbz_platform_pub FOR TABLE public.device_commands;

-- 4. Monitor replication slot WAL retention lag (alert if retained_mb > 5120)
SELECT
    slot_name,
    active,
    wal_status,
    round(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) / 1024.0 / 1024.0, 2) AS retained_mb
FROM pg_replication_slots;
```

### ۳.۲ فعال‌سازی CDC، ایندکس Columnstore و `BULK INSERT` در SQL Server
```sql
-- 1. Enable CDC at database and table level (requires SQL Server Agent running)
EXEC sys.sp_cdc_enable_db;

EXEC sys.sp_cdc_enable_table
    @source_schema = N'dbo',
    @source_name   = N'DeviceOrders',
    @role_name     = N'cdc_reader',
    @supports_net_changes = 1;

-- 2. Add a Nonclustered Columnstore Index for HTAP analytical queries over OLTP table
CREATE NONCLUSTERED COLUMNSTORE INDEX ncci_DeviceOrders_analytics
    ON dbo.DeviceOrders (TenantId, DeviceId, OrderStatus, TotalAmount, CreatedAt);

-- 3. High-speed minimally logged bulk ingestion
BULK INSERT dbo.StagingTelemetrySummary
FROM '/var/opt/mssql/import/telemetry_summary_20261217.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    BATCHSIZE = 50000,
    TABLOCK,
    KEEPNULLS
);
```

### ۳.۳ پیکربندی کانکتور Debezium PostgreSQL همراه با Heartbeat
```json
{
  "name": "pg-oltp-telemetry-cdc",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium_cdc",
    "database.password": "${env:PG_CDC_PASSWORD}",
    "database.dbname": "telemetry_oltp",
    "topic.prefix": "oltp",
    "plugin.name": "pgoutput",
    "slot.name": "debezium_telemetry_slot",
    "publication.name": "dbz_platform_pub",
    "table.include.list": "public.devices,public.device_commands",
    "heartbeat.interval.ms": "10000",
    "heartbeat.action.query": "INSERT INTO public.debezium_heartbeat(id, ts) VALUES (1, now()) ON CONFLICT (id) DO UPDATE SET ts = EXCLUDED.ts",
    "snapshot.mode": "initial"
  }
}
```

---

## ۴. اشتباهات رایج و دام‌های عملیاتی

1. **پایش نکردن Replication Slotهای PostgreSQL و پرشدن دیسک:** در یک دیتابیس پرترافیک که جدول CDC آن کم‌ترافیک است، اگر نوشتنی روی جدول تحت پوشش رخ ندهد `restart_lsn` جلو نمی‌رود و صدها گیگابایت WAL انباشته می‌شود! همیشه `max_slot_wal_keep_size` و `heartbeat.action.query` را هم‌زمان فعال کنید.
2. **صفحه‌بندی با `OFFSET` برای Backfillهای بزرگ OLTP:** دستور `LIMIT 10000 OFFSET 5000000` دیتابیس را وادار به اسکن ۵ میلیون ردیف در هر صفحه می‌کند (پیچیدگی کل `O(N^2)`). همیشه از Keyset Pagination استفاده کنید.
3. **ساخت ایندکس BRIN روی ستون‌های تصادفی یا پرتغییر:** BRIN فقط زمانی کارآمد است که مقادیر ستون همبستگی فیزیکی قوی با ترتیب صفحات دیسک داشته باشند (مانند `created_at` الحاقی). روی UUIDهای تصادفی، BRIN کل جدول را اسکن می‌کند.
4. **اجرای حلقه‌های `DELETE` به‌جای `DROP PARTITION`:** حذف ۵۰ میلیون ردیف در Postgres باعث تورم شدید Dead Tuple و بحران `autovacuum` می‌شود و در SQL Server فایل `LDF` را پر می‌کند. بر اساس تاریخ پارتیشن‌بندی کرده و پارتیشن را آنی حذف کنید.
5. **فراموش کردن `REPLICA IDENTITY FULL` هنگام نیاز به مقادیر `BEFORE`:** به‌طور پیش‌فرض WAL پستگرس در عملیات `DELETE`/`UPDATE` فقط کلید اصلی رکورد قبلی را ثبت می‌کند. اگر پایپ‌لاین Flink یا ClickHouse به مقادیر قبلی ستون‌ها نیاز دارد، `REPLICA IDENTITY FULL` را به‌صورت گزینشی تنظیم کنید (با توجه به افزایش حجم WAL).

---

## ۵. تمرین عملی

### بررسی اسکیمای OLTP، بارگذاری سریع با `COPY` و مقایسه BRIN در برابر B-Tree
1. اسکیمای OLTP محلی PostgreSQL در [001_init_oltp.sql](../lab/postgres/001_init_oltp.sql) را بررسی و راه‌اندازی کنید.
2. به کانتینر محلی PostgreSQL متصل شوید و بارگذاری دسته‌ای پرسرعت با `COPY` را تمرین کنید:
   ```bash
   # Bulk load 500,000 synthetic rows into a staging table using COPY via stdin
   python -c "import time; [print(f'dev-{i%1000},2026-12-17T00:{(i//10000)%60:02d}:00Z,{40+(i%30)}') for i in range(500000)]" \
     | docker exec -i postgres psql -U postgres -d telemetry_oltp \
       -c "COPY public.staging_readings (device_id, recorded_at, cpu_temp) FROM STDIN WITH (FORMAT csv);"
   ```
3. **معیارهای پذیرش:**
   - حجم ایندکس (`pg_size_pretty(pg_relation_size(...))`) و زمان اجرای `EXPLAIN (ANALYZE, BUFFERS)` را بین یک **ایندکس B-Tree** و یک **ایندکس BRIN** روی ستون مرتب زمانی `recorded_at` برای ۵۰۰٬۰۰۰ ردیف مقایسه کنید.
   - خروجی `SHOW wal_level;` و کوئری `pg_replication_slots` را بررسی کنید تا توانایی اندازه‌گیری مگابایت WAL نگه‌داری‌شده را تایید کنید.
   - یک اسکریپت استخراج پایتون با Keyset Pagination و `SET LOCAL statement_timeout = '15s'` بنویسید که دسته‌های ۱۰٬۰۰۰ ردیفی را بدون استفاده از `OFFSET` استخراج کند.

---

## ۶. مراجع مستندات رسمی

- PostgreSQL Logical Replication & Slots (`max_slot_wal_keep_size`): https://www.postgresql.org/docs/current/logical-replication.html
- PostgreSQL BRIN Indexes & Table Partitioning: https://www.postgresql.org/docs/current/brin.html
- Microsoft SQL Server Change Data Capture (CDC) vs Change Tracking: https://learn.microsoft.com/en-us/sql/relational-databases/track-changes/track-data-changes-sql-server
- Microsoft SQL Server Columnstore Indexes Architecture: https://learn.microsoft.com/en-us/sql/relational-databases/indexes/columnstore-indexes-overview
- Debezium PostgreSQL & SQL Server Connectors: https://debezium.io/documentation/reference/stable/connectors/postgresql.html

---

> **فصل قبلی:** [فصل ۰۱۱ — ClickHouse و پایگاه‌های داده تحلیلی](../011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_Persian.md) | **فصل بعدی:** [فصل ۰۱۳ — داده‌های تله‌متری و سری‌زمانی در مقیاس بزرگ](../013_Large_Scale_Telemetry_and_Time_Series_Data/013_Large_Scale_Telemetry_and_Time_Series_Data_Persian.md)

</div>
