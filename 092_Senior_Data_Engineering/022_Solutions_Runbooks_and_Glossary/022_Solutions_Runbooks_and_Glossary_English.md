# Chapter 022: Model Solutions, Incident Runbooks, and Technical Glossary

[فارسی (Persian)](./022_Solutions_Runbooks_and_Glossary_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## Part 1: Model Solutions (Exercises 1–12)

<a id="solution-1"></a>
### Solution 1: Memory-Bounded Python ETL with Quarantine & Checkpointing

**Architectural Reasoning:** Stream lines lazily using a generator, validate into fixed chunks (`25,000` rows), write each valid chunk directly to Parquet via PyArrow (`zstd`), flush quarantine lines immediately, and update a temporary checkpoint file atomically via `os.replace`.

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
### Solution 2: Analytical SQL — Deduplication, Sessionization, Rolling Windows & SCD Type 2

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
### Solution 3: Kafka Partitioning, Hot-Key Mitigation & Consumer Lag Diagnosis

1. **Why scaling consumers fails:** Kafka assigns each partition to **at most one consumer instance** in a consumer group. With 24 partitions, consumers 25..48 remain idle, and Partition `7` is still processed serially by 1 thread.
2. **Salted Partitioning + Two-Phase Aggregation:**
   * Route mega-merchants (maintained in a dynamic config set) using `f"{merchant_id}#{hash(order_id) % 8}"` so per-order ordering stays intact while traffic spreads across 8 partitions.
   * Downstream Flink computes local aggregates per salted key (`merchant_id#salt`), strips `#salt`, and runs a second lightweight `keyBy(merchant_id)` to sum partial states.
3. **Diagnostic Commands & PromQL:**

```bash
# Inspect exact lag per partition to expose Partition 7 skew
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group payments-processor-cg | sort -k6 -n -r

# PromQL: Top 5 lagging partitions
topk(5, sum by (topic, partition) (kafka_consumergroup_lag{group="payments-processor-cg"}))
```

---

<a id="solution-4"></a>
### Solution 4: Schema Registry Compatibility Evolution (`BACKWARD_TRANSITIVE`)

1. **Compatibility Classification:**
   * Add `discount_cents (long)` -> **Compatible** ONLY if a `default` value (`0`) is supplied so new readers can read historical v1 records.
   * Rename/retype `amount (double)` to `amount_cents (long)` -> **Breaking** (old records lack `amount_cents`, and Avro does not allow narrowing `double` to `long`).
   * Add `REFUNDED` to enum `status` -> **Compatible under BACKWARD** (new readers understand old `NEW`/`PAID` plus `REFUNDED`), **Breaking under FORWARD** unless old readers already declared an Avro enum `default` (`"UNKNOWN"`).
2. **Expand-and-Contract Rollout:**
   * **Phase 1 (Expand):** Register v2 keeping `amount` AND adding `amount_cents` (`default: null`) and `discount_cents` (`default: 0`) plus `REFUNDED` (deploy consumers first!).
   * **Phase 2 (Dual-Write):** Producers populate both `amount` and `amount_cents`.
   * **Phase 3 (Migrate & Contract):** Migrate all consumers/SQL to `amount_cents`, wait out deprecation window, then publish `orders.placed.v2` dropping `amount`.
3. **Valid Avro v2 Schema:**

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
### Solution 5: Flink Event-Time Windows, Watermarks & Late Data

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

* **State & Checkpoint Guardrails:** Enable `state.backend.type: rocksdb`, `state.backend.incremental: true`, `execution.checkpointing.unaligned.enabled: true`, and `StateTtlConfig` (`15m`) on any auxiliary per-device keyed state so defunct IoT devices never leak disk space.

---

<a id="solution-6"></a>
### Solution 6: ClickHouse Table Design, Materialized View & Codecs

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
### Solution 7: Safe PostgreSQL & SQL Server CDC / Bulk Extraction

1. **PostgreSQL WAL Protection + Debezium Config:**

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

2. **Safe SQL Server Keyset Pagination (No `OFFSET`, No `NOLOCK`):**
   * `OFFSET N` scans and discards $N$ rows every iteration ($O(N^2)$ total work). `WITH (NOLOCK)` reads uncommitted or page-split rows causing duplicates or silent drops.
   * Enable `READ_COMMITTED_SNAPSHOT ON` on the read replica and paginate with a clustered key cursor:

```sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
SELECT TOP (10000) ledger_id, account_id, amount_cents, created_at
FROM dbo.ledger
WHERE ledger_id > @last_seen_id
ORDER BY ledger_id ASC;
```

---

<a id="solution-8"></a>
### Solution 8: High-Cardinality Telemetry Pipeline & Multi-Tier Rollups

1. **Dual-Store Boundary:**
   * **Prometheus (Bounded, `< 100k` series):** Service-level RED metrics labeled ONLY by `{env, service, http_route_template, status_class}` (normalize `/users/12345` -> `/users/:id`). Never include `trace_id`, `user_id`, or `container_id`.
   * **ClickHouse (Unbounded High-Cardinality):** Full traces/spans with `trace_id`, `user_id`, `container_id`, and exact latency values.
2. **3-Tier Rollup Architecture:**
   * **Tier 1 (`spans_raw`, 7d TTL):** `120k EPS * 86400 * 7 ≈ 72.5B rows` (~10 TB compressed). Used for deep trace debugging and `user_id` lookups.
   * **Tier 2 (`spans_1m`, 90d TTL):** `AggregatingMergeTree` grouped by `(service, route_template, status_class, minute)` (~1,000x row reduction -> ~10 GB/month). Serves 1h–30d SLO dashboards in `< 150 ms`.
   * **Tier 3 (`spans_1h`, 2yr TTL):** Rolled up from `spans_1m` via hourly MV/batch (~60x further reduction -> `< 5 GB` for 2 years). Uses `quantilesTDigestState` so p95/p99 remain mathematically mergeable across every tier.

---

<a id="solution-9"></a>
### Solution 9: End-to-End Data Quality Circuit Breaker (WAP on Iceberg)

1. **Write-Audit-Publish (WAP) Pattern:** Write each hourly/daily batch to an isolated Iceberg branch (`audit_20260410`), run all 4 gates against that branch, and only fast-forward `main` if every gate passes.
2. **4 Quality Gates:** (1) Schema & null contract check, (2) Completeness vs expected schedule/volume, (3) Statistical z-score check on `eu_zero_tax_ratio` vs trailing 7-day mean/stddev, (4) Cross-system revenue reconciliation (`OLTP` vs `Iceberg`).
3. **Reconciliation SQL & Circuit Breaker:**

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
### Solution 10: Iceberg Small-File Compaction & Hot/Cold Query Strategy

1. **Root Cause Math:** `24 writers * (86400 / 30 checkpoints/day) * 2 days = 138,240` files (even assuming 1 active partition per writer!).
   * **Upstream Fix:** Increase Flink checkpoint interval for the cold Iceberg sink from `30s` to `5 minutes` (10x reduction), hash-distribute (`DistributionMode.HASH`) by partition key before the sink so fewer writers touch each partition, and lower Iceberg sink parallelism to `6` (`40,000 EPS / 6 ≈ 6,666 EPS/writer`, producing `~60–100 MB` Parquet files per 5-min commit).
2. **Iceberg Maintenance Commands (Spark SQL):**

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

3. **Unified Hot/Cold View (Zero Double-Counting via Deterministic Cutoff):**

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
### Solution 11: Kubernetes Stateful Deployment, Graceful Shutdown & KEDA Lag Scaling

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
### Solution 12: End-to-End Production Incident Triage

1. **Root Cause vs Symptoms (Sink-to-Source Analysis):**
   * **Root Cause:** ClickHouse `Too many parts (300)` in partition `202604` — caused by excessive small inserts (e.g., someone lowered Flink sink batch flush interval or restarted with too many concurrent micro-inserters) exceeding MergePool throughput.
   * **Cascade:** ClickHouse starts rejecting/throttling inserts -> Flink ClickHouse sink blocks (`backPressuredTimeMsPerSecond = 1000`) -> Flink checkpoint barriers stall behind full network buffers and time out at `120s` -> Flink stops pulling from Kafka -> `KafkaConsumerLagHigh` spikes to `42M`.
2. **First 15 Minutes Stabilization (Zero Data Loss):**
   * **Do NOT** raise `parts_to_throw_insert` blindly or wipe Kafka offsets.
   * Temporarily pause/throttle Flink ClickHouse sink (or take a Savepoint and stop the Flink job for 5–10 minutes) so ClickHouse background `MergePool` can drain active parts below `< 50` per partition without fighting new inserts. Kafka's multi-day retention safely buffers incoming events.
   * Increase Flink sink batch size (`sink.buffer-flush.max-rows: 100000`, `sink.buffer-flush.interval: 5s`) and/or enable ClickHouse `async_insert=1` before restarting from the Savepoint.
3. **Verification SQL & PromQL:**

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

4. **3 Permanent Postmortem Safeguards:**
   * Enforce minimum batching (`>= 50,000` rows or `2–5s` flush interval) in CI config tests + alert early at `active_parts > 120` (well before `300`).
   * Enable Flink **Unaligned Checkpoints** (`aligned-checkpoint-timeout: 15s`) so transient downstream backpressure never fails checkpoints.
   * Add synthetic load testing in staging verifying ClickHouse insert rate stays `<= 1 insert/sec/shard` at `3x` peak parallelism.

---

## Part 2: Concise Production Incident Runbooks

### Runbook 1: Rising Kafka Consumer Lag
* **Trigger:** `kafka_consumergroup_lag` growing monotonically for `> 10m` or estimated lag time `> 5m`.
* **Triage Steps:**
  1. Check partition skew: `kafka-consumer-groups.sh --describe --group <cg>`. If 1 partition lags -> hot key.
  2. Check consumer logs for `CommitFailedException` / `max.poll.interval.ms` rebalance loops.
  3. Check downstream sink latency (ClickHouse/DB/API) before scaling consumers.
* **Mitigation:** Fix sink bottleneck first; if consumers are CPU-bound and `replicas < partitions`, scale up via KEDA/Deployment up to partition count; tune `max.poll.records` down if batch processing exceeds `max.poll.interval.ms`.

### Runbook 2: Flink Checkpoint Timeouts & Backpressure
* **Trigger:** `flink_jobmanager_job_numberOfFailedCheckpoints` increments or checkpoint duration `> 60s`.
* **Triage Steps:**
  1. Open Flink Web UI -> Job Graph -> find the **furthest downstream operator** showing `BUSY = 100%` (red) while upstream shows `BACKPRESSURED = 100%`.
  2. Inspect TaskManager GC pauses, RocksDB disk IOPS (`iostat -x`), and S3 checkpoint upload latency.
  3. Check for data skew across subtasks (`numRecordsInPerSecond` max vs median).
* **Mitigation:** Enable unaligned checkpoints (`aligned-checkpoint-timeout: 15s`), increase RocksDB managed memory or NVMe throughput, apply two-phase aggregation for skewed keys, or rescale from a Savepoint.

### Runbook 3: ClickHouse `Too many parts` & OOM Queries
* **Trigger:** `Too many parts (300)` errors OR `Memory limit (for query) exceeded`.
* **Triage Steps:**
  1. Check `system.parts` (`active = 1` grouped by `table, partition`) and `system.query_log` (`type = 'ExceptionWhileProcessing'` or `Insert` frequency per second).
  2. Check `system.merges` to confirm whether disk I/O is saturated.
  3. For OOM queries, inspect `system.processes` (`memory_usage`, `query`) to identify rogue `GROUP BY` or `JOIN` queries.
* **Mitigation:** Throttle micro-inserters and enforce bulk batching (`>= 50k` rows/insert) or `async_insert = 1`; let merges drain. Kill runaway queries (`KILL QUERY WHERE query_id = '...'`), enforce `max_bytes_before_external_group_by`, and route dashboard queries to pre-aggregated rollup tables.

### Runbook 4: Schema Drift Breaking Consumers
* **Trigger:** Surge in deserialization errors, DLQ spike (`> 0.5%`), or Flink/Connect task crash loops.
* **Triage Steps:**
  1. Inspect latest registered schema version in Schema Registry (`GET /subjects/<subject>/versions/latest`) and diff against previous version.
  2. Sample 5 messages from the DLQ topic to confirm exact breaking field/type mismatch.
* **Mitigation:** Immediately route malformed records to DLQ (prevent poison-pill loop), coordinate producer rollback or deploy backward-compatible consumer parser, enforce `BACKWARD_TRANSITIVE` compatibility lock in Schema Registry, and replay affected offsets from DLQ/Kafka after fix.

---

## Part 3: Comprehensive Bilingual Technical Glossary (42 Core Terms)

| Term | Concise Senior Definition |
| :--- | :--- |
| **OLTP** | Online Transaction Processing — row-oriented databases (PostgreSQL, SQL Server) optimized for low-latency concurrent reads/writes and ACID transactions. |
| **OLAP** | Online Analytical Processing — columnar databases (ClickHouse, Snowflake, BigQuery) optimized for high-throughput aggregations over billions of rows. |
| **ETL / ELT** | Extract-Transform-Load (transform before warehouse) vs Extract-Load-Transform (load raw into Lakehouse/Warehouse, then transform via SQL/dbt). |
| **CDC** | Change Data Capture — streaming row-level `INSERT/UPDATE/DELETE` events directly from database transaction logs (WAL / Binlog) with minimal OLTP impact. |
| **Watermark** | A monotonic event-time timestamp flowing through a stream processor asserting that no earlier events are expected, triggering event-time windows. |
| **Allowed Lateness** | Extra grace duration after a watermark passes a window's end during which late-arriving records still trigger updated window emissions. |
| **Backpressure** | Flow-control mechanism where a slow downstream operator signals upstream operators to slow down rather than overflowing memory. |
| **Granule** | ClickHouse's smallest indivisible unit of data read during primary index filtering (default `8,192` rows per granule). |
| **MergeTree** | ClickHouse's core storage engine family sorting data parts on disk by `ORDER BY` and asynchronously merging parts in the background. |
| **ReplacingMergeTree** | MergeTree variant that deduplicates rows sharing the same sorting key during background merges, keeping the highest version column. |
| **AggregatingMergeTree** | MergeTree variant storing intermediate aggregate states (`AggregateFunction`) incrementally merged via `-State` and `-Merge` combinators. |
| **ISR (In-Sync Replicas)** | Set of Kafka partition replicas fully caught up with the partition leader; combined with `acks=all` and `min.insync.replicas` to guarantee durability. |
| **KRaft** | Kafka Raft metadata mode replacing Apache ZooKeeper with an internal Raft quorum inside Kafka brokers. |
| **Consumer Group** | Logical set of Kafka consumers cooperating to share partition consumption; each partition maps to at most one consumer in the group. |
| **Rebalance** | Protocol reallocating Kafka partitions among consumers when pods join/leave; `CooperativeStickyAssignor` avoids stop-the-world pauses. |
| **Schema Registry** | Centralized service storing versioned Avro/Protobuf/JSON schemas and enforcing compatibility rules (`BACKWARD`, `FORWARD`, `FULL`). |
| **Avro** | Row-oriented binary serialization format with compact schema-ID wire framing and mature schema evolution rules. |
| **Protobuf** | Strongly typed binary serialization format using numeric field tags, ideal for high-throughput gRPC/telemetry ingestion. |
| **DLQ (Dead-Letter Queue)** | Isolated topic/storage where invalid or unprocessable records are routed with error metadata instead of blocking the pipeline. |
| **Idempotency** | Property ensuring executing an operation multiple times produces the exact same end state as executing it once. |
| **EOS (Exactly-Once Semantics)** | Guarantee that every event affects downstream state/sinks exactly once despite retries or node failures (via 2PC or idempotent upserts). |
| **Checkpoint** | Automatic, periodic consistent snapshot of distributed Flink operator state + source offsets used for fault recovery. |
| **Savepoint** | Manually triggered, portable Flink snapshot used for planned upgrades, rescaling parallelism, or cluster migrations. |
| **RocksDB** | Embedded LSM-tree key-value store used by Flink to hold multi-TB out-of-core state on local NVMe SSDs with incremental checkpoints. |
| **Keyset Pagination** | Cursor-based pagination (`WHERE id > $last_id ORDER BY id LIMIT N`) achieving $O(\log N)$ performance instead of $O(N)$ `OFFSET` scans. |
| **RCSI** | Read Committed Snapshot Isolation (SQL Server) using row versioning in `tempdb` so readers do not block writers without dirty reads. |
| **SCD Type 2** | Slowly Changing Dimension preserving full historical attribute changes via `[valid_from, valid_to)` intervals and `is_current` flags. |
| **Lakehouse** | Architecture combining low-cost object storage (S3/ADLS) with ACID table formats (Iceberg/Delta) for both BI and ML workloads. |
| **Parquet** | Open-source columnar binary file format supporting predicate pushdown, row-group statistics, and dictionary/Zstd compression. |
| **Apache Iceberg** | Open table format providing ACID transactions, hidden partitioning, schema evolution, and time-travel over Parquet/ORC files on object storage. |
| **Compaction** | Maintenance operation merging many small data files into optimally sized files (`128–512 MB`) to eliminate metadata and S3 I/O overhead. |
| **Merge-on-Read (MoR)** | Iceberg write mode writing lightweight delete files during streaming for fast ingestion, resolving deletes when readers scan (until compacted). |
| **WAP (Write-Audit-Publish)** | Data quality pattern writing batches to an isolated staging branch, validating quality gates, and atomically promoting to `main`. |
| **Data Contract** | Formal, CI-enforced specification defining schema, semantics, SLA freshness, quality checks, and ownership between producer and consumers. |
| **KEDA** | Kubernetes Event-driven Autoscaling — scales workloads based on external metrics like Kafka consumer group lag rather than CPU alone. |
| **PodDisruptionBudget (PDB)** | Kubernetes policy limiting how many pods of a replicated workload may be unavailable simultaneously during voluntary drains/upgrades. |
| **PromQL** | Prometheus Query Language used to aggregate, calculate rates/derivatives, and alert on operational time-series metrics. |
| **Cardinality** | Number of distinct values in a column or unique label combinations in a time-series database; high cardinality crashes Prometheus if unbounded. |
| **Column Codecs (Delta/Gorilla/ZSTD)** | Specialized ClickHouse pre-compression encodings (`DoubleDelta` for timestamps, `Gorilla` for floats, `T64` for ints) chained with `ZSTD`. |
| **ADR (Architecture Decision Record)** | Lightweight version-controlled document capturing context, decision, tradeoffs, and rejected alternatives for major architectural choices. |
| **SLI / SLO / SLA** | Service Level Indicator (measured metric), Objective (internal target, e.g., 99.9% < 30s), and Agreement (contractual commitment). |
| **Outbox Pattern** | Writing domain state changes and event records atomically inside the same OLTP transaction, then streaming events via CDC to guarantee consistency. |

---

## Part 4: Curated Official Learning Resources

* **Distributed Systems & Architecture:** *Designing Data-Intensive Applications* (Martin Kleppmann) & [Google SRE Book](https://sre.google/sre-book/table-of-contents/)
* **Messaging & Streaming:** [Apache Kafka Documentation](https://kafka.apache.org/documentation/) | [Apache Flink Official Docs](https://nightlies.apache.org/flink/flink-docs-stable/) | [Debezium Documentation](https://debezium.io/documentation/)
* **Analytical Storage & Lakehouse:** [ClickHouse Documentation](https://clickhouse.com/docs) | [Apache Iceberg Documentation](https://iceberg.apache.org/docs/latest/) | [Apache Parquet Specification](https://parquet.apache.org/docs/)
* **Databases & SQL:** [PostgreSQL Official Docs](https://www.postgresql.org/docs/current/) | [SQL Server Architecture Guide](https://learn.microsoft.com/en-us/sql/relational-databases/)
* **Cloud-Native & Observability:** [Kubernetes Documentation](https://kubernetes.io/docs/home/) | [KEDA Docs](https://keda.sh/docs/) | [Prometheus & PromQL Docs](https://prometheus.io/docs/prometheus/latest/querying/basics/)

---

**Navigation:** [← Chapter 021: Exercises & Case Studies](../021_Exercises_and_Case_Studies/021_Exercises_and_Case_Studies_English.md) | [Course Index →](../README_English.md)
