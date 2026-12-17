# Chapter 013: Large-Scale Telemetry and Time-Series Data

> **Navigation:** [Persian Version (نسخه فارسی)](./013_Large_Scale_Telemetry_and_Time_Series_Data_Persian.md) | [Course Index](../README_English.md) | [Running the Lab](../RUNNING_English.md)

---

## Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Classify high-volume telemetry workloads (metrics, structured logs, distributed traces, clickstreams, and IoT sensor feeds) and design storage schemas tailored to append-only time-series access patterns.
- Diagnose and eliminate **high-cardinality label explosion** before it causes OOM crashes, inverted index bloat, and query latency degradation.
- Architect **multi-resolution downsampling pipelines** (`1s -> 1m -> 1h -> 1d`) paired with tiered retention policies and automated TTLs.
- Select and tune specialized time-series compression codecs (`Delta`, `DoubleDelta`, `Gorilla`, `T64`, `ZSTD`) to achieve 10x–40x storage reduction without sacrificing scan throughput.
- Handle **out-of-order**, **late-arriving events**, and **producer clock skew** deterministically across ingestion and analytical serving layers.
- Evaluate **ClickHouse**, **TimescaleDB**, **InfluxDB**, and **Prometheus** based on cardinality tolerance, query concurrency, retention horizon, and operational overhead.

### Prerequisites
- Familiarity with columnar storage and MergeTree fundamentals (Chapter 011) and relational indexing/partitioning (Chapter 012).
- Understanding of event-time vs. processing-time semantics in streaming systems.
- Reference workspace files: [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl) and [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql).

---

## Core Concepts & Internals

### 1. Telemetry Data Shapes & Append-Only Workloads
Telemetry platforms ingest continuous, immutable streams of timestamped observations. Unlike OLTP workloads dominated by random point updates, telemetry is **99%+ append-only**, heavily skewed toward **recent time ranges** ("hot tail"), and queried via range scans, grouped aggregations, and percentile calculations.

| Data Shape | Typical Payload | Primary Access Pattern | Cardinality Risk | Storage Challenge |
| :--- | :--- | :--- | :--- | :--- |
| **Metrics** | `(timestamp, metric_name, labels{}, float64)` | Time-bucketed aggregations (`avg`, `p99`, `rate`) | **Very High** (unbounded tag values) | Series index RAM overhead |
| **Structured Logs** | JSON events (`ts`, `service`, `level`, `msg`, `trace_id`) | Full-text / keyword search + error grouping | **Extreme** (`request_id`, `user_id`) | High raw byte volume |
| **Distributed Traces** | Spans (`trace_id`, `span_id`, `parent_id`, `duration_us`) | Point lookup by `trace_id` + latency heatmaps | **Extreme** (unique IDs per request) | Join/reconstruction of span trees |
| **Clickstreams / Product Events** | User interactions (`event_ts`, `session_id`, `page`, `props`) | Funnel analysis, retention cohorts, DAU/MAU | **High** (`session_id`, `device_id`) | Schema drift & late mobile bursts |
| **IoT / Industrial Sensors** | High-frequency telemetry (`device_id`, `ts`, `temp`, `rpm`) | Anomaly detection, device twins, rollups | **Medium-High** (millions of devices) | Out-of-order bursts after offline sync |

### 2. The High-Cardinality Problem (Label Explosion)
In traditional inverted-index time-series databases (such as Prometheus or older TSM-based engines), every unique combination of `(metric_name, label_key=label_value)` creates a distinct **time series** tracked in memory:

$$\text{Total Active Series} = \prod_{i=1}^{k} \text{Cardinality}(\text{label}_i)$$

If a metric has `100 services x 50 endpoints x 10 status_codes x 1,000,000 user_ids`, you suddenly generate **50 billion series**, causing instant **index memory blowup**, slow WAL replays, and compaction storms.

