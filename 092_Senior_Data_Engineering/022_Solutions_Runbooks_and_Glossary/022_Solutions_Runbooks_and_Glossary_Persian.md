<div dir="rtl">

# فصل ۰۲۲: پاسخ‌های مدل، Runbookهای عملیاتی و واژه‌نامه تخصصی

[English](./022_Solutions_Runbooks_and_Glossary_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## بخش ۱: پاسخ‌های مدل و تشریحی (تمرین‌های ۱ تا ۱۲)

<a id="solution-1"></a>
### پاسخ تمرین ۱: ETL حافظه‌کراندار در Python با قرنطینه و Checkpointing

**استدلال معماری:** خطوط را به‌صورت تنبل (Lazy) با جنراتور می‌خوانیم، در دسته‌های ثابت (`25,000` سطر) اعتبارسنجی می‌کنیم، هر دسته معتبر را مستقیم با PyArrow (`zstd`) به Parquet می‌نویسیم، خطوط خراب را فلاش می‌کنیم و فایل Checkpoint را با `os.replace` به‌صورت اتمیک جایگزین می‌کنیم.

```python
import json
import os
from pathlib import Path
from typing import Iterator
import pyarrow as pa
import pyarrow.parquet as pq


def read_from_line(path: Path, start_line: int) -> Iterator[tuple[int, str]]:
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            if line_no <= start_line:
                continue
            yield line_no, raw


def atomic_save_checkpoint(ckpt_path: Path, last_line: int, batch_idx: int) -> None:
    tmp_path = ckpt_path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps({"last_line": last_line, "batch_idx": batch_idx}))
    os.replace(tmp_path, ckpt_path)


def process_clickstream(src: Path, out_dir: Path, quarantine: Path, ckpt: Path, batch_size: int = 25_000) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    state = json.loads(ckpt.read_text()) if ckpt.exists() else {"last_line": 0, "batch_idx": 0}
    valid_rows, batch_idx, last_line = [], state["batch_idx"], state["last_line"]

    with quarantine.open("a", encoding="utf-8") as q_fh:
        for line_no, raw in read_from_line(src, state["last_line"]):
            last_line = line_no
            try:
                rec = json.loads(raw)
                if not all(k in rec for k in ("event_id", "user_id", "event_ts", "duration_ms")):
                    raise ValueError("missing_required_field")
                if int(rec["duration_ms"]) < 0:
                    raise ValueError("negative_duration_ms")
                valid_rows.append(rec)
            except Exception as exc:
                q_fh.write(json.dumps({"line": line_no, "error": str(exc), "raw": raw.strip()}) + "\n")

            if len(valid_rows) >= batch_size:
                pq.write_table(pa.Table.from_pylist(valid_rows), out_dir / f"part_{batch_idx:06d}.parquet", compression="zstd")
                q_fh.flush()
                batch_idx += 1
                atomic_save_checkpoint(ckpt, last_line, batch_idx)
                valid_rows.clear()

        if valid_rows:
            pq.write_table(pa.Table.from_pylist(valid_rows), out_dir / f"part_{batch_idx:06d}.parquet", compression="zstd")
            q_fh.flush()
            atomic_save_checkpoint(ckpt, last_line, batch_idx + 1)
```

---

<a id="solution-2"></a>
### پاسخ تمرین ۲: SQL تحلیلی — حذف تکراری، نشست‌بندی، پنجره متحرک و SCD Type 2

```sql
-- 1, 2, 3: Deduplication + 30-min Sessionization + True 7-Day Rolling Revenue (PostgreSQL 15+)
WITH deduped AS (
    SELECT
        event_id, user_id, event_type, amount_cents, event_ts, ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY ingested_at DESC, event_ts DESC
        ) AS rn
    FROM raw_events
),
clean_events AS (
    SELECT event_id, user_id, event_type, amount_cents, event_ts
    FROM deduped
    WHERE rn = 1
),
session_flags AS (
    SELECT
        *,
        CASE
            WHEN event_ts - LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts, event_id)
                 > INTERVAL '30 minutes'
              OR LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts, event_id) IS NULL
            THEN 1 ELSE 0
        END AS is_new_session
    FROM clean_events
),
sessionized AS (
    SELECT
        *,
        user_id || '-' || SUM(is_new_session) OVER (
            PARTITION BY user_id ORDER BY event_ts, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS session_id
    FROM session_flags
)
SELECT
    event_id,
    user_id,
    session_id,
    event_ts,
    amount_cents,
    SUM(amount_cents) OVER (
        PARTITION BY user_id
        ORDER BY event_ts
        RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW
    ) AS rolling_7d_revenue_cents
FROM sessionized;

-- 4: SCD Type 2 Dimension collapsing consecutive identical tiers
WITH tier_changes AS (
    SELECT
        customer_id,
        tier,
        effective_date,
        LAG(tier) OVER (PARTITION BY customer_id ORDER BY effective_date) AS prev_tier
    FROM stg_customer_tier
),
only_changes AS (
    SELECT customer_id, tier, effective_date
    FROM tier_changes
    WHERE prev_tier IS NULL OR tier <> prev_tier
)
SELECT
    customer_id,
    tier,
    effective_date AS valid_from,
    COALESCE(
        LEAD(effective_date) OVER (PARTITION BY customer_id ORDER BY effective_date),
        DATE '9999-12-31'
    ) AS valid_to,
    LEAD(effective_date) OVER (PARTITION BY customer_id ORDER BY effective_date) IS NULL AS is_current
FROM only_changes;
```

---

<a id="solution-3"></a>
### پاسخ تمرین ۳: پارتیشن‌بندی Kafka، مهار کلید داغ و تشخیص Consumer Lag

۱. **چرا افزایش پادها مشکل را حل نمی‌کند:** Kafka هر پارتیشن را در یک Consumer Group **حداکثر به یک نمونه مصرف‌کننده** تخصیص می‌دهد. با ۲۴ پارتیشن، مصرف‌کننده‌های ۲۵ تا ۴۸ بیکار می‌مانند و پارتیشن `7` همچنان به‌صورت خطی توسط یک رشته پردازش می‌شود.
۲. **کلید نمک‌زده + تجمیع دو مرحله‌ای:**
   * برای پذیرنده‌های بزرگ (نگهداری‌شده در تنظیمات پویا)، کلید را به‌صورت `f"{merchant_id}#{hash(order_id) % 8}"` بسازید تا ترتیب هر سفارش حفظ شود و همزمان بار روی ۸ پارتیشن توزیع گردد.
   * در Flink ابتدا تجمیع محلی روی کلید نمک‌زده انجام داده، پسوند `#salt` را حذف کنید و در مرحله دوم روی `merchant_id` تجمیع نهایی را ببندید.
۳. **دستورات تشخیصی CLI و PromQL:**

```bash
# Inspect exact lag per partition to expose Partition 7 skew
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group payments-processor-cg | sort -k6 -n -r

# PromQL: Top 5 lagging partitions
topk(5, sum by (topic, partition) (kafka_consumergroup_lag{group="payments-processor-cg"}))
```

---

<a id="solution-4"></a>
### پاسخ تمرین ۴: تکامل سازگار اسکیما در Schema Registry (`BACKWARD_TRANSITIVE`)

۱. **طبقه‌بندی سازگاری:**
   * افزودن `discount_cents (long)` ← **سازگار** تنها در صورت تعریف مقدار `default` (`0`) تا خوانندگان جدید بتوانند رکوردهای قدیمی v1 را بخوانند.
   * تغییر نام/نوع `amount (double)` به `amount_cents (long)` ← **شکننده (Breaking)** زیرا رکوردهای قدیمی `amount_cents` ندارند و تبدیل `double` به `long` در Avro مجاز نیست.
   * افزودن `REFUNDED` به enum ستون `status` ← **در حالت BACKWARD سازگار** است (خواننده جدید مقادیر قدیمی و جدید را می‌فهمد)، اما در **FORWARD شکننده** است مگر آنکه خوانندگان قدیمی از قبل مقدار `default` (`"UNKNOWN"`) روی enum تعریف کرده باشند.
۲. **مهاجرت Expand-and-Contract:**
   * **فاز ۱ (Expand):** ثبت v2 با حفظ `amount` و افزودن `amount_cents` (`default: null`)، `discount_cents` (`default: 0`) و `REFUNDED` (ابتدا مصرف‌کننده‌ها ارتقا می‌یابند).
   * **فاز ۲ (Dual-Write):** تولیدکننده‌ها هر دو فیلد `amount` و `amount_cents` را پر می‌کنند.
   * **فاز ۳ (Migrate & Contract):** مهاجرت تمام مصرف‌کننده‌ها به `amount_cents`، اتمام دوره منسوخ‌سازی و انتشار `orders.placed.v2` بدون `amount`.
۳. **اسکیمای معتبر Avro نسخه ۲:**

```json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "com.company.orders",
  "fields": [
    {"name": "order_id", "type": "string"},
    {"name": "amount", "type": "double", "doc": "DEPRECATED: use amount_cents"},
    {"name": "amount_cents", "type": ["null", "long"], "default": null},
    {"name": "discount_cents", "type": "long", "default": 0},
    {
      "name": "status",
      "type": {
        "type": "enum",
        "name": "OrderStatus",
        "symbols": ["UNKNOWN", "NEW", "PAID", "REFUNDED"],
        "default": "UNKNOWN"
      }
    }
  ]
}
```

---

<a id="solution-5"></a>
### پاسخ تمرین ۵: پنجره‌های زمان رویداد، Watermark و داده‌های دیررس در Flink

```java
// Event-time WatermarkStrategy tolerating 90s out-of-orderness and 60s idle partitions
WatermarkStrategy<DeviceReading> watermarkStrategy = WatermarkStrategy
    .<DeviceReading>forBoundedOutOfOrderness(Duration.ofSeconds(90))
    .withTimestampAssigner((event, ts) -> event.eventTimeMillis())
    .withIdleness(Duration.ofMinutes(1));

OutputTag<DeviceReading> lateReadingsTag = new OutputTag<DeviceReading>("late-readings") {};

SingleOutputStreamOperator<DeviceWindowAvg> windowed = env
    .fromSource(kafkaSource, watermarkStrategy, "iot-kafka-source")
    .keyBy(DeviceReading::deviceId)
    .window(TumblingEventTimeWindows.of(Duration.ofMinutes(5)))
    .allowedLateness(Duration.ofMinutes(5))
    .sideOutputLateData(lateReadingsTag)
    .aggregate(new TemperatureAvgAggregate());

// Route extremely late events (> 90s + 5m) to a dedicated audit/reprocessing sink
windowed.getSideOutput(lateReadingsTag).sinkTo(lateEventsIcebergSink);
```

* **محافظت از State و Checkpoint:** فعال‌سازی `state.backend.type: rocksdb`، `state.backend.incremental: true`، `execution.checkpointing.unaligned.enabled: true` و تنظیم `StateTtlConfig` (`15m`) برای هر وضعیت کمکی به‌ازای دستگاه تا دستگاه‌های از رده خارج‌شده دیسک را پر نکنند.

---

<a id="solution-6"></a>
### پاسخ تمرین ۶: طراحی جدول ClickHouse، Materialized View و کدک‌ها

```sql
-- 1. Raw Logs Table (30-day hot retention)
CREATE TABLE analytics.api_logs_raw
(
    tenant_id LowCardinality(String),
    endpoint_group LowCardinality(String),
    event_ts DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    status_code UInt16 CODEC(T64, ZSTD(1)),
    latency_ms UInt32 CODEC(T64, ZSTD(1)),
    request_id UUID CODEC(ZSTD(1))
)
ENGINE = ReplicatedMergeTree('/clickhouse/tables/{shard}/api_logs_raw', '{replica}')
PARTITION BY toYYYYMMDD(event_ts)
ORDER BY (tenant_id, endpoint_group, event_ts)
TTL toDateTime(event_ts) + INTERVAL 30 DAY DELETE
SETTINGS index_granularity = 8192;

-- 2. 1-Minute Rollup Target Table (365-day retention)
CREATE TABLE analytics.api_logs_1m
(
    tenant_id LowCardinality(String),
    endpoint_group LowCardinality(String),
    bucket_ts DateTime('UTC') CODEC(DoubleDelta, ZSTD(1)),
    req_count AggregateFunction(count, UInt64),
    err_5xx_count AggregateFunction(sum, UInt64),
    latency_quantiles AggregateFunction(quantilesTDigest(0.95, 0.99), UInt32)
)
ENGINE = ReplicatedAggregatingMergeTree('/clickhouse/tables/{shard}/api_logs_1m', '{replica}')
PARTITION BY toYYYYMM(bucket_ts)
ORDER BY (tenant_id, endpoint_group, bucket_ts)
TTL bucket_ts + INTERVAL 365 DAY DELETE;

-- 3. Incremental Materialized View
CREATE MATERIALIZED VIEW analytics.api_logs_1m_mv TO analytics.api_logs_1m AS
SELECT
    tenant_id,
    endpoint_group,
    toStartOfMinute(event_ts) AS bucket_ts,
    countState() AS req_count,
    sumState(toUInt64(status_code >= 500)) AS err_5xx_count,
    quantilesTDigestState(0.95, 0.99)(latency_ms) AS latency_quantiles
FROM analytics.api_logs_raw
GROUP BY tenant_id, endpoint_group, bucket_ts;

-- 4. Fast Dashboard Query over 7 Days using -Merge Combinators
SELECT
    endpoint_group,
    countMerge(req_count) AS total_requests,
    sumMerge(err_5xx_count) AS server_errors,
    quantilesTDigestMerge(0.95, 0.99)(latency_quantiles) AS p95_p99_ms
FROM analytics.api_logs_1m
WHERE tenant_id = 'acme'
  AND bucket_ts >= now() - INTERVAL 7 DAY
GROUP BY endpoint_group
ORDER BY total_requests DESC;
```

---

<a id="solution-7"></a>
### پاسخ تمرین ۷: CDC و استخراج انبوه ایمن از PostgreSQL و SQL Server

۱. **محافظت از WAL در PostgreSQL و پیکربندی Debezium:**

```sql
-- Protect PostgreSQL primary disk from inactive slot WAL bloat
ALTER SYSTEM SET max_slot_wal_keep_size = '50GB';
SELECT pg_reload_conf();

-- Monitor replication slot lag in MB
SELECT slot_name, active,
       round(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) / 1048576.0, 2) AS retained_wal_mb
FROM pg_replication_slots;
```

```json
{
  "name": "pg-orders-cdc",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "plugin.name": "pgoutput",
    "slot.name": "debezium_orders_slot",
    "publication.name": "dbz_orders_pub",
    "table.include.list": "public.orders",
    "snapshot.mode": "initial",
    "incremental.snapshot.chunk.size": "10000",
    "signal.data.collection": "public.debezium_signal",
    "heartbeat.interval.ms": "30000",
    "heartbeat.action.query": "INSERT INTO public.debezium_heartbeat(id, ts) VALUES (1, now()) ON CONFLICT (id) DO UPDATE SET ts = EXCLUDED.ts"
  }
}
```

۲. **صفحه‌بندی ایمن با کلید در SQL Server (بدون `OFFSET` و بدون `NOLOCK`):**
   * دستور `OFFSET N` در هر گام $N$ سطر را اسکن و دور می‌ریزد (کار کل $O(N^2)$). همچنین `WITH (NOLOCK)` در زمان Page Split باعث خوانش تکراری یا جاافتادن سطر می‌شود.
   * قابلیت `READ_COMMITTED_SNAPSHOT ON` را روی Read Replica فعال کرده و با کلید کلاسترشده صفحه‌بندی کنید:

```sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
SELECT TOP (10000) ledger_id, account_id, amount_cents, created_at
FROM dbo.ledger
WHERE ledger_id > @last_seen_id
ORDER BY ledger_id ASC;
```

---

<a id="solution-8"></a>
### پاسخ تمرین ۸: خط لوله تله‌متری با کاردینالیتی بالا و Rollup چندلایه

۱. **مرز ذخیره‌سازی دوگانه:**
   * **Prometheus (کراندار، زیر `100k` سری):** متریک‌های RED در سطح سرویس صرفاً با برچسب‌های `{env, service, http_route_template, status_class}` (نرمال‌سازی `/users/12345` ← `/users/:id`). هرگز `trace_id`، `user_id` یا `container_id` وارد نکنید.
   * **ClickHouse (کاردینالیتی بی‌کران):** اسپن‌های کامل شامل `trace_id`، `user_id`، `container_id` و مقادیر دقیق تأخیر.
۲. **معماری Rollup سه‌لایه:**
   * **لایه ۱ (`spans_raw`، نگهداری ۷ روز):** `120k EPS * 86400 * 7 ≈ 72.5 میلیارد سطر` (~10 TB فشرده) برای عیب‌یابی عمیق Trace و جستجوی `user_id`.
   * **لایه ۲ (`spans_1m`، نگهداری ۹۰ روز):** `AggregatingMergeTree` بر اساس `(service, route_template, status_class, minute)` (کاهش ~1,000 برابری سطرها ← ~10 GB در ماه) با پاسخ زیر `150 ms` برای داشبورد SLO سی‌روزه.
   * **لایه ۳ (`spans_1h`، نگهداری ۲ سال):** تجمیع‌شده از `spans_1m` (کاهش ۶۰ برابری اضافه ← زیر `5 GB` برای ۲ سال) با `quantilesTDigestState` جهت حفظ دقت صدک‌ها.

---

<a id="solution-9"></a>
### پاسخ تمرین ۹: مدار شکن کیفیت داده سرتاسری (الگوی WAP در Iceberg)

۱. **الگوی Write-Audit-Publish (WAP):** هر دسته ساعتی/روزانه در شاخه ایزوله Iceberg (`audit_20260410`) نوشته می‌شود، ۴ دروازه کیفی روی آن اجرا می‌گردد و تنها در صورت عبور از همه دروازه‌ها به `main` فست‌فوروارد می‌شود.
۲. **۴ دروازه کیفی:** (۱) قرارداد اسکیما و عدم Null، (۲) کامل‌بودن حجم نسبت به برنامه، (۳) آزمون آماری z-score روی `eu_zero_tax_ratio` نسبت به میانگین و انحراف معیار ۷ روز اخیر، (۴) تطبیق درآمد OLTP در برابر Iceberg.
۳. **SQL تطبیق و مدار شکن پایتون:**

```sql
-- Gate 3 + Gate 4: Detect silent EU zero-tax bug & source/sink revenue drift
WITH current_batch AS (
    SELECT
        COUNT(*) AS row_cnt,
        SUM(total_amount_cents) AS ice_revenue_cents,
        AVG(CASE WHEN region = 'EU' AND tax_amount_cents = 0 THEN 1.0 ELSE 0.0 END) AS eu_zero_tax_rate
    FROM catalog.finance.orders VERSION AS OF 'audit_20260410'
    WHERE order_date = DATE '2026-04-10'
),
baseline_7d AS (
    SELECT
        AVG(daily_zero_tax_rate) AS mean_rate,
        STDDEV_SAMP(daily_zero_tax_rate) AS std_rate
    FROM catalog.finance.dq_daily_metrics
    WHERE metric_date BETWEEN DATE '2026-04-03' AND DATE '2026-04-09'
)
SELECT
    c.row_cnt,
    c.ice_revenue_cents,
    c.eu_zero_tax_rate,
    (c.eu_zero_tax_rate - b.mean_rate) / NULLIF(b.std_rate, 0) AS zero_tax_zscore
FROM current_batch c CROSS JOIN baseline_7d b;
```

```python
def evaluate_and_publish(spark, branch: str, oltp_rev_cents: int, audit_row: dict) -> None:
    drift_pct = abs(audit_row["ice_revenue_cents"] - oltp_rev_cents) / max(oltp_rev_cents, 1) * 100.0
    if drift_pct > 0.05 or abs(audit_row["zero_tax_zscore"] or 0.0) > 3.5:
        trigger_pagerduty(f"WAP Circuit Breaker Tripped: drift={drift_pct:.4f}%, z={audit_row['zero_tax_zscore']}")
        raise RuntimeError(f"Aborted promotion of Iceberg branch {branch}")
    spark.sql(f"CALL catalog.system.fast_forward('finance.orders', 'main', '{branch}')")
```

---

<a id="solution-10"></a>
### پاسخ تمرین ۱۰: فشرده‌سازی فایل‌های کوچک Iceberg و کوئری یکپارچه داغ/سرد

۱. **ریاضیات علت ریشه‌ای:** `24 writers * (86400 / 30 checkpoints/day) * 2 days = 138,240` فایل (حتی با فرض یک پارتیشن فعال برای هر نویسنده!).
   * **اصلاح بالادست:** افزایش فاصله Checkpoint شغل Flink برای Sink سرد Iceberg از `30s` به `5 دقیقه` (کاهش ۱۰ برابری)، فعال‌سازی توزیع `DistributionMode.HASH` بر اساس کلید پارتیشن پیش از Sink و کاهش موازی‌سازی Sink به `6` (`40,000 EPS / 6 ≈ 6,666 EPS/writer` که فایل‌های `60–100 MB` در هر Commit تولید می‌کند).
۲. **دستورات نگهداری Iceberg در Spark SQL:**

```sql
-- Compact tiny files into 256 MB Parquet files sorted by tenant_id, event_ts
CALL catalog.system.rewrite_data_files(
    table => 'lake.events',
    strategy => 'sort',
    sort_order => 'tenant_id ASC, event_ts ASC',
    options => map('target-file-size-bytes', '268435456', 'min-input-files', '5')
);

-- Consolidate fragmented manifest files
CALL catalog.system.rewrite_manifests('lake.events');

-- Retain 3 days of snapshots for time-travel & rollback, then remove unreferenced files
CALL catalog.system.expire_snapshots(
    table => 'lake.events',
    older_than => TIMESTAMP '2026-04-07 00:00:00',
    retain_last => 5
);
CALL catalog.system.remove_orphan_files(
    table => 'lake.events',
    older_than => TIMESTAMP '2026-04-07 00:00:00'
);
```

۳. **View یکپارچه داغ/سرد بدون شمارش مضاعف:**

```sql
-- Trino federated view splitting cleanly on UTC midnight 30 days ago
CREATE OR REPLACE VIEW analytics.events_unified AS
SELECT tenant_id, event_ts, amount_cents
FROM clickhouse.analytics.events_hot
WHERE event_ts >= DATE_TRUNC('day', CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '30' DAY
UNION ALL
SELECT tenant_id, event_ts, amount_cents
FROM iceberg.lake.events
WHERE event_ts < DATE_TRUNC('day', CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '30' DAY;
```

---

<a id="solution-11"></a>
### پاسخ تمرین ۱۱: استقرار Stateful در Kubernetes، خاموشی ایمن و KEDA

```yaml
# 1. KEDA ScaledObject (capped strictly at 24 = Kafka partition count)
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: telemetry-ingestor-scaler
spec:
  scaleTargetRef:
    name: telemetry-ingestor
  minReplicaCount: 4
  maxReplicaCount: 24
  cooldownPeriod: 180
  pollingInterval: 15
  advanced:
    horizontalPodAutoscalerConfig:
      behavior:
        scaleDown:
          stabilizationWindowSeconds: 300
          policies:
            - type: Percent
              value: 25
              periodSeconds: 60
  triggers:
    - type: kafka
      metadata:
        bootstrapServers: kafka-bootstrap.data.svc:9092
        consumerGroup: telemetry-ingestor-cg
        topic: telemetry.raw
        lagThreshold: "50000"
        offsetResetPolicy: latest
---
# 2. PodDisruptionBudget preventing simultaneous eviction storms
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: telemetry-ingestor-pdb
spec:
  minAvailable: 75%
  selector:
    matchLabels:
      app: telemetry-ingestor
```

```python
# 3. Graceful SIGTERM handler paired with terminationGracePeriodSeconds: 60 & CooperativeStickyAssignor
import signal

running = True

def handle_sigterm(_signum, _frame) -> None:
    global running
    running = False

signal.signal(signal.SIGTERM, handle_sigterm)

while running:
    batch = consumer.consume(num_messages=10_000, timeout=2.0)
    if batch:
        clickhouse_client.insert_batch(batch)
        consumer.commit(asynchronous=False)

# Flush remaining buffers and leave consumer group cleanly so partitions reassign immediately
consumer.close()
```

---

<a id="solution-12"></a>
### پاسخ تمرین ۱۲: تریاژ کامل حادثه تولید (خرابی آبشاری چندلایه)

۱. **علت ریشه‌ای در برابر علائم (تحلیل مقصد به منبع):**
   * **علت ریشه‌ای:** خطای `Too many parts (300)` در پارتیشن `202604` کلیک‌هاوس ناشی از درج‌های خرد بیش از حد (مثلاً کاهش بازه فلاش Sink یا تعدد نویسنده‌های ریز) که از توان `MergePool` فراتر رفته است.
   * **آبشار خرابی:** ClickHouse درج‌ها را رد یا محدود می‌کند ← Sink کلیک‌هاوس در Flink قفل می‌شود (`backPressuredTimeMsPerSecond = 1000`) ← Barrierهای Checkpoint پشت بافر پر شبکه معطل شده و در `120s` منقضی می‌شوند ← خوانش Flink از Kafka متوقف می‌شود ← `KafkaConsumerLagHigh` به `42M` جهش می‌کند.
۲. **مهار ۱۵ دقیقه اول (بدون از دست رفتن داده):**
   * **هرگز** `parts_to_throw_insert` را کورکورانه بالا نبرید و Offsetهای Kafka را دور نریزید.
   * شغل Flink را با گرفتن Savepoint برای ۵ تا ۱۰ دقیقه متوقف کنید تا `MergePool` کلیک‌هاوس بدون رقابت با درج‌های جدید، تعداد Partهای فعال را زیر `50` بیاورد. بافر چندروزه Kafka داده‌های ورودی را کاملاً ایمن نگه می‌دارد.
   * اندازه Batch در Flink Sink را افزایش دهید (`sink.buffer-flush.max-rows: 100000`، `sink.buffer-flush.interval: 5s`) و/یا `async_insert=1` را فعال کرده و سپس شغل را از Savepoint بازگردانید.
۳. **کوئری‌های تأیید و PromQL:**

```sql
-- Verify ClickHouse active parts per partition dropping below 50
SELECT partition, count() AS active_parts, sum(rows) AS total_rows, formatReadableSize(sum(bytes_on_disk)) AS size
FROM system.parts
WHERE table = 'metrics_raw' AND active = 1
GROUP BY partition ORDER BY active_parts DESC;

-- Verify active background merges are making progress
SELECT table, partition_id, elapsed, round(progress * 100, 1) AS pct, num_parts
FROM system.merges WHERE table = 'metrics_raw';
```

```promql
# Confirm Flink backpressure cleared & Kafka lag is burning down (negative derivative)
max(flink_taskmanager_job_task_backPressuredTimeMsPerSecond{job_name="telemetry_pipeline"})
deriv(sum(kafka_consumergroup_lag{group="telemetry-flink-cg"})[5m])
```

۴. **۳ اقدام پیشگیرانه دائمی برای Postmortem:**
   * اجبار حداقل اندازه Batch (`>= 50,000` سطر یا بازه فلاش `2–5s`) در تست‌های CI + هشدار پیشگیرانه در `active_parts > 120` (بسیار پیش از `300`).
   * فعال‌سازی **Unaligned Checkpoints** در Flink (`aligned-checkpoint-timeout: 15s`) تا Backpressure موقت باعث شکست Checkpoint نشود.
   * تست بار ۳ برابری در Staging جهت اطمینان از ماندن نرخ درج زیر `<= 1 insert/sec/shard`.

---

## بخش ۲: ۴ Runbook خلاصه و عملیاتی برای حوادث تولید

### Runbook 1: رشد فزاینده Kafka Consumer Lag
* **محرک (Trigger):** رشد یکنوای `kafka_consumergroup_lag` به مدت `> 10m` یا تأخیر تخمینی `> 5m`.
* **مراحل تریاژ:**
  ۱. بررسی کجی پارتیشن: `kafka-consumer-groups.sh --describe --group <cg>`. اگر یک پارتیشن عقب مانده ← Hot Key.
  ۲. بررسی لاگ مصرف‌کننده برای `CommitFailedException` یا حلقه Rebalance ناشی از `max.poll.interval.ms`.
  ۳. بررسی تأخیر مقصد پایین‌دستی (ClickHouse/DB/API) پیش از افزایش مصرف‌کننده‌ها.
* **رفع مشکل:** ابتدا گلوگاه مقصد را برطرف کنید؛ اگر مصرف‌کننده CPU-bound است و `replicas < partitions`، با KEDA/Deployment تا سقف پارتیشن مقیاس دهید؛ در صورت طولانی بودن پردازش Batch، مقدار `max.poll.records` را کاهش دهید.

### Runbook 2: انقضای Checkpoint و فشار معکوس در Flink
* **محرک:** افزایش `flink_jobmanager_job_numberOfFailedCheckpoints` یا زمان Checkpoint بالای `60s`.
* **مراحل تریاژ:**
  ۱. در Flink Web UI ← گراف شغل، **پایین‌دستی‌ترین اپراتور** با `BUSY = 100%` (قرمز) را که باعث `BACKPRESSURED = 100%` در بالادست شده بیابید.
  ۲. بررسی مکث‌های GC در TaskManager، اشباع IOPS دیسک RocksDB (`iostat -x`) و تأخیر آپلود روی S3.
  ۳. بررسی کجی داده بین Subtaskها (مقایسه بیشینه و میانه `numRecordsInPerSecond`).
* **رفع مشکل:** فعال‌سازی Unaligned Checkpoints (`aligned-checkpoint-timeout: 15s`)، افزایش Managed Memory یا توان NVMe، تجمیع دو مرحله‌ای برای کلیدهای کج، یا تغییر Parallelism از طریق Savepoint.

### Runbook 3: خطای `Too many parts` و کوئری‌های OOM در ClickHouse
* **محرک:** خطای `Too many parts (300)` یا `Memory limit (for query) exceeded`.
* **مراحل تریاژ:**
  ۱. بررسی `system.parts` (`active = 1` به تفکیک جدول و پارتیشن) و `system.query_log` (نرخ درج بر ثانیه).
  ۲. بررسی `system.merges` برای تشخیص اشباع I/O دیسک.
  ۳. برای OOM، بررسی `system.processes` (`memory_usage`, `query`) جهت یافتن `GROUP BY` یا `JOIN`های سنگین.
* **رفع مشکل:** محدودکردن نویسنده‌های ریز و اجبار Batching (`>= 50k` سطر) یا `async_insert = 1` تا Mergeها تخلیه شوند. متوقف‌کردن کوئری مخرب (`KILL QUERY WHERE query_id = '...'`)، فعال‌سازی `max_bytes_before_external_group_by` و هدایت داشبوردها به جداول Rollup.

### Runbook 4: انحراف اسکیما (Schema Drift) و کرش مصرف‌کننده‌ها
* **محرک:** جهش خطاهای Deserialization، رشد DLQ بالای `0.5%` یا حلقه کرش Flink/Kafka Connect.
* **مراحل تریاژ:**
  ۱. دریافت آخرین نسخه اسکیما از Schema Registry (`GET /subjects/<subject>/versions/latest`) و مقایسه با نسخه قبلی.
  ۲. نمونه‌برداری ۵ پیام از تاپیک DLQ برای دیدن فیلد یا نوع دقیق ناسازگار.
* **رفع مشکل:** هدایت فوری پیام‌های معیوب به DLQ (جلوگیری از Poison Pill)، هماهنگی Rollback تولیدکننده یا استقرار پارسر سازگار، قفل کردن سطح `BACKWARD_TRANSITIVE` در Registry و بازپخش Offsetهای آسیب‌دیده پس از اصلاح.

---

## بخش ۳: واژه‌نامه جامع دوزبانه مهندسی داده ارشد (۴۲ اصطلاح کلیدی)

| اصطلاح | تعریف دقیق و فشرده در سطح ارشد |
| :--- | :--- |
| **OLTP** | پردازش تراکنش آنلاین — دیتابیس‌های سطر‌محور (PostgreSQL، SQL Server) بهینه برای خواندن/نوشتن همزمان کم‌تأخیر و تراکنش‌های ACID. |
| **OLAP** | پردازش تحلیلی آنلاین — دیتابیس‌های ستون‌محور (ClickHouse، Snowflake، BigQuery) بهینه برای تجمیع‌های پرسرعت روی میلیاردها سطر. |
| **ETL / ELT** | استخراج-تبدیل-بارگذاری (تبدیل پیش از انبار) در برابر استخراج-بارگذاری-تبدیل (بارگذاری خام در لیک‌هاوس/انبار و تبدیل با SQL/dbt). |
| **CDC** | استخراج تغییرات داده — خوانش جریانی رویدادهای `INSERT/UPDATE/DELETE` مستقیم از لاگ تراکنش دیتابیس (WAL/Binlog) بدون فشار به OLTP. |
| **Watermark** | برچسب زمان رویداد یکنوا که در پردازشگر جریان حرکت کرده و اعلام می‌کند رویداد قدیمی‌تری انتظار نمی‌رود تا پنجره‌های زمانی بسته شوند. |
| **Allowed Lateness** | مهلت اضافه پس از عبور Watermark از پایان پنجره که طی آن رویدادهای دیررس همچنان خروجی پنجره را به‌روزرسانی می‌کنند. |
| **Backpressure** | مکانیزم کنترل جریان که در آن اپراتور کند پایین‌دستی به بالادست سیگنال کاهش سرعت می‌دهد تا حافظه سرریز نشود. |
| **Granule** | کوچک‌ترین واحد خوانش تفکیک‌ناپذیر در ClickHouse هنگام فیلتر کردن با ایندکس اولیه (پیش‌فرض `8,192` سطر). |
| **MergeTree** | خانواده موتور ذخیره‌سازی اصلی ClickHouse که Data Partها را بر اساس `ORDER BY` روی دیسک مرتب کرده و در پس‌زمینه ادغام می‌کند. |
| **ReplacingMergeTree** | نوعی MergeTree که سطرهای هم‌کلید را حین ادغام پس‌زمینه حذف تکراری کرده و بالاترین نسخه را نگه می‌دارد. |
| **AggregatingMergeTree** | نوعی MergeTree که وضعیت میانی تجمیع (`AggregateFunction`) را ذخیره و با ترکیب‌کننده‌های `-State` و `-Merge` ادغام می‌کند. |
| **ISR (In-Sync Replicas)** | مجموعه رپلیکاهای پارتیشن Kafka که کاملاً همگام با Leader هستند؛ همراه `acks=all` و `min.insync.replicas` پایداری داده را تضمین می‌کند. |
| **KRaft** | حالت متادیتای مبتنی بر Raft در Kafka که جایگزین Apache ZooKeeper شده و مدیریت کلاستر را درون خود بروکرها انجام می‌دهد. |
| **Consumer Group** | مجموعه منطقی مصرف‌کنندگان Kafka که پارتیشن‌ها را بین خود تقسیم می‌کنند؛ هر پارتیشن حداکثر به یک مصرف‌کننده در گروه می‌رسد. |
| **Rebalance** | پروتکل بازتوزیع پارتیشن‌های Kafka هنگام ورود/خروج پادها؛ `CooperativeStickyAssignor` مانع توقف کامل (Stop-the-world) می‌شود. |
| **Schema Registry** | سرویس متمرکز نگهداری نسخه‌های اسکیمای Avro/Protobuf/JSON و اعمال قوانین سازگاری (`BACKWARD`، `FORWARD`، `FULL`). |
| **Avro** | قالب سریال‌سازی باینری سطر‌محور با شناسه اسکیمای فشرده و قوانین بالغ تکامل اسکیما. |
| **Protobuf** | قالب باینری با نوع‌دهی سخت‌گیرانه و برچسب عددی فیلدها، ایده‌آل برای gRPC و تله‌متری پرحجم. |
| **DLQ (Dead-Letter Queue)** | تاپیک یا فضای ایزوله برای هدایت رکوردهای خراب همراه متادیتای خطا تا کل خط لوله متوقف نشود. |
| **Idempotency** | ویژگی تکرارپذیری ایمن: اجرای چندباره یک عملیات دقیقاً همان وضعیت نهایی اجرای یک‌باره را ایجاد می‌کند. |
| **EOS (Exactly-Once Semantics)** | تضمین اعمال اثر هر رویداد دقیقاً یک‌بار در وضعیت یا مقصد پایین‌دستی با وجود Retry و خرابی گره (با 2PC یا Upsert تکرارپذیر). |
| **Checkpoint** | اسنپ‌شات دوره‌ای خودکار و سازگار از وضعیت توزیع‌شده اپراتورهای Flink و Offsetهای منبع برای بازیابی پس از خطا. |
| **Savepoint** | اسنپ‌شات دستی و قابل حمل در Flink برای ارتقای برنامه‌ریزی‌شده کد، تغییر Parallelism یا مهاجرت کلاستر. |
| **RocksDB** | پایگاه داده کلید-مقدار LSM-tree توکار در Flink برای نگهداری State چند ترابایتی روی NVMe همراه با Checkpoint افزایشی. |
| **Keyset Pagination** | صفحه‌بندی مبتنی بر مکان‌نما (`WHERE id > $last_id ORDER BY id LIMIT N`) با کارایی $O(\log N)$ به جای `OFFSET` با پیچیدگی $O(N)$. |
| **RCSI** | سطح ایزولاسیون Read Committed Snapshot در SQL Server با نسخه‌بندی سطر در `tempdb` تا خواننده‌ها بدون خوانش کثیف مانع نویسنده‌ها نشوند. |
| **SCD Type 2** | بعد کندتغییر که تاریخچه کامل تغییرات ویژگی را با بازه‌های `[valid_from, valid_to)` و پرچم `is_current` حفظ می‌کند. |
| **Lakehouse** | معماری تلفیق ذخیره‌سازی شی‌گرا ارزان (S3/ADLS) با قالب‌های جدول ACID (مانند Iceberg/Delta) برای BI و یادگیری ماشین. |
| **Parquet** | قالب فایل باینری ستون‌محور متن‌باز با پشتیبانی از Predicate Pushdown، آمار Row Group و فشرده‌سازی Zstd. |
| **Apache Iceberg** | قالب جدول باز برای تراکنش‌های ACID، پارتیشن‌بندی پنهان، تکامل اسکیما و Time-Travel روی فایل‌های Parquet/ORC. |
| **Compaction** | عملیات نگهداری برای ادغام فایل‌های کوچک به فایل‌های بهینه (`128–512 MB`) جهت حذف سربار متادیتا و S3 I/O. |
| **Merge-on-Read (MoR)** | حالت نوشتن در Iceberg که فایل‌های حذف سبک را هنگام استریم می‌نویسد و اعمال حذف را به زمان خوانش (یا Compaction) موکول می‌کند. |
| **WAP (Write-Audit-Publish)** | الگوی کیفیت داده: نوشتن دسته در شاخه Staging ایزوله، اجرای دروازه‌های ممیزی و انتشار اتمیک در `main`. |
| **Data Contract** | مشخصات رسمی و قابل بررسی در CI شامل اسکیما، معنا، SLA تازگی، قواعد کیفیت و مالکیت بین تولیدکننده و مصرف‌کنندگان. |
| **KEDA** | مقیاس‌دهنده رویدادمحور Kubernetes که پادها را به جای CPU صرف، بر اساس متریک‌های بیرونی مانند Kafka Consumer Lag مقیاس می‌دهد. |
| **PodDisruptionBudget (PDB)** | سیاست Kubernetes برای محدودکردن تعداد پادهایی که همزمان در تخلیه یا ارتقای اختیاری می‌توانند از دسترس خارج شوند. |
| **PromQL** | زبان کوئری Prometheus برای تجمیع، محاسبه نرخ/مشتق و تعریف هشدار روی سری‌های زمانی عملیاتی. |
| **Cardinality** | تعداد مقادیر یکتای یک ستون یا ترکیب برچسب‌ها؛ کاردینالیتی بی‌کران باعث کرش OOM در Prometheus می‌شود. |
| **Column Codecs (Delta/Gorilla/ZSTD)** | کدک‌های پیش‌فشرده‌سازی ستونی در ClickHouse (`DoubleDelta` برای زمان، `Gorilla` برای اعشاری، `T64` برای صحیح) همراه `ZSTD`. |
| **ADR (Architecture Decision Record)** | سند سبک و نسخه‌بندی‌شده که زمینه، تصمیم، مصالحه‌ها و گزینه‌های ردشده برای انتخاب‌های کلیدی معماری را ثبت می‌کند. |
| **SLI / SLO / SLA** | شاخص سطح سرویس (متریک اندازه‌گیری‌شده)، هدف سطح سرویس (معیار داخلی مثل 99.9% زیر 30s) و توافق‌نامه قراردادی. |
| **Outbox Pattern** | نوشتن اتمیک تغییرات دامنه و رکورد رویداد در یک تراکنش OLTP واحد و انتقال آن با CDC برای تضمین سازگاری. |

---

## بخش ۴: منابع رسمی و مراجع منتخب یادگیری

* **سیستم‌های توزیع‌شده و معماری:** کتاب *Designing Data-Intensive Applications* (مارتین کلپمن) و [کتاب Google SRE](https://sre.google/sre-book/table-of-contents/)
* **پیام‌رسانی و پردازش جریان:** [مستندات Apache Kafka](https://kafka.apache.org/documentation/) | [مستندات رسمی Apache Flink](https://nightlies.apache.org/flink/flink-docs-stable/) | [مستندات Debezium](https://debezium.io/documentation/)
* **ذخیره‌سازی تحلیلی و لیک‌هاوس:** [مستندات ClickHouse](https://clickhouse.com/docs) | [مستندات Apache Iceberg](https://iceberg.apache.org/docs/latest/) | [مشخصات Apache Parquet](https://parquet.apache.org/docs/)
* **دیتابیس‌ها و SQL:** [مستندات رسمی PostgreSQL](https://www.postgresql.org/docs/current/) | [راهنمای معماری SQL Server](https://learn.microsoft.com/en-us/sql/relational-databases/)
* **بومی ابر و مشاهده‌پذیری:** [مستندات Kubernetes](https://kubernetes.io/docs/home/) | [مستندات KEDA](https://keda.sh/docs/) | [مستندات Prometheus و PromQL](https://prometheus.io/docs/prometheus/latest/querying/basics/)

---

**ناوبری:** [← فصل ۰۲۱: تمرین‌ها و مطالعات موردی](../021_Exercises_and_Case_Studies/021_Exercises_and_Case_Studies_Persian.md) | [فهرست دوره →](../README_Persian.md)

</div>
