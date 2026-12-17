<div dir="rtl">

# فصل ۰۱۵: معماری‌های Data Lakehouse

> **ناوبری:** [English Version (نسخه انگلیسی)](./015_Data_Lakehouse_Architectures_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرای آزمایشگاه](../RUNNING_Persian.md)

---

## اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل، شما قادر خواهید بود:
- سیر تکامل معماری از **انبار داده (Data Warehouse)** و **دریاچه داده (Data Lake)** به **لیک‌هاوس باز (Open Data Lakehouse)** را تحلیل کرده و تشخیص دهید چه زمانی Lakehouse جایگزین یا مکمل موتورهای OLAP است.
- ساختار ذخیره‌سازی شیءگرا (Amazon S3، Azure ADLS Gen2، MinIO) را با رعایت تغییرناپذیری، سازگاری قوی (Strong Consistency) و توزیع ترافیک پیشوندها (Prefix Throughput) طراحی کنید.
- معماری درونی **Apache Parquet** (شامل Row Groupها، Column Chunkها، صفحه‌های داده/دیکشنری و آمارهای Min/Max) را برای حداکثرسازی **Projection Pushdown** و **Predicate Pushdown** کالبدشکافی کنید.
- فرمت‌های جدول باز **Apache Iceberg**، **Delta Lake** و **Apache Hudi** را از نظر درخت متادیتا، تراکنش‌های ACID با کنترل هم‌زمانی خوش‌بینانه، تکامل اسکیما و پارتیشن‌بندی پنهان مقایسه نمایید.
- عملیات نگهداری پروداکشن Lakehouse شامل **Compaction** (حل مشکل فایل‌های کوچک)، **مرتب‌سازی/Z-Order**، **انقضای Snapshot** و **پاک‌سازی فایل‌های یتیم (Orphan Files)** را پیاده‌سازی کنید.
- یک **معماری ترکیبی داغ/سرد (Hybrid Hot/Cold)** شامل **ClickHouse** (سرویس‌دهی زیرثانیه‌ای با هم‌زمانی بالا) و **Apache Iceberg Lakehouse** (تحلیل تاریخی در مقیاس پتابایت و آموزش ML) طراحی نمایید.

### پیش‌نیازها
- آشنایی با ذخیره‌سازی ستونی (فصل ۰۱۱)، بارهای کاری تله‌متری و سری زمانی (فصل ۰۱۳) و دروازه‌های کیفیت داده (فصل ۰۱۴).

---

## مفاهیم کلیدی و سازوکارهای درونی

### ۱. تکامل معماری: انبار داده -> دریاچه داده -> لیک‌هاوس
- **نسل اول — انبار داده (Data Warehouse):** تراکنش‌های ACID قوی، عملکرد عالی SQL و حاکمیت داده، اما گره‌خوردگی محاسبه و ذخیره، فرمت‌های انحصاری، هزینه بالا و ناتوانی در پشتیبانی از داده‌های غیرساختاریافته و یادگیری ماشین.
- **نسل دوم — دریاچه داده (Data Lake روی HDFS/S3 + Hive):** ذخیره‌سازی ارزان و جدا از محاسبه با فرمت‌های باز (Parquet/ORC)، اما بدون تراکنش ACID، بدون اعمال اسکیما، ناتوان در به‌روزرسانی/حذف سطری (GDPR) و مستعد تبدیل شدن به «باتلاق داده» با اسکن‌های کند `LIST`.
- **نسل سوم — لیک‌هاوس باز (Open Data Lakehouse):** یک **لایه متادیتای تراکنشی** (Iceberg، Delta، Hudi) مستقیماً روی فایل‌های تغییرناپذیر Parquet در Object Storage ارزان اضافه می‌کند و تضمین ACID، سفر در زمان (Time Travel) و تعامل چندموتوره (Spark، Flink، Trino، DuckDB، ClickHouse) را بدون قفل شدن به فروشنده (Vendor Lock-in) ارائه می‌دهد.

