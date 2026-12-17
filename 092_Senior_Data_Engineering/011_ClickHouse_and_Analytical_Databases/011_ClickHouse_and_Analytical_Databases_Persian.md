<div dir="rtl">

# فصل ۰۱۱ — ClickHouse و پایگاه‌های داده تحلیلی: معماری داخلی و تسلط عملیاتی

> **مسیرنما:** [English](./011_ClickHouse_and_Analytical_Databases_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل قادر خواهید بود:
- توضیح دهید چرا **ذخیره‌سازی ستونی (Columnar Storage)**، **اجرای برداری (Vectorized Execution)** و دستورالعمل‌های **SIMD** به ClickHouse اجازه می‌دهند میلیاردها ردیف را در ثانیه روی سخت‌افزار معمولی اسکن کند.
- موتور مناسب را از خانواده **MergeTree** (`MergeTree`، `ReplacingMergeTree`، `SummingMergeTree`، `AggregatingMergeTree`، `CollapsingMergeTree`، `ReplicatedMergeTree`، `Distributed`) انتخاب کنید.
- کلید مرتب‌سازی `ORDER BY`، **ایندکس اولیه خلوت (Sparse Primary Index با گرانول‌های ۸۱۹۲ ردیفی)**، شرط `PARTITION BY`، **ایندکس‌های پرش داده (Data Skipping Indexes)** و **کدک‌های فشرده‌سازی** را بهینه طراحی کنید.
- **Materialized Viewهای افزایشی لحظه‌ای** بسازید، **TTL و Tiered Storage** را تنظیم کنید، بهترین روش‌های ورود دسته‌ای و `async_insert` را اجرا کرده و از هزینه‌های پنهان `FINAL` و `ALTER UPDATE` اجتناب کنید.
- کوئری‌ها را به‌صورت سیستماتیک با `EXPLAIN`، `system.query_log` و `system.parts` پروفایل کنید.

### پیش‌نیازها
- آشنایی با پردازش جریانی و Sinkهای لحظه‌ای از [فصل ۰۱۰](../010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_Persian.md).

---

## ۲. مفاهیم بنیادی و سازوکار داخلی

### ۲.۱ ذخیره‌سازی ستونی، اجرای برداری و SIMD
دیتابیس‌های OLTP سطرمحور تمام ستون‌های یک ردیف را کنار هم روی دیسک ذخیره می‌کنند؛ این روش برای `SELECT * WHERE id = 42` عالی است اما برای `AVG(cpu_temp) WHERE ts >= now() - INTERVAL 7 DAY` فاجعه‌بار است چون مجبور است تمام ستون‌های غیرمرتبط را نیز بخواند.
**ClickHouse** هر ستون را در فایل فشرده مجزای خود (`.bin`) به همراه فایل نشانگر (`.mrk2`) ذخیره می‌کند:
- **هرس I/O (I/O Pruning):** کوئری‌ها فقط ستون‌های مورد نیاز را می‌خوانند.
- **فشرده‌سازی بسیار بالا:** داده‌های هم‌نوع کنار هم ۵ تا ۲۰ برابر بهتر از صفحات سطری فشرده می‌شوند.
- **اجرای برداری و SIMD:** به‌جای حلقه سطربه‌سطر، ClickHouse روی آرایه‌های پیوسته ستونی (بلاک‌های چندهزارتایی) با استفاده از ثبات‌های **SIMD** پردازنده (`AVX2` / `AVX-512`) کار می‌کند و کارایی کش L1/L2 را به حداکثر می‌رساند.

### ۲.۲ خانواده موتورهای MergeTree

| موتور (Engine) | هدف اصلی و رفتار Merge پس‌زمینه | کاربرد متداول عملیاتی |
| :--- | :--- | :--- |
| **`MergeTree`** | موتور پایه LSM-مانند الحاقی؛ پارت‌های درج‌شده را با `ORDER BY` مرتب و در پس‌زمینه ادغام می‌کند. | تله‌متری خام، لاگ‌ها و کلیک‌استریم تغییرناپذیر. |
| **`ReplacingMergeTree([ver])`** | ردیف‌های دارای کلید `ORDER BY` یکسان را حین Merge پس‌زمینه حذف تکراری می‌کند (نگهداری بیشترین `ver`). | آینه CDC از Postgres/MySQL و جداول وضعیت موجودیت‌ها. |
| **`SummingMergeTree`** | ستون‌های عددی غیرکلیدی ردیف‌های هم‌کلید را هنگام Merge با هم جمع می‌کند. | تجمیع‌های ساده شمارنده و درآمد. |
| **`AggregatingMergeTree`** | وضعیت‌های میانی `AggregateFunction(...)` مانند `uniqState` و `avgState` را ادغام می‌کند. | جدول مقصد Materialized View برای تجمیع‌های لحظه‌ای. |
| **`CollapsingMergeTree(sign)`** | جفت ردیف‌های هم‌کلید با علامت مخالف (`+1` و `-1`) را خنثی می‌کند. | به‌روزرسانی‌های حسابداری پرترافیک بدون Mutation. |
| **`Replicated*MergeTree`** | پارت‌ها را با ClickHouse Keeper (Raft) یا ZooKeeper بین گره‌ها تکرار می‌کند (HA + حذف تکراری درج). | **الزامی** در تمام کلاسترهای Production. |
| **`Distributed`** | جدول پروکسی منطقی که کوئری‌ها (Scatter-Gather) و نوشتن‌ها را روی شاردها پخش می‌کند. | مقیاس‌پذیری افقی چندشاردی. |

### ۲.۳ ایندکس اولیه خلوت، کلید `ORDER BY` و `PARTITION BY`
برخلاف ایندکس‌های B-Tree که به تک‌تک ردیف‌ها اشاره دارند، ClickHouse یک **Sparse Primary Index** بسیار کم‌حجم (`primary.idx`) تماماً در RAM نگه می‌دارد که به ازای هر **گرانول (Granule)** (پیش‌فرض `index_granularity = 8192` ردیف) تنها **۱ ورودی** دارد:

```text
Part Directory on Disk (Sorted by ORDER BY: (tenant_id, device_id, event_ts)):
  primary.idx (in RAM):  [Granule 0: (t1, d01, 10:00)] -> [Granule 1: (t1, d09, 10:05)] -> ...
                             |                               |
  data.mrk2 (offsets):   byte offset in .bin             byte offset in .bin
                             |                               |
  cpu_temp.bin (disk):   [Compressed Block: 8192 values] [Compressed Block: 8192 values]
```

- **قانون طلایی `ORDER BY`:** ستون‌ها را از **کمترین تنوع (Low Cardinality) به بیشترین تنوع (High Cardinality)** بچینید، فیلترهای پرتکرار تساوی (`=`) را در ابتدا قرار دهید و ستون زمان (`event_ts`) را در **انتها** بگذارید (مثلاً `ORDER BY (tenant_id, region, device_id, event_ts)`). قرار دادن `event_ts` در ابتدا هرس ایندکس برای جستجوی یک دستگاه خاص را نابود می‌کند!
- **قانون `PARTITION BY`:** پارتیشن‌بندی ابزاری برای **چرخه عمر داده و حذف/TTL** است، نه ترفند سرعت‌بخشی کوئری. پارتیشن‌ها را درشت تعریف کنید (مثلاً `toYYYYMM(event_ts)`). داشتن `10–100` پارتیشن فعال ایده‌آل است؛ پارتیشن‌بندی روی `device_id` یا دقیقه باعث انفجار پارت‌ها و خطای `Too many parts (300)` می‌شود!

### ۲.۴ ایندکس‌های پرش داده (Data Skipping Indexes) و کدک‌های فشرده‌سازی
- **Data Skipping Indexes:** متادیتای ثانویه در سطح گرانول که پس از ایندکس اولیه ارزیابی می‌شوند:
  - `minmax`: ذخیره کمینه/بیشینه در هر N گرانول (عالی برای زمان‌های ثانویه و آستانه‌های عددی).
  - `set(max_rows)`: ثبت مقادیر یکتا در هر بلاک (مناسب ستون‌های کم‌تنوع خارج از `ORDER BY`).
  - `bloom_filter(0.01)` / `ngrambf_v1`: بررسی سریع عضویت برای UUIDها، Trace ID یا جستجوی زیررشته.
- **کدک‌های فشرده‌سازی:**
  - `LZ4` *(پیش‌فرض)*: سریع‌ترین بازگشایی، فشرده‌سازی متوسط.
  - `ZSTD(1..3)`: حجم دیسک بسیار کمتر با سربار CPU معقول (ایده‌آل برای داده‌های Warm/Cold).
  - `Delta` / `DoubleDelta` + `ZSTD`: عالی برای زمان‌های یکنواخت افزایشی (`DateTime64`).
  - `Gorilla` + `ZSTD`: کدگذاری XOR تفاضلی برای داده‌های اعشاری سنسورها (`Float64`) با تغییرات تدریجی.
  - `T64` + `ZSTD`: کدگذاری بیتی برای اعداد صحیح کران‌دار.
  - `LowCardinality(String)`: کدگذاری دیکشنری برای رشته‌های دارای کمتر از ۱۰۰ هزار مقدار یکتا (مانند `region`) با کاهش چشمگیر RAM و دیسک.

### ۲.۵ Materialized Views، TTL، بهترین روش‌های درج و هزینه `FINAL` / Mutations
- **Materialized Views (تریگر افزایشی):** در ClickHouse یک Materialized View بازسازی زمان‌بندی‌شده نیست، بلکه یک **تریگر روی `INSERT`** است که فقط روی بلاک تازه واردشده تجمیع جزئی انجام می‌دهد و وضعیت میانی را به‌صورت لحظه‌ای در جدول `AggregatingMergeTree` می‌نویسد.
- **TTL و Tiered Storage:** با تعریف `TTL event_ts + INTERVAL 14 DAY TO VOLUME 'warm_s3', event_ts + INTERVAL 365 DAY DELETE` پارت‌های قدیمی خودکار از NVMe به S3 منتقل و پس از انقضا به‌صورت کامل حذف می‌شوند.
- **بهترین روش‌های ورود داده:** هرگز در هر درخواست یک ردیف `INSERT` نکنید! دسته‌های **۱۰٬۰۰۰ تا ۱۰۰٬۰۰۰+ ردیفی** ارسال کنید (۱ تا ۵ درج در ثانیه برای هر جدول). اگر سرویس‌های بالادستی مجبور به ارسال‌های کوچک هستند، `async_insert = 1` و `wait_for_async_insert = 1` را فعال کنید تا ClickHouse سمت سرور دسته‌بندی کند.
- **محدودیت Kafka Table Engine:** موتور داخلی `ENGINE = Kafka` برای سناریوهای ساده مناسب است اما پردازش حالت‌دار، مدیریت خطای دقیق DLQ و انعطاف Flink را ندارد؛ در مقیاس Production مسیر **Kafka -> Flink / Vector / Kafka Connect -> ClickHouse** برتر است.
- **هزینه `FINAL` و Mutation (`ALTER TABLE UPDATE/DELETE`):** چون حذف تکراری `ReplacingMergeTree` ناهمگام است، `FINAL` ادغام را در زمان کوئری تحمیل می‌کند (مصرف CPU/RAM بیشتر). دستورات `ALTER UPDATE/DELETE` کل پارت‌ها را روی دیسک بازنویسی می‌کنند؛ از طراحی الحاقی یا `ReplacingMergeTree` استفاده کنید.

---

## ۳. پیکربندی‌های محیط عملیاتی و مثال‌های کد

### ۳.۱ جدول تله‌متری عملیاتی با کدک‌ها، Skipping Index و TTL لایه‌ای
```sql
CREATE TABLE analytics.device_telemetry_raw (
    tenant_id       LowCardinality(String),
    region          LowCardinality(String),
    device_id       String CODEC(ZSTD(1)),
    event_id        UUID,
    event_ts        DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    cpu_temp_c      Float64 CODEC(Gorilla, ZSTD(1)),
    battery_pct     Float32 CODEC(Gorilla, ZSTD(1)),
    status_code     UInt16 CODEC(T64, ZSTD(1)),
    INDEX idx_event_id event_id TYPE bloom_filter(0.01) GRANULARITY 4,
    INDEX idx_cpu_temp cpu_temp_c TYPE minmax GRANULARITY 4
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_ts)
ORDER BY (tenant_id, region, device_id, event_ts)
TTL toDateTime(event_ts) + INTERVAL 14 DAY TO VOLUME 's3_warm',
    toDateTime(event_ts) + INTERVAL 180 DAY DELETE
SETTINGS index_granularity = 8192;
```

### ۳.۲ ساخت Materialized View افزایشی لحظه‌ای (`AggregatingMergeTree`)
```sql
-- 1. Target rollup table storing binary aggregate states
CREATE TABLE analytics.device_telemetry_1m_agg (
    tenant_id       LowCardinality(String),
    device_id       String,
    minute_ts       DateTime('UTC'),
    event_count     AggregateFunction(count, UInt64),
    avg_cpu_temp    AggregateFunction(avg, Float64),
    p95_cpu_temp    AggregateFunction(quantile(0.95), Float64)
)
ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(minute_ts)
ORDER BY (tenant_id, device_id, minute_ts);

-- 2. Materialized View acting as an INSERT trigger on the raw table
CREATE MATERIALIZED VIEW analytics.mv_device_telemetry_1m
TO analytics.device_telemetry_1m_agg AS
SELECT
    tenant_id,
    device_id,
    toStartOfMinute(event_ts) AS minute_ts,
    countState(toUInt64(1)) AS event_count,
    avgState(cpu_temp_c) AS avg_cpu_temp,
    quantileState(0.95)(cpu_temp_c) AS p95_cpu_temp
FROM analytics.device_telemetry_raw
GROUP BY tenant_id, device_id, minute_ts;

-- 3. Query using -Merge combinators (milliseconds even over billions of raw events)
SELECT
    device_id,
    minute_ts,
    countMerge(event_count) AS events,
    round(avgMerge(avg_cpu_temp), 2) AS avg_temp,
    round(quantileMerge(0.95)(p95_cpu_temp), 2) AS p95_temp
FROM analytics.device_telemetry_1m_agg
WHERE tenant_id = 'acme' AND minute_ts >= now() - INTERVAL 1 HOUR
GROUP BY device_id, minute_ts
ORDER BY minute_ts DESC;
```

### ۳.۳ پروفایلینگ کوئری و پایش سلامت پارت‌ها
```sql
-- Inspect primary index & skipping index granule pruning before execution
EXPLAIN indexes = 1
SELECT count(), avg(cpu_temp_c)
FROM analytics.device_telemetry_raw
WHERE tenant_id = 'acme' AND device_id = 'dev-0042'
  AND event_ts >= now() - INTERVAL 24 HOUR;

-- Audit slowest queries, memory usage, and read rows from system.query_log
SELECT
    query_duration_ms,
    read_rows,
    formatReadableSize(read_bytes) AS read_size,
    formatReadableSize(memory_usage) AS mem,
    substring(query, 1, 100) AS query_snippet
FROM system.query_log
WHERE type = 'QueryFinish' AND event_time >= now() - INTERVAL 1 HOUR
ORDER BY query_duration_ms DESC
LIMIT 10;

-- Check active part counts per partition to detect over-partitioning early
SELECT partition, count() AS active_parts, sum(rows) AS total_rows,
       formatReadableSize(sum(bytes_on_disk)) AS disk_size
FROM system.parts
WHERE database = 'analytics' AND table = 'device_telemetry_raw' AND active = 1
GROUP BY partition
ORDER BY active_parts DESC;
```

---

## ۴. اشتباهات رایج و دام‌های عملیاتی

1. **درج تک‌ردیفی و بروز خطای `Too many parts`:** ارسال ۵۰۰ درخواست `INSERT` تک‌ردیفی در ثانیه، ۵۰۰ پارت کوچک ایجاد می‌کند و صف Merge پس‌زمینه را اشباع کرده و نوشتن را مسدود می‌کند. همیشه دسته‌ای درج کنید یا `async_insert=1` را فعال سازید.
2. **قرار دادن ستون پرتنوع `event_ts` در ابتدای `ORDER BY`:** نوشتن `ORDER BY (event_ts, device_id)` باعث اسکن کل بازه زمانی هنگام جستجوی یک `device_id` خاص می‌شود. همیشه با ستون‌های ابعادی کم‌تنوع و فیلتر تساوی شروع کنید.
3. **انتظار حذف تکراری همگام از `ReplacingMergeTree`:** ردیف‌های تکراری تا اجرای Merge پس‌زمینه قابل مشاهده‌اند، مگر اینکه از `FINAL` یا تجمیع `argMax(col, version)` استفاده کنید.
4. **پارتیشن‌بندی بیش از حد (`PARTITION BY device_id` یا ساعتی):** هزاران پارت ریز می‌سازد، متادیتای ClickHouse Keeper را سنگین کرده و کوئری‌های بین‌پارتیشنی را کند می‌کند.
5. **استفاده از `ALTER TABLE UPDATE/DELETE` شبیه PostgreSQL:** Mutationها بازنویسی سنگین و ناهمگام کل پارت‌ها روی دیسک هستند و برای به‌روزرسانی‌های مکرر OLTP طراحی نشده‌اند.

---

## ۵. تمرین عملی

### محک‌زنی ذخیره‌سازی ستونی OLAP در برابر سطری OLTP و بررسی هرس گرانول
1. اسکریپت محک‌زنی ستونی در برابر سطری در [005_columnar_olap_vs_row_oltp.py](../examples/005_columnar_olap_vs_row_oltp.py) را اجرا کنید تا سرعت اسکن، حجم I/O و نسبت فشرده‌سازی را مقایسه کنید:
   ```bash
   python ../examples/005_columnar_olap_vs_row_oltp.py
   ```
2. اسکریپت راه‌اندازی اسکیمای ClickHouse در [001_init_telemetry.sql](../lab/clickhouse/001_init_telemetry.sql) را بررسی و روی کانتینر محلی ClickHouse اجرا کنید.
3. **معیارهای پذیرش:**
   - دستور `EXPLAIN indexes = 1` را یک‌بار با فیلتر روی ستون ابتدایی `ORDER BY` و یک‌بار با فیلتر صرفاً روی ستون انتهایی اجرا کرده و نسبت **گرانول‌های انتخاب‌شده به کل گرانول‌ها** را مقایسه کنید.
   - حجم دیسک (`system.columns`) یک ستون `Float64` را با کدک پیش‌فرض `LZ4` در برابر `CODEC(Gorilla, ZSTD(1))` اندازه‌گیری کنید.
   - تایید کنید با درج یک دسته ۵۰٬۰۰۰ ردیفی در جدول خام، جدول `AggregatingMergeTree` به‌طور خودکار از طریق Materialized View پر می‌شود بدون اجرای هیچ Job خارجی.

---

## ۶. مراجع مستندات رسمی

- ClickHouse MergeTree Engine Family: https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/mergetree
- Understanding Primary Keys & Sparse Indexes: https://clickhouse.com/docs/en/optimize/sparse-primary-indexes
- Data Skipping Indexes & Compression Codecs: https://clickhouse.com/docs/en/optimize/skipping-indexes
- Incremental Materialized Views Guide: https://clickhouse.com/docs/en/materialized-view/incremental-materialized-view
- ClickHouse Asynchronous Inserts & Batching Best Practices: https://clickhouse.com/docs/en/optimize/asynchronous-inserts

---

> **فصل قبلی:** [فصل ۰۱۰ — Apache Flink و پردازش جریانی](../010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_Persian.md) | **فصل بعدی:** [فصل ۰۱۲ — PostgreSQL و SQL Server در پلتفرم‌های داده](../012_PostgreSQL_and_SQL_Server_in_Data_Platforms/012_PostgreSQL_and_SQL_Server_in_Data_Platforms_Persian.md)

</div>
