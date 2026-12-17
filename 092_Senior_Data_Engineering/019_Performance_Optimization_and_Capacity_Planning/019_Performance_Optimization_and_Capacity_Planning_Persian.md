<div dir="rtl">

# فصل ۰۱۹: بهینه‌سازی عملکرد و برنامه‌ریزی ظرفیت (Performance Optimization & Capacity Planning)

[English](./019_Performance_Optimization_and_Capacity_Planning_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. متدولوژی سیستماتیک کشف گلوگاه (End-to-End Bottleneck Methodology)

بهینه‌سازی یک لایه از پلتفرم داده به‌صورت ایزوله اغلب صرفاً گلوگاه را به لایه پایین‌دستی منتقل می‌کند یا باعث ناپایداری آبشاری می‌شود (برای نمونه، افزایش سرعت تولیدکننده Kafka بدون تنظیم Batch کردن درج‌ها در ClickHouse باعث خطای `Too many parts` می‌شود). مهندسان ارشد داده، عملکرد را به‌عنوان یک **سیستم صف‌بندی سرتاسری (End-to-End Queuing System)** تحلیل کرده و عیب‌یابی را **از مقصد (Sink) به سمت منبع (Source)** انجام می‌دهند.

```text
+------------------+     +------------------+     +---------------------+     +----------------------+
|  OLTP / Probes   | --> |  Kafka / Redpanda| --> |  Apache Flink       | --> |  ClickHouse / Iceberg|
|  (Extractors)    |     |  (Message Bus)   |     |  (Stateful Stream)  |     |  (Analytical Store)  |
+------------------+     +------------------+     +---------------------+     +----------------------+
        |                         |                          |                            |
   Watch:                    Watch:                     Watch:                       Watch:
   - Lock wait / IOPS        - Produce latency          - Backpressure ratio         - Parts / partition
   - Extraction lag          - Under-replicated parts   - Checkpoint duration        - Merge backlog
   - CPU / RAM on ETL        - Consumer group lag       - RocksDB compaction I/O     - Query memory & I/O
                                                                    <=== Diagnose Sink-to-Source ===
```

### چارچوب تریاژ از مقصد به منبع (USE + RED)

| لایه | سیگنال اشباع منابع (USE) | سیگنال توان عملیاتی / تأخیر (RED) | علت ریشه‌ای رایج |
| :--- | :--- | :--- | :--- |
| **دیتابیس تحلیلی (ClickHouse)** | اشباع I/O دیسک، صف `MergePool`، رم بالای ۸۰٪ | جهش تأخیر Insert، خطای `Too many parts`، کندی `SELECT` | Micro-batchهای بسیار کوچک، کلید `ORDER BY` نامناسب، `GROUP BY` با کاردینالیتی بالا |
| **پردازشگر جریان (Flink)** | `isBackPressured = 1`، اشباع IOPS دیسک RocksDB، مکث‌های GC | زمان همگام‌سازی Checkpoint، افزایش Event Lag | کلیدهای داغ (Data Skew)، حافظه Managed ناکافی، فراخوانی‌های همگام به سرویس خارجی |
| **بروکر پیام (Kafka)** | پرشدگی دیسک بالای ۷۰٪، افت Page Cache، اشباع کارت شبکه | تأخیر Produce/Fetch، رشد خطی Consumer Lag | تعداد پارتیشن کم، پیام‌های فشرده‌نشده، `acks=all` بدون Batching |
| **منبع / جمع‌آوری (Python / CDC)** | رشد WAL در دیتابیس منبع، جهش CPU/RAM در پادهای ETL | افت نرخ استخراج (EPS)، افزایش نرخ Retry | کوئری‌های سطر به سطر، نبود ایندکس صفحه‌بندی، بارگذاری کل داده در حافظه |

> **قانون طلایی:** هرگز تا زمانی که فشار معکوس (Backpressure) در لایه پایین‌دستی فعال است، همزمانی بالادستی را افزایش ندهید. ابتدا کندترین مقصد را اصلاح کنید، حاشیه اطمینان (Headroom) را بسنجید و سپس بالادست را مقیاس دهید.

---

## ۲. ریاضیات عملی برنامه‌ریزی ظرفیت (مثال حل‌شده واقعی)

فرض کنید یک پلتفرم تله‌متری تولیدی (Production) با مشخصات پایه زیر طراحی می‌کنیم:

* **نرخ ورود میانگین:** `50,000 events/sec` (EPS)
* **نرخ اوج لحظه‌ای (۳ برابر):** `150,000 events/sec`
* **حجم میانگین پیام JSON خام:** `1,200 bytes` (`1.2 KB`)
* **حجم پیام سریالایزشده با Protobuf + Zstd:** `360 bytes` (نسبت فشرده‌سازی مؤثر $\approx 3.33\times$)
* **مدت نگهداری در Kafka:** `7 روز` (`604,800 ثانیه`)، با ضریب تکثیر `replication.factor = 3`
* **پنجره وضعیت‌دار (Stateful) در Flink:** تجمیع `1 ساعته` روی `2,000,000` کلید فعال
* **نگهداری داده داغ در ClickHouse:** `90 روز` رویداد خام + `365 روز` خلاصه‌سازی ۱ دقیقه‌ای (Rollups)

### ۲.۱ محاسبه پهنای باند ورود و نرخ رویداد (EPS)

```text
Average Raw Throughput  = 50,000 EPS * 1,200 B   = 60.0 MB/s  (~480 Mbps)
Peak Raw Throughput     = 150,000 EPS * 1,200 B  = 180.0 MB/s (~1.44 Gbps)

Average Wire (Protobuf+Zstd) = 50,000 * 360 B    = 18.0 MB/s  (~144 Mbps)
Peak Wire (Protobuf+Zstd)    = 150,000 * 360 B   = 54.0 MB/s  (~432 Mbps)
```

باید **ترافیک تکثیر بین بروکرها** (`RF = 3` معادل `2x` ترافیک اضافی) و **تعداد گروه‌های مصرف‌کننده مستقل** (`C` گروه، مثلاً Flink + آرشیوکننده Iceberg معادل `2` مصرف‌کننده) را نیز محاسبه کرد:

```text
Total Broker Network (Peak) = Ingress * (1 + (RF - 1) + Consumer_Groups)
                            = 54 MB/s * (1 + 2 + 2)
                            = 270 MB/s (~2.16 Gbps aggregate across brokers)
```

### ۲.۲ فرمول محاسبه فضای ذخیره‌سازی Kafka

$$\text{Storage}_{\text{total}} = R_{\text{disk}} \times T_{\text{retention}} \times RF \times (1 + O_{\text{index}}) \times \frac{1}{U_{\text{max}}}$$

که در آن:
* $R_{\text{disk}}$ = نرخ پایدار بایت فشرده بر ثانیه روی دیسک بروکر (`18.0 MB/s` میانگین؛ با ضریب اطمینان `1.25x` برای پیک‌های روزانه = `22.5 MB/s`)
* $T_{\text{retention}}$ = `7 * 86,400 = 604,800 s`
* $RF$ = `3`
* $O_{\text{index}}$ = `0.15` (۱۵٪ سربار فایل‌های `.index`، `.timeindex`، لاگ تراکنش و فایل‌سیستم)
* $U_{\text{max}}$ = `0.70` (نگه داشتن اشغال دیسک Kafka زیر ۷۰٪ برای حفظ Page Cache سیستم‌عامل و جلوگیری از توقف Segmentها)

```text
Raw Retained Data   = 22.5 MB/s * 604,800 s = 13,608,000 MB (~13.61 TB)
With Replication 3x = 13.61 TB * 3          = 40.82 TB
With 15% Overhead   = 40.82 TB * 1.15       = 46.95 TB
At 70% Max Disk     = 46.95 TB / 0.70       = 67.07 TB total cluster storage
```

در یک کلاستر با **۶ بروکر** (دیسک NVMe SSD)، هر بروکر به `67.07 / 6 ≈ 11.2 TB` نیاز دارد (تخصیص `12 TB` یا `16 TB` به ازای هر بروکر).

### ۲.۳ محاسبه تعداد پارتیشن‌های Kafka

$$P = \max\left(\left\lceil \frac{T_{\text{peak}}}{P_{\text{prod}}} \right\rceil,\; \left\lceil \frac{T_{\text{peak}}}{P_{\text{cons}}} \right\rceil,\; N_{\text{parallel}}\right)$$

* توان عملیاتی هدف در اوج $T_{\text{peak}}$ = `54 MB/s` (`150,000 EPS`)
* توان تولیدکننده در هر پارتیشن $P_{\text{prod}}$ = `10 MB/s` (مقدار ایمن با `acks=all` و Batching)
* توان مصرف‌کننده در هر پارتیشن $P_{\text{cons}}$ = `5 MB/s` (حدود `14,000 EPS` برای هر Subtask وضعیت‌دار در Flink)
* حاشیه رشد آینده (`2x` رشد ترافیک بدون نیاز به تغییر تعداد پارتیشن که ترتیب کلیدها را می‌شکند):

```text
By Producer: ceil(54 / 10) = 6 partitions
By Consumer: ceil(54 / 5)  = 11 partitions
With 2x Growth Headroom    = 24 partitions (divisible by 2, 3, 4, 6, 8, 12, 24)
```

> **قاعده سرانگشتی:** تعداد پارتیشن را اعدادی با مقسوم‌علیه‌های فراوان انتخاب کنید (`12`, `24`, `36`, `48`, `60`, `96`) تا هنگام مقیاس‌دهی مصرف‌کننده‌ها توزیع بار کاملاً متوازن باشد. تعداد کل پارتیشن‌ها در هر بروکر Kafka را زیر `4,000` (و Leaderها را زیر `1,000` تا `2,000`) نگه دارید.

### ۲.۴ تخمین موازی‌سازی Flink و حافظه/دیسک RocksDB

فرض کنید `2,000,000` کلید فعال در یک پنجره ۱ ساعته داریم و حجم هر کلید + مقدار تجمیع‌شده سریالایزشده در RocksDB برابر `256 bytes` است:

```text
Logical State Size    = 2,000,000 * 256 B  = 512 MB (0.51 GB)
RocksDB Disk Footprint (LSM Space Amplification ~2.0x + Write Buffer/WAL):
                      = 0.51 GB * 2.5      = ~1.28 GB total active state
Across Parallelism 12 = ~107 MB state per TaskManager slot
```

اگر یک پنجره ۲۴ ساعته برای حذف تکراری‌ها (Deduplication) با `100,000,000` شناسه رویداد یکتا (`64 B` برای هر شناسه) اضافه کنیم:

```text
Logical Dedup State   = 100M * 64 B        = 6.4 GB
RocksDB Disk (2.5x)   = 16.0 GB across cluster -> ~1.33 GB per slot (at P=12)
Managed Memory Target = 30%-40% of hot working set for RocksDB Block Cache + Write Buffers
                      = ~6-8 GB aggregate managed memory across TaskManagers
Checkpoint Storage    = Full State * (1 + Incremental_History_Factor)
                      = 6.4 GB * 3 (retain 3 checkpoints) = ~20 GB on S3/Blob
```

**تعیین Parallelism:**
* `150,000 EPS` در اوج تقسیم بر `12,500 EPS` به ازای هر Subtask برابر `12` Subtask است (نسبت دقیق ۲ به ۱ با `24` پارتیشن Kafka).
* تخصیص `4 TaskManager × 4 slot = 16 slot` (۲۵٪ ظرفیت یدکی برای Failover بدون جهش ناگهانی Lag).

### ۲.۵ اندازه Batch، حافظه هر کوئری و فشرده‌سازی در ClickHouse

۱. **اندازه دسته درج (Insert Batch Sizing):** موتور `MergeTree` در ClickHouse به ازای هر `INSERT` یک Data Part جدید می‌سازد. نرخ درج را **کمتر یا مساوی ۱ درج در ثانیه به ازای هر شارد و جدول** (حداقل `10,000` تا `100,000` سطر در هر Batch) نگه دارید.
   * در نرخ میانگین `50,000 EPS`، فلاش کردن هر `2 ثانیه` معادل `100,000 سطر/درج` (`0.5 inserts/sec`) است که کاملاً بهینه است.
   * فلاش کردن هر `100 سطر` باعث `500 inserts/sec` و خطای `DB::Exception: Too many parts (300)` می‌شود.

۲. **تخمین فضای ذخیره‌سازی و نسبت فشرده‌سازی:**
   * ذخیره‌سازی ستونی با `ZSTD(3)` و کدک‌های تخصصی (`Delta`، `DoubleDelta`، `Gorilla`، `T64`، `LowCardinality`) معمولاً **۵ تا ۱۲ برابر فشرده‌سازی** نسبت به JSON خام می‌دهد.
   * برای `50,000 EPS * 86,400 s/day = 4.32 میلیارد سطر در روز`:

```text
Raw JSON per Day         = 4.32B * 1,200 B = 5.18 TB/day
ClickHouse Compressed    = 5.18 TB / 8.0   = ~648 GB/day (at 8x compression)
90-Day Hot Storage       = 648 GB * 90     = 58.3 TB
With 2 Replicas (RF=2)   = 116.6 TB
Merge Headroom (1.35x)   = ~157 TB cluster storage (e.g., 8 shards * 2 replicas * 10 TB NVMe)
```

۳. **تخمین حافظه مصرفی هر کوئری:**
   * کوئری `GROUP BY high_card_key` یک Hash Table درون حافظه می‌سازد:
   * `Memory ≈ Unique_Groups_Per_Shard * (Key_Bytes + State_Bytes) * 2.0 (hash table load factor)`
   * مثال: `10,000,000` مقدار یکتای `user_id` (`UInt64`، ۸ بایت) + وضعیت `sum/count` (`16B`) روی یک شارد:
     `10M * 24 B * 2.0 = 480 MB` به ازای هر کوئری. با `20` کاربر داشبورد همزمان = `9.6 GB` رم.
   * همواره تنظیمات `max_memory_usage`، `max_bytes_before_external_group_by` و `max_memory_usage_for_all_queries` را اعمال کنید تا سیستم‌عامل فرآیند را با OOM Killer نبندد.

### اسکریپت قابل استفاده مجدد برآورد ظرفیت (Python)

```python
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class WorkloadSpec:
    avg_eps: int
    peak_multiplier: float
    raw_bytes_per_event: int
    wire_bytes_per_event: int
    kafka_retention_days: int
    kafka_rf: int
    clickhouse_retention_days: int
    clickhouse_compression_ratio: float
    clickhouse_rf: int


def estimate_capacity(spec: WorkloadSpec) -> dict[str, float | int]:
    peak_eps = int(spec.avg_eps * spec.peak_multiplier)
    avg_wire_mb_s = (spec.avg_eps * spec.wire_bytes_per_event) / 1_000_000
    peak_wire_mb_s = (peak_eps * spec.wire_bytes_per_event) / 1_000_000

    # Kafka storage with 25% daily burst buffer, 15% index overhead, 70% max disk target
    kafka_sustained_mb_s = avg_wire_mb_s * 1.25
    kafka_retained_tb = (kafka_sustained_mb_s * spec.kafka_retention_days * 86400) / 1_000_000
    kafka_total_tb = (kafka_retained_tb * spec.kafka_rf * 1.15) / 0.70

    # Partition count: assume 5 MB/s safe stateful consumer throughput per partition + 2x headroom
    raw_partitions = math.ceil((peak_wire_mb_s / 5.0) * 2.0)
    partitions = math.ceil(raw_partitions / 12) * 12

    # ClickHouse storage with 35% background merge headroom
    raw_tb_per_day = (spec.avg_eps * 86400 * spec.raw_bytes_per_event) / 1e12
    ch_compressed_tb_day = raw_tb_per_day / spec.clickhouse_compression_ratio
    ch_total_tb = ch_compressed_tb_day * spec.clickhouse_retention_days * spec.clickhouse_rf * 1.35

    return {
        "peak_eps": peak_eps,
        "peak_wire_mb_s": round(peak_wire_mb_s, 2),
        "kafka_total_tb": round(kafka_total_tb, 2),
        "recommended_partitions": partitions,
        "clickhouse_total_tb": round(ch_total_tb, 2),
    }


if __name__ == "__main__":
    result = estimate_capacity(
        WorkloadSpec(
            avg_eps=50_000,
            peak_multiplier=3.0,
            raw_bytes_per_event=1200,
            wire_bytes_per_event=360,
            kafka_retention_days=7,
            kafka_rf=3,
            clickhouse_retention_days=90,
            clickhouse_compression_ratio=8.0,
            clickhouse_rf=2,
        )
    )
    print(result)
```

---

## ۳. چک‌لیست تنظیمات بهینه‌سازی به تفکیک لایه

### ۳.۱ لایه Python و جمع‌آوری داده (Ingestion)
* رکوردها را با **جنراتورها (`yield`)** و دسته‌های با اندازه ثابت (`10,000` تا `50,000` سطر) جریان دهید؛ هرگز کل نتیجه دیتابیس را با `.fetchall()` یا فایل‌های CSV چند گیگابایتی را یکجا وارد Pandas نکنید.
* برای تبدیل‌های سنگین و تولید Parquet از **موتورهای برداری** (`Polars`، `DuckDB`، `PyArrow`) به جای حلقه‌های خالص Python استفاده کنید.
* از **سریال‌سازی باینری** (Protobuf/Avro) و در صورت اجبار به JSON از `orjson` بهره ببرید.
* استخرهای اتصال (`psycopg_pool`، `httpx.Client`) را مجدداً استفاده کرده و همزمانی را با `asyncio.Semaphore` و بازپخش نمایی همراه با Jitter کنترل کنید.

### ۳.۲ لایه Kafka / Redpanda

```properties
# Producer: High throughput + durability
acks=all
enable.idempotence=true
compression.type=zstd
linger.ms=20
batch.size=131072
buffer.memory=67108864
max.in.flight.requests.per.connection=5

# Consumer: Efficient bulk fetch & stable rebalances
fetch.min.bytes=1048576
fetch.max.wait.ms=250
max.poll.records=1000
max.poll.interval.ms=300000
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
```

* **تنظیمات سیستم‌عامل بروکر:** استفاده از XFS/ext4 روی دیسک NVMe، اختصاص بیش از ۵۰٪ رم به Linux Page Cache (حفظ JVM Heap کافکا در حد متعادل `6–8 GB`) و تنظیم `vm.swappiness=1`.

### ۳.۳ لایه Apache Flink

```yaml
# flink-conf.yaml / config.yaml essentials
state.backend.type: rocksdb
state.backend.incremental: true
state.backend.rocksdb.localdir: /mnt/nvme/flink-rocksdb
execution.checkpointing.interval: 60000
execution.checkpointing.mode: EXACTLY_ONCE
execution.checkpointing.unaligned.enabled: true
execution.checkpointing.aligned-checkpoint-timeout: 15s
taskmanager.memory.managed.fraction: 0.4
pipeline.object-reuse: true
```

* فعال‌سازی **تجمیع دو مرحله‌ای (Local KeyBy / Two-Phase Aggregation)** با `table.optimizer.agg-phase-strategy=TWO_PHASE` و `table.exec.mini-batch.enabled=true` برای مهار کجی داده (Hot Keys) پیش از Shuffle.
* همیشه **State TTL** (`StateTtlConfig`) را تعریف کنید تا رشد بی‌محدودیت کلیدها دیسک RocksDB را پر نکند.

### ۳.۴ لایه ClickHouse

```sql
CREATE TABLE telemetry.metrics_raw
(
    tenant_id LowCardinality(String),
    service_name LowCardinality(String),
    host_id String CODEC(ZSTD(3)),
    event_ts DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    cpu_pct Float32 CODEC(Gorilla, ZSTD(1)),
    latency_ms UInt32 CODEC(T64, ZSTD(1)),
    request_id UUID CODEC(ZSTD(1))
)
ENGINE = ReplicatedMergeTree('/clickhouse/tables/{shard}/metrics_raw', '{replica}')
PARTITION BY toYYYYMM(event_ts)
ORDER BY (tenant_id, service_name, event_ts)
TTL toDateTime(event_ts) + INTERVAL 90 DAY DELETE
SETTINGS index_granularity = 8192;
```

* ستون‌های فیلترشونده با کاردینالیتی پایین تا متوسط را ابتدا در `ORDER BY` و سپس زمان را قرار دهید (`tenant_id, service_name, event_ts`).
* پارتیشن‌بندی را درشت‌دانه (`toYYYYMM` یا در حجم‌های صدها گیگابایت روزانه `toYYYYMMDD`) تعریف کنید؛ هرگز بر اساس شناسه‌های با کاردینالیتی بالا پارتیشن نسازید.
* اگر تعداد زیادی تولیدکننده سبک نمی‌توانند سمت کلاینت Batch بزنند، از `async_insert = 1` و `wait_for_async_insert = 1` استفاده کنید.

### ۳.۵ لایه PostgreSQL و SQL Server (محافظت از OLTP)
* استخراج داده را از **Read Replica اختصاصی** یا از طریق CDC (تکثیر منطقی / WAL) انجام دهید؛ هرگز اسکن تحلیلی را روی سرور Primary اجرا نکنید.
* روی نقش ETL محدودیت‌های `statement_timeout` و `lock_timeout` بگذارید (`ALTER ROLE etl_reader SET statement_timeout = '30s'`).
* برای اسنپ‌شات‌های حجیم از **صفحه‌بندی مبتنی بر کلید (Keyset Pagination)** (`WHERE id > $last_id ORDER BY id LIMIT 10000`) استفاده کنید، نه `OFFSET N` که پیچیدگی $O(N)$ دارد.
* در SQL Server از `READ COMMITTED SNAPSHOT` (RCSI) یا Snapshot Isolation استفاده کنید تا بدون خوانش کثیف (`NOLOCK` در هنگام Page Split باعث تکرار یا حذف رکورد می‌شود) مانع قفل‌شدن نویسنده‌های OLTP شوید.

---

## ۴. پروفایلینگ و بنچمارک ایمن پیش از محیط تولید

هرگز عملکرد را در محیط تولید حدس نزنید. چرخه **اندازه‌گیری ← فرضیه ← تغییر تنها یک متغیر ← اندازه‌گیری مجدد** را در محیط Staging با ترافیک مصنوعی یا Shadow Traffic ناشناس‌شده اجرا کنید.

```bash
# 1. Benchmark Kafka producer throughput with realistic payload and compression
kafka-producer-perf-test.sh \
  --topic telemetry.bench \
  --num-records 5000000 \
  --record-size 360 \
  --throughput -1 \
  --producer-props bootstrap.servers=kafka-1:9092 acks=all compression.type=zstd linger.ms=20 batch.size=131072

# 2. Benchmark ClickHouse query latency and memory footprint
clickhouse-benchmark --host ch-stage-1 --concurrency 8 --iterations 50 << 'EOF'
SELECT service_name, quantile(0.99)(latency_ms)
FROM telemetry.metrics_raw
WHERE tenant_id = 'acme' AND event_ts >= now() - INTERVAL 6 HOUR
GROUP BY service_name
EOF

# 3. Profile a Python ETL worker CPU flamegraph without stopping the process
py-spy record -o profile.svg --pid 12345 --duration 30

# 4. Inspect PostgreSQL actual I/O and buffer hits
psql -c "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) SELECT id, updated_at FROM orders WHERE updated_at >= now() - interval '1 hour' ORDER BY id LIMIT 10000;"
```

### اصول ایمنی در بنچمارکینگ
۱. **تست کش سرد و گرم:** ابتدا کش‌ها را گرم کنید، اما هم حالت **Cold-Cache** (بدترین سناریو) و هم **Warm-Cache** (حالت پایدار) را گزارش دهید.
۲. **شبیه‌سازی توزیع غیرتوازن (Zipfian Skew):** کلیدهای کاملاً تصادفی یکنواخت باعث پنهان ماندن فشار معکوس کلیدهای داغ در Flink و کجی گرانول‌ها در ClickHouse می‌شوند.
۳. **تست پایداری طولانی‌مدت (Soak Test ۴ تا ۲۴ ساعته):** نشت حافظه، رشد دیسک RocksDB و انباشت صف Merge در ClickHouse در تست‌های ۵ دقیقه‌ای آشکار نمی‌شوند.

---

## ۵. دام‌های رایج و محدودیت‌ها

* **پارتیشن‌بندی بیش از حد در Kafka:** ساخت ۵۰۰ پارتیشن برای تاپیکی با نرخ `5 MB/s` باعث هدررفت File Descriptor بروکرها، افزایش زمان انتخاب Leader و کاهش کارایی Batching می‌شود.
* **نادیده گرفتن تأخیر دُم توزیع (p99/p99.9):** میانگین‌ها مکث‌های GC، توقف‌های Checkpoint و دوره‌های Merge سنگین را که SLA را می‌شکنند پنهان می‌کنند.
* **ایندکس‌گذاری افراطی در ClickHouse:** افزودن تعداد زیاد Skipping Index (`bloom_filter`، `minmax`) نوشتن را کند و دیسک را حجیم می‌کند، در حالی که یک کلید `ORDER BY` خوب بخش عمده هرس گرانول‌ها را انجام می‌دهد.
* **وضعیت بی‌محدودیت در Flink:** فراموش کردن TTL برای State حذف تکراری یا Join، شغلی سالم را به یک کرش حتمی طی روزها یا هفته‌های آینده تبدیل می‌کند.

---

## ۶. تمرین‌های خودارزیابی سریع

۱. **بازمحاسبه ظرفیت:** مدل ظرفیت را برای `200,000 EPS` میانگین، پیک `2.5x`، پیام فشرده `500 B` در Kafka، نگهداری `14 روزه` (`RF=3`) و نگهداری `180 روزه` در ClickHouse (فشرده‌سازی `6x` و `RF=2`) مجدداً محاسبه کنید.
۲. **تشخیص گلوگاه:** شغل Flink شما روی اپراتور ClickHouse Sink فشار معکوس `100%` نشان می‌دهد، Lag کافکا خطی رشد می‌کند و CPU کلیک‌هاوس در `MergePool` به `95%` رسیده است. کدام لایه را ابتدا تنظیم می‌کنید و کدام متریک دقیق اثبات می‌کند مشکل حل شده است؟

---

## ۷. مستندات رسمی و مراجع

* [مستندات عملیات و بهینه‌سازی Apache Kafka](https://kafka.apache.org/documentation/#operations)
* [تنظیم حافظه و RocksDB در Apache Flink](https://nightlies.apache.org/flink/flink-docs-stable/docs/deployment/memory/mem_setup/)
* [بهینه‌سازی عملکرد و ایندکس اولیه در ClickHouse](https://clickhouse.com/docs/en/optimize/sparse-primary-indexes)
* [راهنمای عملکرد و دستور EXPLAIN در PostgreSQL](https://www.postgresql.org/docs/current/performance-tips.html)

---

**ناوبری:** [← فصل ۰۱۸: مهندسی داده ابری (AWS و Azure)](../018_Cloud_Data_Engineering_AWS_and_Azure/018_Cloud_Data_Engineering_AWS_and_Azure_Persian.md) | [فصل ۰۲۰: طراحی سیستم ارشد، استانداردها و مصاحبه‌ها →](../020_Senior_System_Design_Standards_and_Interviews/020_Senior_System_Design_Standards_and_Interviews_Persian.md)

</div>