### ۲. بنیان ذخیره‌سازی شیءگرا (S3 / ADLS Gen2 / MinIO)
مخازن Object Storage **فایل‌سیستم POSIX نیستند**؛ درک رفتار فیزیکی آن‌ها مانع گلوگاه‌های سنگین پروداکشن می‌شود:
- **تغییرناپذیری (Immutability):** اشیاء در محل ویرایش نمی‌شوند؛ تغییر یک سطر نیازمند بازنویسی فایل (Copy-on-Write) یا نوشتن فایل حذفی جداگانه (Merge-on-Read) است.
- **مدل سازگاری:** Amazon S3 مدرن (از دسامبر ۲۰۲۰)، GCS و ADLS Gen2 **سازگاری قوی خواندن-پس-از-نوشتن (Strong Read-After-Write)** برای `PUT`، `DELETE` و `LIST` ارائه می‌دهند، اما عملیات اتمیک Compare-and-Swap (CAS) متفاوت است؛ بنابراین فرمت‌های جدول برای سریال‌سازی ایمن تراکنش‌های هم‌زمان به **سرویس کاتالوگ** (Iceberg REST/Glue/Nessie) یا `PUT` شرطی (`If-None-Match`) تکیه می‌کنند.
- **محدودیت نرخ درخواست پیشوندها (Prefix Throughput):** سرویس S3 به ازای هر پیشوند پارتیشن‌شده تا **۳٬۵۰۰ عملیات نوشتن** و **۵٬۵۰۰ عملیات خواندن در ثانیه** مقیاس می‌یابد. از مسیرهای ترتیبی سبک Hive (`s3://bucket/events/dt=2026-03-14/...`) در نوشتن موازی سنگین پرهیز کنید؛ تنظیم `write.object-storage.enabled=true` در Iceberg یک هش تصادفی قطعی به ابتدای مسیر فایل اضافه می‌کند تا IOPS به‌طور یکنواخت میان شاردهای ذخیره‌سازی پخش شود.

### ۳. ساختار درونی Apache Parquet
فایل Parquet خودتوصیف‌گر و سلسله‌مراتبی است تا موتورهای برداری کمترین بایت ممکن را از شبکه بخوانند:

```text
+-------------------------------------------------------------------------+
| Parquet File (Target size: 128 MB - 512 MB)                             |
|  +-------------------------------------------------------------------+  |
|  | Row Group 0 (e.g., 128 MB uncompressed / 500k - 1M rows)          |  |
|  |  +-----------------------------+  +----------------------------+  |  |
|  |  | Column Chunk: event_time    |  | Column Chunk: tenant_id    |  |  |
|  |  |  [Dict Page] [Data Page 1..]|  |  [Dict Page] [Data Page ..]|  |  |
|  |  +-----------------------------+  +----------------------------+  |  |
|  +-------------------------------------------------------------------+  |
|  | Row Group 1 ...                                                   |  |
|  +-------------------------------------------------------------------+  |
|  | File Footer: Schema + Row Group Offsets + Column Min/Max/NullCnt  |  |
|  |              + Bloom Filters (optional) + Magic Bytes "PAR1"      |  |
|  +-------------------------------------------------------------------+  |
+-------------------------------------------------------------------------+
```

- **Projection Pushdown:** موتور ابتدا **File Footer** را با ۱ یا ۲ درخواست Range `GET` می‌خواند، آفست بایتی ستون‌ها را استخراج می‌کند و **تنها ستون‌های ذکرشده در `SELECT` و `WHERE`** را از دیسک/S3 واکشی می‌نماید.
- **Predicate Pushdown (پرش از Row Group و Page):** موتور شرط‌های کوئری (`WHERE event_time >= '2026-03-14'`) را با آمارهای `min/max` هر Row Group (و در صورت وجود Column Index یا Bloom Filter) مقایسه کرده و بلوک‌های غیرمرتبط را بدون خواندن هیچ بایتی نادیده می‌گیرد.
- **کدگذاری Dictionary و RLE:** رشته‌های پرتکرار با کاردینالیتی پایین (`region`، `service_name`) به کدهای عددی کوچک نگاشت شده و با Run-Length Encoding فشرده می‌شوند؛ این کار هم حجم دیسک را کاهش می‌دهد و هم فیلتر کردن مستقیم روی کدهای دیکشنری را ممکن می‌سازد.

