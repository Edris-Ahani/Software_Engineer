<div dir="rtl">

# فصل ۰۲۰: طراحی سیستم ارشد، استانداردهای معماری و مصاحبه‌های تخصصی

[English](./020_Senior_System_Design_Standards_and_Interviews_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. طرح معماری ۱: پلتفرم تله‌متری و هشداردهی بلادرنگ با حجم بالا (100k EPS)

### نیازمندی‌ها
* **مقیاس:** `100,000 events/sec` پایدار و `300,000 EPS` در اوج ترافیک از هزاران سرور چندمستاجری (Multi-tenant).
* **تأخیر (Latency):** صدور هشدار حداکثر ظرف `15 ثانیه` سرتاسری؛ پاسخ داشبوردهای تعاملی زیر `500 ms` (در صدک p95) روی داده ۹۰ روزه.
* **پایداری داده:** بدون از دست رفتن خاموش رویدادها؛ انتقال پیام‌های معیوب به صف Dead-Letter Queue (DLQ).

### نمودار معماری

```text
+-------------+    Protobuf/gRPC    +-------------------+    Kafka Protocol   +----------------------------+
| Edge Agents | ------------------> | Ingestion Gateway | ------------------> | Kafka / Redpanda Cluster   |
| (10k hosts) |                     | (Go/Rust/Python)  |  Schema Registry    | topic: telemetry.raw (48p) |
+-------------+                     +-------------------+  (BACKWARD compat)  | topic: telemetry.dlq       |
                                                                              +-------------+--------------+
                                                                                            |
                                                        +-----------------------------------+------------------------+
                                                        v                                                            v
                                        +-------------------------------+                            +---------------------------+
                                        | Apache Flink (Stateful)       |                            | ClickHouse (Hot Tier)     |
                                        | - 1m / 5m Tumbling Rollups    | -- Batch Insert (2s) ----> | - metrics_raw (30d TTL)   |
                                        | - Threshold/Anomaly Detection |                            | - metrics_1m  (365d TTL)  |
                                        +---------------+---------------+                            +-------------+-------------+
                                                        |                                                        |
                                                        v                                                        v
                                        +-------------------------------+                            +---------------------------+
                                        | Kafka: alerts.fired           |                            | Grafana / BI Dashboards   |
                                        | -> Alertmanager / PagerDuty   |                            | + Prometheus (Pipeline    |
                                        +-------------------------------+                            |   Health & Lag Metrics)   |
                                                                                                     +---------------------------+
```

### انتخاب اسکیما و تصمیمات معماری
* **قالب شبکه:** Protobuf با سازگاری `BACKWARD` در Schema Registry (حجم حدود ۳ برابر کمتر از JSON و نوع‌دهی عددی سخت‌گیرانه).
* **کلید پارتیشن Kafka:** ترکیب `(tenant_id, service_name)` برای جلوگیری از کجی بار؛ برای مستاجرهای بسیار بزرگ (Mega-tenant)، افزودن Salt (`tenant_id + hash(host_id) % N`) و انجام تجمیع دو مرحله‌ای در Flink.
* **اسکیما ClickHouse:** تفکیک جدول `metrics_raw` (نگهداری ۳۰ روزه، `ORDER BY (tenant_id, service_name, host_id, event_ts)`) و جدول `metrics_1m_rollup` (`AggregatingMergeTree` با `quantilesState` و `sumState`، نگهداری ۳۶۵ روزه).

### مصالحه‌ها (Tradeoffs) و سناریوهای خرابی
* **مصالحه (Rollup در Flink در برابر Materialized View در ClickHouse):** محاسبه هشدارها و پنجره‌های پیچیده در Flink فشار CPU را از ClickHouse برمی‌دارد و هشداردهی زیر ۱۵ ثانیه می‌دهد؛ در مقابل، MVهای ClickHouse برای تجمیع‌های جمع‌پذیر ساده، پیچیدگی عملیاتی کمتری دارند.
* **سناریوی خرابی — کندی ClickHouse Sink:** فشار معکوس Flink به منبع Kafka منتقل می‌شود؛ نگهداری ۷ روزه Kafka ساعت‌ها قطعی مقصد را جذب می‌کند. هشدار روی شیب `kafka_consumergroup_lag` پیش از انقضای Retention فعال می‌شود.
* **سناریوی خرابی — انفجار کاردینالیتی در متریک‌ها:** هرگز شناسه‌های بی‌کران (`request_id`، `user_id`) را در Labelهای Prometheus نگذارید؛ ویژگی‌های پرکاردینالیتی در ClickHouse ذخیره می‌شوند و Prometheus صرفاً برای متریک‌های عملیاتی کراندار است.

---

## ۲. طرح معماری ۲: انتقال CDC از OLTP به تحلیل بلادرنگ و لیک‌هاوس Iceberg

### نیازمندی‌ها
* استخراج تغییرات سطح سطر (`INSERT`/`UPDATE`/`DELETE`) از **PostgreSQL** و **SQL Server** بدون کاهش عملکرد تراکنش‌های OLTP.
* پوشش همزمان **داشبوردهای عملیاتی زیرثانیه‌ای** (۳۰ روز اخیر در ClickHouse) و **تحلیل تاریخی/یادگیری ماشین چندساله** (Apache Iceberg روی S3/ADLS).

### نمودار معماری

```text
+--------------------+     WAL / Change Tracking     +-------------------+     Avro + Schema Reg     +------------------+
| PostgreSQL Primary | -- (Read Replica / Slot) ---> | Debezium Connect  | ------------------------> | Kafka CDC Topics |
| SQL Server OLTP    | -- (CDC Capture Tables) ----> | (Kafka Connect)   |  key = primary_key        | db.orders (24p)  |
+--------------------+                               +-------------------+                           +--------+---------+
                                                                                                              |
                                                                                                              v
                                                                                                 +-------------------------+
                                                                                                 | Apache Flink            |
                                                                                                 | - Out-of-order Dedup    |
                                                                                                 | - Dim Lookup Enrichment |
                                                                                                 | - PII Hashing/Masking   |
                                                                                                 +-----+-------------+-----+
                                                                                                       |             |
                                                                      +--------------------------------+             +-------------------------------+
                                                                      v                                                                              v
                                                      +-------------------------------+                                              +-------------------------------+
                                                      | ClickHouse (Hot OLAP, 30d)    |                                              | Apache Iceberg (Cold, 7 yrs)  |
                                                      | ReplacingMergeTree(ver, isDel)|                                              | Parquet + Zstd on S3/ADLS     |
                                                      | Sub-second operational BI     |                                              | Scheduled Compaction & GC     |
                                                      +-------------------------------+                                              +-------------------------------+
```

### انتخاب اسکیما و تصمیمات معماری
* **موتور CDC در ClickHouse:** استفاده از `ReplicatedReplacingMergeTree(updated_at_ms, is_deleted)` که `is_deleted = 1` نمایانگر حذف (Tombstone) است. کوئری‌گیری با `FINAL` یا View مبتنی بر `argMax` روی بازه‌های زمانی محدود، آخرین وضعیت دقیق هر سطر را نمایش می‌دهد.
* **استراتژی Iceberg:** نوشتن با حالت **Merge-on-Read (MoR)** برای تأخیر پایین در جریان داده، و اجرای زمان‌بندی‌شده شغل‌های **Compaction** (`rewrite_data_files`، `expire_snapshots`) برای حذف فایل‌های کوچک و حفظ سرعت Trino/DuckDB.

### مصالحه‌ها و سناریوهای خرابی
* **سناریوی خرابی — تورم WAL در PostgreSQL:** توقف طولانی Debezium باعث می‌شود Logical Replication Slot مانع پاک‌سازی WAL شده و دیسک سرور Primary را پر کند. **راهکار:** تنظیم `max_slot_wal_keep_size` در Postgres، پایش `pg_replication_slots` و طراحی فرآیند بازسازی خودکار اسنپ‌شات (Debezium Incremental Snapshots).
* **سناریوی خرابی — تغییر اسکیما در OLTP:** اجرای `ALTER TABLE` برای حذف یا تغییر نام ستون می‌تواند Flink SQL یا Iceberg را بشکند. **راهکار:** اعمال CI Schema Linting، قراردادهای داده (Data Contracts) و بررسی سازگاری Schema Registry پیش از اجرای Migration توسط DBA.

---

## ۳. طرح معماری ۳: خط لوله اندازه‌گیری مصرف و صورتحساب چندمستاجری (Metering & Billing)

### نیازمندی‌ها
* **دقت مالی:** هر فراخوانی API یا ثانیه محاسباتی قابل صورتحساب باید **دقیقاً یک‌بار (Exactly-Once)** شمارش شود (نه شارژ مضاعف و نه از دست رفتن درآمد).
* **داده‌های دیررس (Late-Arriving Data):** گیت‌وی‌های لبه ممکن است بافر آفلاین خود را تا `24 ساعت` دیرتر ارسال کنند.
* **ممیزی‌پذیری (Auditability):** تیم مالی باید بتواند هر ردیف فاکتور را تا رویدادهای خام ردیابی کرده و تطبیق روزانه (Reconciliation) اجرا کند.

### نمودار معماری

```text
+------------------+    event_id (UUIDv7)    +-------------------+    Exact-Once     +----------------------------+
| API Gateways /   | ----------------------> | Kafka             | ----------------> | Flink Stateful Metering    |
| Usage Emitters   |  idempotency_key        | usage.raw (36p)   |  2PC / Transact   | - RocksDB Dedup (48h TTL)  |
+------------------+                         +-------------------+                   | - Watermark + 15m Allowed  |
                                                                                     |   Lateness                 |
                                                                                     +------+--------------+------+
                                                                                            |              |
                                                                                On-Time     |              | Late (>15m, <=30d)
                                                                                Hourly Rollup              | Side Output
                                                                                            v              v
                                                                              +-------------------+   +-----------------------+
                                                                              | Billing Ledger DB |   | Late Adjustments      |
                                                                              | (Postgres/Iceberg)|   | Queue -> Credit/Debit |
                                                                              | Immutable Ledger  |   | Adjustment Entries    |
                                                                              +---------+---------+   +-----------+-----------+
                                                                                        |                         |
                                                                                        +------------+------------+
                                                                                                     v
                                                                                      +-----------------------------+
                                                                                      | Daily Reconciliation Job    |
                                                                                      | Raw Archive vs Ledger Sum   |
                                                                                      | Diff > 0.01% => P1 Alert    |
                                                                                      +-----------------------------+
```

### تضمین‌های صحت و اسکیما
* **دقیقاً یک‌بار سرتاسری (End-to-End Exactly-Once):**
  ۱. تولیدکننده‌ها شناسه قطعی `event_id` (UUIDv7 یا `hash(tenant_id, request_id, timestamp)`) می‌سازند.
  ۲. Flink وضعیت حذف تکراری را در RocksDB (با TTL `48h`) نگه می‌دارد و همزمان **درج/به‌روزرسانی Idempotent** با کلید `(tenant_id, billing_hour, metric_type, adjustment_seq)` روی **دفتر کل تغییرناپذیر (Immutable Double-Entry Ledger)** انجام می‌دهد.
* **مدیریت داده دیررس:** هرگز یک دوره مالی بسته‌شده را به‌صورت خاموش ویرایش نکنید. رویدادهایی که پس از بسته شدن دوره می‌رسند، یک **ردیف تعدیل بستانکار/بدهکار (Adjustment Entry)** در چرخه باز بعدی با اشاره به `reference_period` ثبت می‌کنند.
* **تطبیق خودکار (Reconciliation):** یک شغل دسته‌ای مستقل، آرشیو خام Parquet/Iceberg را مستقیم از S3 خوانده و با مجموع دفتر کل Billing مقایسه می‌کند. هر اختلافی بیش از `0.01%` صدور خودکار فاکتور را متوقف می‌کند (Circuit Breaker).

---

## ۴. استانداردهای معماری و رهبری فنی مهندس ارشد

### ۴.۱ نگارش ADR (Architecture Decision Record) مؤثر
پیش از انتخاب دیتابیس جدید، موتور جریان یا الگوی اسکیما، یک سند ۱ تا ۲ صفحه‌ای ADR در Git ثبت کنید:

```markdown
# ADR-014: Adopt Apache Iceberg over Raw Hive Parquet for Cold Analytics Tier
- **Status:** Accepted | **Date:** 2026-03-10 | **Owners:** Data Platform Team
- **Context:** Daily GDPR deletions and schema evolution on 80 TB raw Parquet require full partition rewrites.
- **Decision:** Standardize on Apache Iceberg v2 tables on S3 with Nessie/Glue catalog and daily compaction.
- **Consequences:**
  - (+) ACID commits, time-travel queries, hidden partitioning, row-level deletes.
  - (-) Requires scheduled compaction & snapshot expiration jobs; operational overhead of metadata catalog.
- **Rejected Alternatives:** Delta Lake (weaker multi-engine Trino/ClickHouse support in our stack at decision time).
```

### ۴.۲ قراردادهای داده (Data Contracts)
قرارداد داده توافقی نسخه‌بندی‌شده و قابل بررسی در CI بین تولیدکننده داده (تیم Backend) و مصرف‌کنندگان داده (تیم‌های Data/ML) است:

```yaml
# data-contract-orders-v2.yaml
contract: orders.created
version: 2.1.0
owner: checkout-backend@company.com
schema_registry_subject: orders.created-value
compatibility: BACKWARD_TRANSITIVE
sla:
  freshness_p99_seconds: 30
  completeness_min_pct: 99.95
  availability: 99.9%
quality_rules:
  - column: order_id
    rule: not_null_and_unique_within_24h
  - column: total_amount_cents
    rule: ">= 0"
  - column: currency
    rule: "in ['USD', 'EUR', 'GBP']"
breaking_change_policy:
  deprecation_window_days: 60
  notification_channel: "#data-contracts-announcements"
```

### ۴.۳ چک‌لیست بازبینی کد و SQL در سطح ارشد
* **صحت و تکرارپذیری (Idempotency):** اگر این شغل دوبار روی یک تاریخ یا Offset اجرا شود، آیا سطر تکراری می‌سازد یا تجمیع را خراب می‌کند؟
* **حافظه و پیچیدگی:** آیا تمام Iteratorهای پایتون کراندار هستند؟ آیا SQL از ضرب دکارتی ناخواسته، `SELECT *` یا شرط‌های غیرقابل‌ایندکس (`WHERE YEAR(created_at) = 2026`) اجتناب کرده است؟
* **مشاهده‌پذیری (Observability):** آیا Lag، توان عملیاتی، نرخ خطا و نرخ DLQ به‌عنوان متریک Prometheus با Labelهای کراندار خروجی داده می‌شوند؟
* **شکست ایمن (Graceful Failure):** آیا Retryها محدود و با Backoff نمایی هستند؟ آیا رکوردهای خراب به جای قفل کردن کل مصرف‌کننده (Poison Pill) به DLQ می‌روند؟

### ۴.۴ همکاری بین‌تیمی
* **با تیم Backend:** طراحی مشترک اسکیما پیش از انتشار قابلیت؛ ترویج الگوی Outbox یا جداول CDC تمیز به جای خوانش مستقیم از جداول داخلی و ناپایدار.
* **با DBAها:** توافق روی هدایت خوانش به Replica، محدودیت ایمنی `max_slot_wal_keep_size`، پوشش ایندکس برای استخراج افزایشی و هماهنگی پیش از تغییرات DDL.
* **با تیم Infrastructure / SRE:** تعریف `PodDisruptionBudget` در Kubernetes، قوانین Anti-Affinity برای رپلیکاهای Kafka/ClickHouse، تضمین IOPS دیسک و مرز روشن مسئولیت On-Call.

### ۴.۵ چک‌لیست آمادگی تولید (Production Readiness Review — PRR)
۱. **تأیید ظرفیت:** تست بار ۳ برابری در Staging انجام و حاشیه دیسک و پارتیشن مستند شده است.
۲. **برنامه Backfill / Replay تست‌شده:** دستورالعمل بازپخش ۷ روزه از Kafka یا ۹۰ روزه از Iceberg بدون ایجاد داده تکراری آزموده شده است.
۳. **پایش و هشداردهی فعال:** داشبورد Grafana و هشدارهای مبتنی بر نشانه (متصل به Runbook) آماده است.
۴. **امنیت و PII:** رمزنگاری در انتقال (TLS) و ذخیره‌سازی، اصل حداقل دسترسی (RBAC/IAM) و ماسک‌کردن PII پیش از OLAP.
۵. **بازیابی بحران (DR):** بازیابی Checkpoint/Savepoint و بازیابی رپلیکای ClickHouse مطابق RPO/RTO آزموده شده است.

---

## ۵. ۱۶ پرسش کلیدی مصاحبه مهندس ارشد داده و چارچوب پاسخ معماری

۱. **Python — حافظه و همزمانی:** *چگونه فایل ۵۰ گیگابایتی JSONL را در کانتینری با ۲ گیگابایت رم پردازش می‌کنید؟*
   * **چارچوب پاسخ:** خوانش خط‌به‌خط با جنراتور (`yield`)، پارس با `orjson`، دسته‌بندی در تکه‌های Arrow/Polars (مثلاً ۵۰ هزار سطر)، نوشتن مستقیم Row Groupهای Parquet با Zstd روی S3، و کنترل حافظه با فلاش صریح و `tracemalloc`.
۲. **SQL — حذف تکراری و آخرین وضعیت:** *چگونه جدول Append-Only رویدادها را Deduplicate می‌کنید تا آخرین وضعیت هر `order_id` بماند؟*
   * **چارچوب پاسخ:** استفاده از `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, ingestion_seq DESC) = 1` با معیار قطعی رفع تساوی؛ توضیح علت ناکافی بودن `DISTINCT` در ستون‌های متغیر و مکانیزم `ReplacingMergeTree` / `argMax` در ClickHouse.
۳. **Kafka — ترتیب در برابر موازی‌سازی:** *چگونه ترتیب رویدادهای هر مشتری را حفظ می‌کنید و همزمان به 100k EPS می‌رسید؟*
   * **چارچوب پاسخ:** پارتیشن‌بندی با کلید `customer_id` (ترتیب دقیق درون هر پارتیشن تضمین می‌شود). مهار Hot Key با Sub-sharding و تجمیع مجدد پایین‌دستی در صورت عدم نیاز به ترتیب سراسری سخت.
۴. **Kafka — معناشناسی تحویل:** *تفاوت At-Least-Once و Exactly-Once در Kafka چیست؟*
   * **چارچوب پاسخ:** `enable.idempotence=true` و `acks=all` تکرار ناشی از Retry را در بروکر حذف می‌کند؛ تراکنش Kafka (`isolation.level=read_committed`) برای Kafka-to-Kafka تضمین EOS می‌دهد؛ برای مقصدهای خارجی ترکیب At-Least-Once با **Upsert تکرارپذیر (Idempotent)** یا 2PC لازم است.
۵. **Kafka — جهش Consumer Lag:** *Lag مصرف‌کننده به‌صورت خطی بالا می‌رود؛ چگونه عیب‌یابی می‌کنید؟*
   * **چارچوب پاسخ:** ابتدا بررسی تأخیر و Backpressure مقصد ← بررسی کجی پارتیشن (آیا یک پارتیشن خاص عقب مانده؟) ← بررسی طوفان Rebalance (تجاوز از `max.poll.interval.ms`) ← بررسی GC/CPU ← مقیاس‌دهی مصرف‌کننده تا سقف تعداد پارتیشن.
۶. **Flink — Event Time و Watermark:** *Flink چگونه رویدادهای نامنظم زمانی (Out-of-order) را مدیریت می‌کند؟*
   * **چارچوب پاسخ:** تخصیص Timestamp رویداد + Watermark با تأخیر کراندار (`forBoundedOutOfOrderness`)، مدیریت داده دیررس با `allowedLateness` و `sideOutputLateData`، و تنظیم `withIdleness` تا پارتیشن‌های بیکار Kafka مانع پیشرفت Watermark سراسری نشوند.
۷. **Flink — تفاوت Checkpoint، Savepoint و State Backend:** *چه زمانی RocksDB و چه زمانی HashMapStateBackend انتخاب می‌کنید؟*
   * **چارچوب پاسخ:** HashMap برای وضعیت کوچک در Heap با کمترین تأخیر؛ RocksDB برای وضعیت چند گیگابایتی/ترابایتی روی NVMe با Incremental Checkpoint. Checkpoint خودکار برای تحمل خطاست؛ Savepoint اسنپ‌شات دستی و قابل حمل برای ارتقای کد یا تغییر Parallelism است.
۸. **ClickHouse — تفاوت `ORDER BY` و `PARTITION BY`:** *چرا نباید جدول ClickHouse را بر اساس `user_id` یا `event_hour` پارتیشن‌بندی کرد؟*
   * **چارچوب پاسخ:** هر پارتیشن پوشه‌ها و Partهای فیزیکی مجزا می‌سازد؛ پارتیشن زیاد خطای `Too many parts` ایجاد می‌کند. `PARTITION BY` درشت‌دانه (ماه/روز) صرفاً برای مدیریت چرخه عمر (TTL) است و هرس کوئری بر عهده `ORDER BY` (ایندکس اولیه پراکنده روی گرانول‌های ۸۱۹۲ سطری) است.
۹. **ClickHouse — ویرایش و حذف سطر:** *چرا `ALTER TABLE UPDATE/DELETE` در ClickHouse ضدالگو است؟*
   * **چارچوب پاسخ:** Mutationها کل Data Partها را به‌صورت غیرهمگام بازنویسی می‌کنند و I/O سنگینی می‌سازند. الگوی بهتر Append-Only با `ReplacingMergeTree` (نسخه + `is_deleted`)، `CollapsingMergeTree` یا Lightweight Deletes (`DELETE FROM`) برای حذف‌های نادر قانونی است.
۱۰. **CDC — حفاظت از OLTP:** *چگونه تغییرات لحظه‌ای PostgreSQL را بدون آسیب به تراکنش‌های تولیدی استخراج می‌کنید؟*
    * **چارچوب پاسخ:** تکثیر منطقی (WAL) از طریق Debezium، ترجیحاً از Read Replica (نسخه PG 16+) یا Primary با سقف ایمنی `max_slot_wal_keep_size`، اسنپ‌شات افزایشی با Watermark و اجتناب از قفل‌های طولانی `SELECT`.
۱۱. **تکامل اسکیما — تغییرات شکننده:** *تیم Backend می‌خواهد ستون `amount` از نوع `float` را به `amount_cents` از نوع `int64` تغییر دهد؛ چگونه بدون قطعی اجرا می‌کنید؟*
    * **چارچوب پاسخ:** الگوی Expand-and-Contract: (۱) افزودن فیلد اختیاری `amount_cents` با سازگاری BACKWARD، (۲) نوشتن همزمان هر دو فیلد (Dual-Write)، (۳) مهاجرت تمام مصرف‌کنندگان و Backfill، (۴) حذف `amount` پس از دوره اعلام انقضا در نسخه/تاپیک جدید.
۱۲. **لیک‌هاوس — مشکل فایل‌های کوچک (Small Files):** *نوشتن جریانی هر ۳۰ ثانیه روی Iceberg/Parquet باعث کندی شدید کوئری‌ها شده است؛ علت و راهکار چیست؟*
    * **چارچوب پاسخ:** هزاران فایل ریز باعث سربار شدید LIST/GET روی S3 و برنامه‌ریزی متادیتا می‌شود. راهکار: افزایش فاصله Commit در Flink (۲ تا ۵ دقیقه)، مرتب‌سازی حین نوشتن بر اساس کلید پارتیشن، و اجرای زمان‌بندی‌شده `rewrite_data_files` برای رسیدن به فایل‌های `128–512 MB`.
۱۳. **سیستم‌های توزیع‌شده — Backpressure و Circuit Breaker:** *چگونه مانع می‌شوید قطعی انبار داده پایین‌دستی باعث کرش سرویس‌های بالادستی شود؟*
    * **چارچوب پاسخ:** جداسازی با بافر پایدار Kafka، هدایت پیام‌های معیوب به DLQ، Retry محدود با Jitter، و فعال‌سازی Circuit Breaker و هشدار پیش از اتمام زمان نگهداری Kafka.
۱۴. **Kubernetes — بارهای Stateful و مقیاس‌دهی خودکار:** *چرا مقیاس‌دهی مصرف‌کننده‌های Kafka صرفاً بر اساس CPU اشتباه است؟*
    * **چارچوب پاسخ:** مصرف‌کننده‌ها معمولاً I/O-bound هستند (منتظر شبکه یا دیتابیس مقصد)، بنابراین CPU پایین می‌ماند در حالی که Lag منفجر می‌شود. باید با **KEDA** بر اساس Consumer Lag (تا سقف تعداد پارتیشن) مقیاس داد و با `terminationGracePeriodSeconds` فلاش و Commit امن را تضمین کرد.
۱۵. **مشاهده‌پذیری — Prometheus و Grafana:** *۵ شاخص اصلی (SLI) داشبورد مدیریتی پلتفرم داده چیست؟*
    * **چارچوب پاسخ:** (۱) تأخیر تازگی داده سرتاسری (p95/p99)، (۲) Lag مصرف‌کننده بر حسب ثانیه (نه صرفاً تعداد Offset)، (۳) نسبت خطا و DLQ، (۴) درصد انحراف کامل‌بودن/تطبیق، (۵) اشباع منابع (نسبت Backpressure در Flink، تعداد Partهای فعال ClickHouse، درصد پرشدگی دیسک بروکر).
۱۶. **کیفیت داده — فساد خاموش (Silent Corruption):** *چگونه باگی را کشف می‌کنید که در آن تولیدکننده به جای درآمد واقعی عدد `0` می‌فرستد در حالی که اسکیما کاملاً معتبر است؟*
    * **چارچوب پاسخ:** اعتبارسنجی اسکیما فقط ساختار را می‌سنجد. باید پایش آماری و قواعد کسب‌وکار (نرخ Null، جهش مقادیر صفر، انحراف توزیع / z-score نسبت به میانگین متحرک ۷ روزه، تطبیق شمارش سطرها) و الگوی **Write-Audit-Publish (WAP)** روی شاخه‌های Iceberg پیش از انتشار داده پیاده‌سازی کرد.

---

## ۶. مستندات رسمی و مراجع

* [کتابچه SRE گوگل — بازبینی آمادگی تولید و پایش](https://sre.google/workbook/table-of-contents/)
* [معماری Debezium و اسنپ‌شات‌های افزایشی](https://debezium.io/documentation/reference/stable/architecture.html)
* [نگهداری جداول و Compaction در Apache Iceberg](https://iceberg.apache.org/docs/latest/maintenance/)
* [مستندات مقیاس‌دهنده Kafka در KEDA](https://keda.sh/docs/latest/scalers/apache-kafka/)

---

**ناوبری:** [← فصل ۰۱۹: بهینه‌سازی عملکرد و برنامه‌ریزی ظرفیت](../019_Performance_Optimization_and_Capacity_Planning/019_Performance_Optimization_and_Capacity_Planning_Persian.md) | [فصل ۰۲۱: تمرین‌ها و مطالعات موردی →](../021_Exercises_and_Case_Studies/021_Exercises_and_Case_Studies_Persian.md)

</div>