**Architectural mitigations:**
1. **Strict Label Hygiene:** Never place unbounded identifiers (`user_id`, `order_id`, `trace_id`, `ip_address`) into Prometheus metric labels; route those to logs, traces, or wide columnar tables (ClickHouse).
2. **Columnar Ordering Over Inverted Indexes:** Engines like ClickHouse avoid per-series in-memory maps by sorting blocks on disk using a coarse primary key (`ORDER BY (service_name, metric_name, toStartOfHour(event_time), event_time)`), tolerating billions of distinct IDs with flat RAM overhead.
3. **Pre-Aggregation & Exemplars:** Keep metrics low-cardinality and attach a sampled `trace_id` **exemplar** to histogram buckets for drill-down into high-cardinality trace storage.

### 3. Multi-Resolution Downsampling & Tiered Retention Architecture
Storing 1-second raw telemetry for 3 years is economically unsustainable and slows multi-month dashboards. Production platforms implement **progressive rollups** and **TTL-driven lifecycle tiers**:

```text
+--------------------+     +-----------------------+     +-------------------------------------+
| Producers / Agents | --> | Kafka / Redpanda Bus  | --> | Raw Telemetry Table (1s granularity)|
| (OTel, IoT, SDKs)  |     | (Event-Time Stream)   |     | Hot NVMe | TTL: 7 days              |
+--------------------+     +-----------------------+     +------------------+------------------+
                                                                            |
                                           Materialized Views (Incremental) |
                        +---------------------------------------------------+------------------+
                        v                                                   v                  |
         +------------------------------+                   +-------------------------------+  |
         | Rollup 1m (AggregatingMT)    |                   | Rollup 1h (AggregatingMT)     |  |
         | Warm SSD | TTL: 90 days      |                   | Cold S3 / Object | TTL: 2 yrs |  |
         +------------------------------+                   +---------------+---------------+  |
                                                                            |                  |
                                                                            v                  |
                                                            +-------------------------------+  |
                                                            | Rollup 1d (Executive KPIs)    |  |
                                                            | Cold Object | TTL: 5+ yrs     |  |
                                                            +-------------------------------+  |
                                                                                               |
         [Bad / Corrupt / Future-Skewed Events] ---> Dead Letter Queue (DLQ) <-----------------+
```

> **Critical Rule for Rollups:** Never average pre-computed averages (`avg(avg_1m)` is mathematically wrong when bucket counts differ). Always store **additive or mergeable aggregate states** (`sum`, `count`, `min`, `max`, `uniqState` / HyperLogLog, `quantileTDigestState` / DDSketch).

### 4. Specialized Time-Series Compression Codecs
General-purpose compression (`LZ4`, `ZSTD`) works well on strings and JSON, but numeric timestamps and smoothly varying sensor metrics compress dramatically better when paired with **encoding + compression pipelines**:

- **`Delta`:** Stores the difference between consecutive values ($v_i - v_{i-1}$). Ideal for monotonically increasing counters or regular timestamps.
- **`DoubleDelta`:** Stores the delta-of-deltas ($(v_i - v_{i-1}) - (v_{i-1} - v_{i-2})$). For constant-interval timestamps (e.g., every 1,000 ms), the second derivative is `0`, shrinking 64-bit timestamps to a few bits per row.
- **`Gorilla` (XOR encoding):** Pioneered by Facebook's Gorilla TSDB for IEEE-754 floating-point values. Consecutive floats (e.g., CPU load `42.12`, `42.15`) share identical sign, exponent, and leading mantissa bits; XOR yields mostly zeros, encoded in minimal bits.
- **`T64`:** Bit-packs integer deltas into 64-value blocks, stripping leading zero bits while remaining SIMD-friendly.
- **Chained Codecs:** Combining specialized encoders with `ZSTD(1..3)` (e.g., `CODEC(DoubleDelta, ZSTD(1))` for timestamps, `CODEC(Gorilla, ZSTD(1))` for gauges) routinely achieves **15x–35x compression** while preserving fast decompression.

### 5. Out-of-Order Events, Late Arrivals, and Clock Skew
Distributed producers cannot be trusted to deliver events in strict timestamp order:
- **Network retries & mobile offline buffering** produce late events arriving minutes or days after `event_time`.
- **Clock skew** (unsynchronized NTP on IoT devices or client browsers) creates events stamped in the future or far past.