### ۴. فرمت‌های جدول باز: Apache Iceberg در برابر Delta Lake و Apache Hudi
هر سه فرمت تراکنش ACID روی Object Storage را با کنترل هم‌زمانی خوش‌بینانه (OCC) و Snapshotهای تغییرناپذیر پیاده‌سازی می‌کنند، اما معماری متادیتای آن‌ها تفاوت‌های کلیدی دارد:

```text
Apache Iceberg Metadata Hierarchy (O(1) Catalog Pointer -> Tree Pruning):

[ Iceberg Catalog ] --atomic swap--> [ metadata.json (v42) ]
                                            |
                                            v
                                  [ snap-42-manifest-list.avro ]  (partition min/max bounds)
                                      /                    \
                                     v                      v
                       [ manifest-A.avro ]            [ manifest-B.avro ] (file-level col stats)
                        /              \                       |
                       v                v                      v
               data-001.parquet  data-002.parquet       data-003.parquet
```

| ویژگی | Apache Iceberg | Delta Lake (3.x / UniForm) | Apache Hudi |
| :--- | :--- | :--- | :--- |
| **معماری متادیتا** | درخت سلسله‌مراتبی: `metadata.json` -> Manifest List -> Manifestها (Avro) | لاگ ترتیبی `_delta_log/*.json` + چک‌پوینت‌های دوره‌ای Parquet | لاگ تایم‌لاین (`.hoodie/`) + جدول متادیتای داخلی |
| **پارتیشن‌بندی پنهان** | **بومی** (تبدیل‌هایی مانند `days(ts)` و `bucket(16, id)` جدا از کوئری کاربر) | Liquid Clustering (جایگزین پارتیشن‌های خشک Hive) | مسیر پارتیشن + ایندکس در سطح رکورد |
| **تکامل اسکیما و پارتیشن** | تکامل کامل درجا با Field ID تغییرناپذیر (بدون بازنویسی داده) | حالت Column Mapping (`id`/`name`) + Liquid Clustering | تکامل اسکیما مبتنی بر Avro |
| **حالت‌های Update / Delete** | Copy-on-Write (CoW) و Merge-on-Read (Position/Equality Deletes) | CoW و Deletion Vectors (بیت‌مپ‌های سبک) | CoW و MoR (لاگ‌های دلتای Avro + Compaction ناهمگام) |
| **بی‌طرفی چندموتوره** | **استاندارد صنعت** (Spark، Flink، Trino، Snowflake، BigQuery، ClickHouse) | قوی‌ترین در Databricks/Spark؛ UniForm متادیتای Iceberg خروجی می‌دهد | قدرتمند در AWS EMR و Upsertهای جریانی CDC |

### ۵. سفر در زمان، تکامل اسکیما و عملیات نگهداری (Maintenance)
- **سفر در زمان (Time Travel) و ممیزی:** هر Commit یک **Snapshot ID** تغییرناپذیر ایجاد می‌کند. مهندسان می‌توانند دیتاست آموزش ML را دقیقاً بازتولید کنند یا از یک `DELETE` اشتباه با `FOR SYSTEM_TIME AS OF` یا بازگشت فوری اشاره‌گر (`rollback_to_snapshot`) بازیابی شوند.
- **پارتیشن‌بندی پنهان (Hidden Partitioning):** در Hive قدیمی، اگر کاربر ستون پارتیشن `dt` را صراحتاً در `WHERE` نمی‌آورد، کل جدول اسکن می‌شد. Iceberg محدوده پارتیشن‌ها را خودکار از `WHERE event_time >= ...` استخراج می‌کند و اجازه می‌دهد پارتیشن‌بندی از `days(event_time)` به `hours(event_time)` تغییر کند بدون آنکه داده‌های قدیمی بازنویسی شوند.
- **جاب‌های حیاتی نگهداری (هرگز اختیاری نیستند!):**
  1. **ادغام فایل‌ها (Compaction / `rewrite_data_files`):** مصرف‌کنندگان جریانی (Flink / Kafka Connect) ساعتی هزاران فایل ۱ تا ۵ مگابایتی تولید می‌کنند (**مشکل Small Files**) که برنامه‌ریزی کوئری و تاخیر S3 را نابود می‌کند. Compaction زمان‌بندی‌شده فایل‌ها را به **۱۲۸ تا ۵۱۲ مگابایت** ادغام کرده و مرتب‌سازی یا **Z-Order** را روی ستون‌های فیلتر پرتکرار (`tenant_id, event_time`) اعمال می‌کند.
  2. **انقضای Snapshot (`expire_snapshots`):** ارجاع به Snapshotهای قدیمی‌تر از دوره نگهداری (مثلاً ۷ روز) را حذف می‌کند تا هزینه ذخیره‌سازی بی‌نهایت رشد نکند.
  3. **حذف فایل‌های یتیم (`remove_orphan_files`):** فایل‌های Parquet بدون ارجاع باقی‌مانده از تسک‌های کرش‌شده Spark/Flink را پاک می‌کند (همیشه `older_than` را حداقل ۳ روز تنظیم کنید تا نویسندگان فعال آسیب نبینند!).

### ۶. معماری ترکیبی: ClickHouse (داغ) + Iceberg Lakehouse (سرد/تاریخی/ML)
هیچ موتور واحدی برای همه SLAها بهینه نیست. پلتفرم‌های بالغ یک **لایه سرویس‌دهی داغ** را با یک **لیک‌هاوس باز سرد** ترکیب می‌کنند:

```text
                       +--> [ ClickHouse Cluster (Hot Tier: 7-30d NVMe) ]
                       |      Sub-second p99 (< 150ms), 1000+ QPS dashboards,
[ Kafka / Redpanda ] --+      real-time rollups & customer-facing analytics
                       |
                       +--> [ Flink / Spark Streaming ] --> [ Apache Iceberg on S3/ADLS ]
                                                              (Cold Tier: 5+ Years, PB scale)
                                                               |---> Trino / DuckDB (Ad-hoc BI)
                                                               |---> PyTorch / Ray (ML Training)
                                                               +---> ClickHouse Iceberg Engine
                                                                     (Federated cold drill-down)
```

---

## مثال‌ها و پیکربندی‌های پروداکشن

### ۱. ساخت جدول Iceberg با پارتیشن‌بندی پنهان و ترتیب نوشتن (Spark SQL)
```sql
-- Production Apache Iceberg v2 table with hidden partitioning and write sorting
CREATE TABLE catalog_prod.analytics.telemetry_events (
    event_id       STRING NOT NULL,
    tenant_id      STRING NOT NULL,
    service_name   STRING NOT NULL,
    event_time     TIMESTAMP NOT NULL,
    metric_name    STRING NOT NULL,
    metric_value   DOUBLE,
    status_code    INT
)
USING iceberg
PARTITIONED BY (days(event_time), bucket(16, tenant_id))
TBLPROPERTIES (
    'format-version' = '2',
    'write.format.default' = 'parquet',
    'write.parquet.compression-codec' = 'zstd',
    'write.target-file-size-bytes' = '268435456',        -- 256 MB target file size
    'write.object-storage.enabled' = 'true',             -- Random hash prefixes for S3 IOPS
    'write.delete.mode' = 'merge-on-read',
    'write.update.mode' = 'merge-on-read',
    'history.expire.max-snapshot-age-ms' = '604800000'   -- 7 days time-travel retention
);

-- Enforce global write sort order for optimal Parquet Row Group min/max pruning
ALTER TABLE catalog_prod.analytics.telemetry_events
WRITE ORDERED BY tenant_id ASC, service_name ASC, event_time ASC;
```