**Production handling rules:**
1. **Store dual timestamps:** Always persist both `event_time` (domain occurrence) and `ingest_time` (server receipt timestamp) so SLA freshness and drift (`ingest_time - event_time`) are auditable.
2. **Quarantine impossible timestamps:** Reject or route to DLQ events where `event_time > ingest_time + 5 minutes` (future skew) or older than the business lateness threshold.
3. **Partition by `event_time` safely:** Limit partition granularity (e.g., `toYYYYMM(event_time)` or `toYYYYMMDD(event_time)`) so late events do not explode active partition counts and trigger `Too many parts` errors.
4. **Use watermarks + allowed lateness** in Flink (see Chapter 010) and idempotent `AggregatingMergeTree` merges in ClickHouse so late batches seamlessly merge into existing rollup buckets.

### 6. Engine Comparison: ClickHouse vs. TimescaleDB vs. InfluxDB vs. Prometheus

| Dimension | ClickHouse | TimescaleDB (PostgreSQL) | InfluxDB (v3 / IOx) | Prometheus |
| :--- | :--- | :--- | :--- | :--- |
| **Core Storage Engine** | Columnar MergeTree + custom codecs | Row-oriented PG Hypertables + columnar compression | Apache Arrow / Parquet object store | Local TSDB blocks + inverted index |
| **High-Cardinality Support** | **Excellent** (billions of distinct IDs) | **Good** (with proper B-tree/segmentby tuning) | **Good** (v3 Parquet fixes v1/v2 TSM limits) | **Poor** (strictly for low-cardinality ops metrics) |
| **Query Language** | Full analytical SQL + time-series functions | Full PostgreSQL SQL + `time_bucket` / joins | SQL & InfluxQL | PromQL (purpose-built for alerting/rates) |
| **Ingestion Throughput** | Millions of rows/sec per node (batched) | Hundreds of thousands of rows/sec | High (Arrow Flight / Line Protocol) | Pull-based scrape (millions of samples/sec) |
| **Best Fit Use Case** | Unified logs, traces, clickstreams, high-card metrics | Mixed relational + time-series apps, PG ecosystem | Dedicated IoT & real-time telemetry analytics | Infrastructure/K8s monitoring & real-time alerting |

---

## Production Examples & Configurations

### 1. Inspecting Sample Telemetry Events
Examine the workspace sample payload in [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl). Each record carries event/ingest timestamps, service metadata, numeric readings, and high-cardinality identifiers:

```json
{
  "event_id": "evt-9f81a2c4",
  "event_time": "2026-03-14T10:15:02.120Z",
  "ingest_time": "2026-03-14T10:15:02.410Z",
  "tenant_id": "tenant_042",
  "service_name": "checkout-api",
  "region": "eu-central-1",
  "metric_name": "http_request_duration_ms",
  "metric_value": 142.75,
  "status_code": 200,
  "device_id": "dev-881293",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### 2. ClickHouse Telemetry Schema with Codecs, TTL, and 1-Minute Rollup
This production DDL mirrors and extends [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql), demonstrating optimal column ordering, chained codecs, TTL retention, and an incremental `AggregatingMergeTree` rollup:

```sql
-- Raw high-granularity telemetry table (hot tier, 7-day retention)
CREATE TABLE IF NOT EXISTS telemetry.raw_events (
    event_id      String CODEC(ZSTD(1)),
    event_time    DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    ingest_time   DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    tenant_id     LowCardinality(String),
    service_name  LowCardinality(String),
    region        LowCardinality(String),
    metric_name   LowCardinality(String),
    metric_value  Float64 CODEC(Gorilla, ZSTD(1)),
    status_code   UInt16 CODEC(T64, ZSTD(1)),
    device_id     String CODEC(ZSTD(1)),
    trace_id      FixedString(32) CODEC(ZSTD(1))
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(event_time)
ORDER BY (tenant_id, service_name, metric_name, toStartOfHour(event_time), event_time)
TTL toDateTime(event_time) + INTERVAL 7 DAY DELETE
SETTINGS index_granularity = 8192, ttl_only_drop_parts = 1;

-- 1-minute downsampled rollup table (warm tier, 90-day retention)
CREATE TABLE IF NOT EXISTS telemetry.metrics_1m_rollup (
    bucket_1m        DateTime('UTC') CODEC(DoubleDelta, ZSTD(1)),
    tenant_id        LowCardinality(String),
    service_name     LowCardinality(String),
    metric_name      LowCardinality(String),
    sample_count     AggregateFunction(count, UInt64),
    value_sum        AggregateFunction(sum, Float64),
    value_min        AggregateFunction(min, Float64),
    value_max        AggregateFunction(max, Float64),
    p95_latency      AggregateFunction(quantileTDigest(0.95), Float64),
    unique_devices   AggregateFunction(uniqCombined, String)
)
ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(bucket_1m)
ORDER BY (tenant_id, service_name, metric_name, bucket_1m)
TTL bucket_1m + INTERVAL 90 DAY DELETE;

-- Materialized View triggered automatically on every inserted raw block
CREATE MATERIALIZED VIEW IF NOT EXISTS telemetry.mv_raw_to_1m_rollup
TO telemetry.metrics_1m_rollup AS
SELECT
    toStartOfMinute(event_time) AS bucket_1m,
    tenant_id,
    service_name,
    metric_name,
    countState(toUInt64(1)) AS sample_count,
    sumState(metric_value) AS value_sum,
    minState(metric_value) AS value_min,
    maxState(metric_value) AS value_max,
    quantileTDigestState(0.95)(metric_value) AS p95_latency,
    uniqCombinedState(device_id) AS unique_devices
FROM telemetry.raw_events
GROUP BY bucket_1m, tenant_id, service_name, metric_name;
```

### 3. Querying Mergeable Rollups Correctly & Detecting Clock Skew
```sql
-- Query 1-hour aggregates safely from the 1-minute rollup using *Merge combinators
SELECT
    toStartOfHour(bucket_1m) AS bucket_1h,
    service_name,
    countMerge(sample_count) AS total_requests,
    round(sumMerge(value_sum) / countMerge(sample_count), 2) AS exact_avg_ms,
    round(quantileTDigestMerge(0.95)(p95_latency), 2) AS approx_p95_ms,
    uniqCombinedMerge(unique_devices) AS active_devices
FROM telemetry.metrics_1m_rollup
WHERE tenant_id = 'tenant_042'
  AND metric_name = 'http_request_duration_ms'
  AND bucket_1m >= now() - INTERVAL 24 HOUR
GROUP BY bucket_1h, service_name
ORDER BY bucket_1h DESC;

-- Audit clock skew and late arrivals over the last hour
SELECT
    service_name,
    count() AS events,
    countIf(event_time > ingest_time + INTERVAL 5 SECOND) AS future_skewed_events,
    quantileExact(0.99)(dateDiff('millisecond', event_time, ingest_time)) AS p99_ingest_lag_ms
FROM telemetry.raw_events
WHERE ingest_time >= now() - INTERVAL 1 HOUR
GROUP BY service_name;
```

### 4. Inspecting Compression Ratios Per Column
```sql
-- Verify codec effectiveness in production ClickHouse clusters
SELECT
    column,
    type,
    formatReadableSize(sum(column_data_uncompressed_bytes)) AS uncompressed,
    formatReadableSize(sum(column_data_compressed_bytes)) AS compressed,
    round(sum(column_data_uncompressed_bytes) / nullIf(sum(column_data_compressed_bytes), 0), 2) AS ratio
FROM system.parts_columns
WHERE database = 'telemetry' AND table = 'raw_events' AND active = 1
GROUP BY column, type
ORDER BY sum(column_data_compressed_bytes) DESC;
```

---

## Common Mistakes & Pitfalls

1. **Averaging Averages or Percentiles Across Rollups:** Computing `AVG(p95_1m)` over 1-minute summaries produces wildly inaccurate SLAs. Always persist mergeable sketch states (`quantileTDigestState`, `DDSketch`, or `sum` + `count`).
2. **Putting `event_time` First in the Primary Key:** Setting `ORDER BY (event_time, service_name)` forces full time-range scans when filtering a single tenant or service. Place low-to-medium cardinality filter columns first (`tenant_id, service_name, metric_name`) and time columns last.
3. **Partitioning Too Finely (Per Hour or Per Tenant):** Creating thousands of tiny partitions causes `Too many parts` exceptions and severe ZooKeeper/Keeper metadata contention. Partition by day or month, never by high-cardinality dimensions.
4. **Row-by-Row Inserts into Columnar Engines:** Sending single-event HTTP `INSERT` calls to ClickHouse destroys merge performance. Always batch 10,000–100,000 rows per flush (or enable `async_insert=1` with controlled wait timeouts).
5. **Forgetting `ttl_only_drop_parts = 1`:** Without part-level TTL drops, ClickHouse rewrites partial data blocks to delete expired rows, triggering massive background I/O spikes. Align partition granularity with TTL expiration windows.
6. **Allowing Unbounded Labels in Prometheus:** Exporting `customer_id` or `url_path` with raw UUIDs as Prometheus labels rapidly exhausts RAM and destabilizes alerting across the entire cluster.

---

## Hands-on Exercise

### Objective
Build, populate, and benchmark a multi-tier telemetry ingestion and downsampling pipeline using [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql) and [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl).

### Tasks
1. Start the lab stack (see [`../RUNNING_English.md`](../RUNNING_English.md)) and apply [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql).
2. Write a short Python loader script that generates 200,000 synthetic events modeled on [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl), including 2% late-arriving events (30 minutes old) and 0.5% future-skewed events (`+10 minutes`), and inserts them in batches of 20,000 rows.
3. Add a 1-hour rollup table (`telemetry.metrics_1h_rollup`) and Materialized View downstream of `telemetry.metrics_1m_rollup` using `*MergeState` combinators.
4. Compare storage compression ratios between default `LZ4` and `DoubleDelta/Gorilla + ZSTD(1)` using `system.parts_columns`.
5. Write an audit query that isolates future-skewed records and compares `exact_avg_ms` between `raw_events` and `metrics_1m_rollup`.

### Acceptance Criteria
- Batch ingestion of 200,000 rows completes in under 5 seconds with zero `Too many parts` warnings.
- `event_time` achieves at least **10x** compression ratio with `CODEC(DoubleDelta, ZSTD(1))`.
- The difference between `avg(metric_value)` on `raw_events` and `sumMerge(value_sum) / countMerge(sample_count)` on `metrics_1m_rollup` is `< 0.0001`.
- Clock-skew audit query accurately flags 100% of injected future-skewed rows.

---

## Official Documentation References
- [ClickHouse Column Compression Codecs](https://clickhouse.com/docs/en/sql-reference/statements/create/table#column_compression_codec)
- [ClickHouse TTL for Columns and Tables](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/mergetree#table_engine-mergetree-ttl)
- [ClickHouse AggregatingMergeTree & Materialized Views](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/aggregatingmergetree)
- [TimescaleDB Hypertables & Continuous Aggregates](https://docs.timescale.com/use-timescale/latest/continuous-aggregates/)
- [Prometheus Metric and Label Naming Best Practices](https://prometheus.io/docs/practices/naming/)
- [Facebook Gorilla: A Fast, Scalable, In-Memory Time Series Database (VLDB Paper)](https://www.vldb.org/pvldb/vol8/p1816-teller.pdf)

---

> **Prev:** [Chapter 012: PostgreSQL and SQL Server in Data Platforms](../012_PostgreSQL_and_SQL_Server_in_Data_Platforms/012_PostgreSQL_and_SQL_Server_in_Data_Platforms_English.md) | **Next:** [Chapter 014: Data Quality, Reliability, and Governance](../014_Data_Quality_Reliability_and_Governance/014_Data_Quality_Reliability_and_Governance_English.md)