### ۲. رویه‌های زمان‌بندی‌شده نگهداری جدول (Iceberg + Spark SQL)
```sql
-- 1. Compact small files and Z-Order cluster the last 24 hours of ingested data
CALL catalog_prod.system.rewrite_data_files(
    table => 'analytics.telemetry_events',
    strategy => 'sort',
    sort_order => 'zorder(tenant_id, service_name)',
    options => map(
        'target-file-size-bytes', '268435456',
        'min-input-files', '5',
        'max-concurrent-file-group-rewrites', '10'
    ),
    where => 'event_time >= current_timestamp() - INTERVAL 1 DAY'
);

-- 2. Rewrite fragmented manifests to speed up query planning
CALL catalog_prod.system.rewrite_manifests('analytics.telemetry_events');

-- 3. Expire snapshots older than 7 days while retaining at least the last 5 snapshots
CALL catalog_prod.system.expire_snapshots(
    table => 'analytics.telemetry_events',
    older_than => TIMESTAMP '2026-03-07 00:00:00',
    retain_last => 5
);

-- 4. Remove unreferenced orphan files older than 3 days (safe margin for active writers)
CALL catalog_prod.system.remove_orphan_files(
    table => 'analytics.telemetry_events',
    older_than => TIMESTAMP '2026-03-11 00:00:00'
);
```

### ۳. سفر در زمان و کوئری فدرال داده سرد از ClickHouse
```sql
-- Audit historical state before a bad backfill (Spark / Trino SQL)
SELECT COUNT(*), SUM(metric_value)
FROM catalog_prod.analytics.telemetry_events
TIMESTAMP AS OF '2026-03-13 23:00:00';

-- Roll back catalog pointer instantly without rewriting Parquet data
CALL catalog_prod.system.rollback_to_snapshot(
    table => 'analytics.telemetry_events',
    snapshot_id => 847291048291047219
);

-- Query cold Iceberg history directly from ClickHouse for hybrid drill-down
SELECT
    service_name,
    toStartOfDay(event_time) AS day,
    avg(metric_value) AS avg_latency_ms
FROM icebergS3(
    'https://s3.eu-central-1.amazonaws.com/corp-lakehouse/analytics/telemetry_events/',
    'ACCESS_KEY',
    'SECRET_KEY'
)
WHERE event_time >= now() - INTERVAL 180 DAY
GROUP BY service_name, day;
```

---

## اشتباهات رایج و تله‌های عملیاتی

1. **غفلت از Compaction روی جداول جریانی Iceberg/Delta:** ثبت ۱ Commit در دقیقه از Flink ماهانه بیش از ۴۳٬۲۰۰ فایل ریز در هر پارتیشن می‌سازد و زمان Query Planning را از خود اجرا طولانی‌تر می‌کند. همواره پایپ‌لاین‌های جریانی را با Compaction خودکار جفت کنید.
2. **اجرای `remove_orphan_files` با بازه `older_than` کوتاه:** تنظیم `older_than => now() - INTERVAL 1 HOUR` می‌تواند فایل‌های Parquet هنوز Commitنشده یک جاب طولانی Spark/Flink را حذف کرده و جدول را خراب کند. حاشیه امن را حداقل **۷۲ ساعت** قرار دهید.
3. **منقضی نکردن Snapshotها:** نگهداری بی‌نهایت Snapshot مانع حذف فیزیکی فایل‌های قدیمی Parquet (از جمله داده‌های حذف‌شده GDPR) شده و قبض S3 و ریسک انطباق قانونی را به‌شدت افزایش می‌دهد.
4. **پارتیشن‌بندی بیش از حد روی ستون‌های با کاردینالیتی بالا:** پارتیشن‌بندی جدول Iceberg بر اساس `user_id` یا `device_id` میلیون‌ها پارتیشن ریز ایجاد کرده و کارایی Row Groupهای Parquet را نابود می‌کند. پارتیشن‌ها را درشت (۱۰۰ مگابایت تا ۱۰ گیگابایت) نگه دارید و از `bucket(N, col)` و مرتب‌سازی Z-Order استفاده کنید.
5. **استفاده از Lakehouse برای داشبوردهای زیر ۱۰۰ میلی‌ثانیه با ۵۰۰ QPS:** تاخیر اولیه Object Storage (حدود ۳۰ تا ۱۰۰ میلی‌ثانیه در هر `GET`) آن را برای APIهای پرترافیک لحظه‌ای نامناسب می‌کند. لایه داغ را به ClickHouse بسپارید.
6. **حذف مستقیم فایل‌ها روی S3 خارج از کاتالوگ:** اجرای `aws s3 rm` روی پوشه‌های جدول اشاره‌گرهای متادیتا را شکسته و خطای `FileNotFoundException` در تمام خوانندگان ایجاد می‌کند. تغییرات را منحصراً از طریق APIهای فرمت جدول اعمال کنید.

---

## تمرین عملی

### هدف
بنچمارک تاثیر هرس Row Groupهای Parquet و عملیات Compaction در Lakehouse با استفاده از PySpark یا DuckDB روی MinIO یا فایل‌سیستم محلی.

### مراحل انجام
1. تعداد ۵۰۰٬۰۰۰ سطر داده تله‌متری مصنوعی در بازه ۱۰ روز و برای ۵۰ مشتری تولید کرده و در دو چیدمان ذخیره کنید:
   - **چیدمان A (فایل‌های کوچک / نامرتب):** ۲۰۰ فایل کوچک نامرتب Parquet (هر کدام حدود ۲٬۵۰۰ سطر).
   - **چیدمان B (ادغام‌شده و مرتب):** ۴ فایل مرتب‌شده بر اساس `(tenant_id, event_time)` با `row_group_size = 100_000` و فشرده‌سازی `ZSTD`.
2. Footer فایل‌های Parquet را با `pyarrow.parquet.ParquetFile(path).metadata` بررسی کرده و حجم فایل، تعداد Row Group و بازه‌های `min/max` ستون‌های `tenant_id` و `event_time` را مقایسه نمایید.
3. یک کوئری تحلیلی گزینشی (`WHERE tenant_id = 'tenant_012' AND event_time BETWEEN ...`) را روی هر دو چیدمان با DuckDB (`EXPLAIN ANALYZE`) یا Spark SQL اجرا کرده و زمان اجرا و تعداد Row Groupهای اسکن‌شده در برابر ردشده را ثبت کنید.
4. جریان نگهداری جدول Iceberg را شبیه‌سازی (یا به‌صورت Spark SQL DAG پیاده‌سازی) کنید تا فایل‌ها به ۲۵۶ مگابایت ادغام شوند، Snapshotهای قدیمی‌تر از ۷ روز منقضی شوند و فایل‌های یتیم قدیمی‌تر از ۳ روز پاک‌سازی گردند.

### معیارهای پذیرش
- چیدمان B حداقل **۳ تا ۱۰ برابر سریع‌تر** از چیدمان A کوئری گزینشی را اجرا کند.
- بررسی Footer تایید کند که در چیدمان B **بیش از ۸۰٪ Row Groupها** از طریق `min/max` Predicate Pushdown رد شده‌اند (در مقایسه با کمتر از ۱۰٪ در چیدمان A).
- حجم فشرده کل چیدمان B (مرتب‌شده با `ZSTD`) به دلیل کارایی بالاتر کدگذاری Dictionary و RLE به‌طور محسوسی کوچک‌تر از چیدمان A باشد.

---

## منابع و مستندات رسمی
- [Apache Iceberg Specification & Table Maintenance](https://iceberg.apache.org/docs/latest/maintenance/)
- [Apache Parquet File Format Specification](https://parquet.apache.org/docs/file-format/)
- [Delta Lake Protocol & Liquid Clustering](https://docs.delta.io/latest/delta-clustering.html)
- [Apache Hudi Architecture & Table Types](https://hudi.apache.org/docs/table_types/)
- [Amazon S3 Best Practices & Request Rate Performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
- [ClickHouse Apache Iceberg Table Engine](https://clickhouse.com/docs/en/engines/table-engines/integrations/iceberg)

---

> **فصل قبلی:** [فصل ۰۱۴: کیفیت، قابلیت اطمینان و حاکمیت داده](../014_Data_Quality_Reliability_and_Governance/014_Data_Quality_Reliability_and_Governance_Persian.md) | **فصل بعدی:** [فصل ۰۱۶: داکر، کوبرنتیس و CI/CD برای پلتفرم‌های داده](../016_Docker_Kubernetes_and_CICD_for_Data/016_Docker_Kubernetes_and_CICD_for_Data_Persian.md)

</div>
