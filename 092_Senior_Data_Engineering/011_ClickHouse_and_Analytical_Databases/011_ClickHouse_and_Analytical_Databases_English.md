# Chapter 011 — ClickHouse and Analytical Databases: Internals and Production Mastery

> **Navigation:** [فارسی (Persian)](./011_ClickHouse_and_Analytical_Databases_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Explain why **columnar storage**, **vectorized execution**, and **SIMD** instructions let ClickHouse scan billions of rows per second on commodity hardware.
- Select the right engine in the **MergeTree family** (`MergeTree`, `ReplacingMergeTree`, `SummingMergeTree`, `AggregatingMergeTree`, `CollapsingMergeTree`, `ReplicatedMergeTree`, `Distributed`).
- Design optimal `ORDER BY` sorting keys, **Sparse Primary Indexes** (8,192-row granules), `PARTITION BY` clauses, **Data Skipping Indexes**, and **Compression Codecs**.
- Build real-time incremental **Materialized Views**, configure **TTL & Tiered Storage**, follow **batch / async ingestion best practices**, and avoid `FINAL` / `ALTER UPDATE` performance cliffs.
- Profile queries systematically using `EXPLAIN`, `system.query_log`, and `system.parts`.

### Prerequisites
- Stream processing concepts and real-time sinks from [Chapter 010](../010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_English.md).

---

## 2. Core Concepts & Internals

### 2.1 Columnar Storage, Vectorized Execution, and SIMD
Row-oriented OLTP databases store all columns of a row together on disk—great for `SELECT * WHERE id = 42`, terrible for `AVG(cpu_temp) WHERE ts >= now() - INTERVAL 7 DAY` because the engine must read every unused column.
**ClickHouse** stores each column in its own compressed file (`.bin`) + mark file (`.mrk2`):
- **I/O Pruning:** Queries touch **only** the referenced columns.
- **High Compression:** Identical data types stored contiguously compress 5x–20x better than mixed row pages.
- **Vectorized Execution & SIMD:** Instead of row-by-row volcano loops, ClickHouse operates on contiguous column arrays (blocks of thousands of values) using CPU **SIMD** registers (`AVX2` / `AVX-512`), maximizing L1/L2 cache locality and minimizing virtual function dispatch overhead.

### 2.2 MergeTree Engine Family

| Engine | Primary Purpose & Background Merge Behavior | Typical Production Use Case |
| :--- | :--- | :--- |
| **`MergeTree`** | Core append-only LSM-like engine; sorts inserted parts by `ORDER BY` and merges parts asynchronously in background. | Raw immutable telemetry, logs, clickstreams. |
| **`ReplacingMergeTree([ver])`** | Deduplicates rows sharing the same `ORDER BY` key during background merges (keeping highest `ver` or latest row). | CDC mirrors from Postgres/MySQL, entity state tables. |
| **`SummingMergeTree`** | Sums numeric non-key columns for rows sharing the same `ORDER BY` key during merges. | Simple counter/revenue rollups. |
| **`AggregatingMergeTree`** | Merges intermediate `AggregateFunction(...)` states (`uniqState`, `quantilesState`, `avgState`). | Materialized View targets for exact/approximate rollups. |
| **`CollapsingMergeTree(sign)`** | Cancels pairs of rows with identical sort keys and opposite `sign` (`+1` / `-1`). | High-throughput mutable accounting/state updates without mutations. |
| **`Replicated*MergeTree`** | Replicates parts across nodes using ClickHouse Keeper (Raft) or ZooKeeper; enables HA & deduplicated inserts. | **Mandatory** for all production clusters. |
| **`Distributed`** | Logical proxy table routing queries (scatter-gather) and writes across multiple shards. | Multi-shard horizontal scaling. |

### 2.3 Sparse Primary Index, Sorting Key (`ORDER BY`), and `PARTITION BY`
Unlike B-Tree row indexes that point to every single row, ClickHouse maintains a tiny **Sparse Primary Index** (`primary.idx`) residing entirely in RAM with **1 entry per Granule** (default `index_granularity = 8192` rows):

```text
Part Directory on Disk (Sorted by ORDER BY: (tenant_id, device_id, event_ts)):
  primary.idx (in RAM):  [Granule 0: (t1, d01, 10:00)] -> [Granule 1: (t1, d09, 10:05)] -> ...
                             |                               |
  data.mrk2 (offsets):   byte offset in .bin             byte offset in .bin
                             |                               |
  cpu_temp.bin (disk):   [Compressed Block: 8192 values] [Compressed Block: 8192 values]
```

- **Sorting Key (`ORDER BY`) Golden Rule:** Order columns from **lowest cardinality to highest cardinality**, prioritizing the most frequent `WHERE` equality filters first, and placing the timestamp **last** (e.g., `ORDER BY (tenant_id, region, device_id, event_ts)`). Putting `event_ts` first ruins pruning for single-device lookups!
- **`PARTITION BY` Rule:** Partitioning is a **data-lifecycle and drop/TTL mechanism**, NOT a query speedup trick. Partition coarsely (e.g., `toYYYYMM(event_ts)` or `toYYYYMMDD(event_ts)` for massive streams). Keeping `10–100` active partitions is ideal; partitioning by `device_id` or `toStartOfMinute(ts)` explodes disk directories and triggers `Too many parts (300)` insert failures!

### 2.4 Data Skipping Indexes & Compression Codecs
- **Data Skipping Indexes:** Secondary per-granule metadata evaluated after primary index pruning:
  - `minmax`: Stores min/max per N granules (great for secondary timestamps or numeric thresholds).
  - `set(max_rows)`: Tracks distinct values per block (great for low-cardinality columns not in `ORDER BY`).
  - `bloom_filter(0.01)` / `ngrambf_v1`: Fast membership checks for high-cardinality UUIDs, trace IDs, or substring search.
- **Compression Codecs:**
  - `LZ4` *(default)*: Fastest decompression, moderate ratio.
  - `ZSTD(1..3)`: Significantly smaller disk footprint with modest CPU overhead (sweet spot for cold/warm data).
  - `Delta` / `DoubleDelta` + `ZSTD`: Ideal for monotonically increasing timestamps (`DateTime64`).
  - `Gorilla` + `ZSTD`: XOR floating-point delta encoding for slowly changing `Float64` sensor readings (`cpu_temp_c`).
  - `T64` + `ZSTD`: Bit-transposed encoding for bounded integers.
  - `LowCardinality(String)`: Dictionary-encodes string columns with `< 100K` distinct values (e.g., `region`, `status_code`), cutting RAM/disk usage dramatically.

### 2.5 Materialized Views, TTL, Ingestion, and `FINAL` / Mutation Costs
- **Materialized Views (Incremental Triggers):** In ClickHouse, a Materialized View is **not** a scheduled refresh—it is an **INSERT trigger** that computes partial aggregations only on each newly inserted block and writes intermediate states into an `AggregatingMergeTree` target table in real time.
- **TTL & Tiered Storage:** Define `TTL event_ts + INTERVAL 14 DAY TO VOLUME 'warm_s3', event_ts + INTERVAL 365 DAY DELETE` to move aging parts automatically from NVMe to S3 and drop expired partitions cleanly.
- **Ingestion Best Practices:** Never insert 1 row per HTTP/TCP request! Batch **10,000–100,000+ rows per INSERT** (1–5 inserts/sec per table). If upstream microservices must send small payloads, enable `async_insert = 1` + `wait_for_async_insert = 1` so ClickHouse buffers and flushes merged batches server-side.
- **Kafka Table Engine Caveat:** ClickHouse's built-in `ENGINE = Kafka` is simple for small setups, but lacks Flink's rich stateful processing, schema evolution flexibility, and nuanced error/DLQ handling; in high-scale production, prefer **Kafka -> Flink / Vector / ClickHouse Kafka Connect -> ClickHouse**.
- **`FINAL` & Mutations (`ALTER TABLE UPDATE/DELETE`):** Because MergeTree deduplication is asynchronous, `SELECT ... FROM tbl FINAL` forces query-time merge across parts (higher CPU/RAM, though significantly improved in ClickHouse 24+). Heavy `ALTER TABLE ... UPDATE/DELETE` rewrites entire data parts on disk—design append-only schemas or `ReplacingMergeTree` instead.

---

## 3. Production Configurations & Code Examples

### 3.1 Production Telemetry Table with Codecs, Skipping Index, and Tiered TTL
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

### 3.2 Real-Time Incremental Materialized View (`AggregatingMergeTree`)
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

### 3.3 Query Profiling & Parts Health Diagnostics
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

## 4. Common Mistakes & Pitfalls

1. **Row-by-Row Inserts Triggering `Too many parts`:** Firing 500 single-row `INSERT` calls/sec creates 500 tiny parts/sec, overwhelming background merges until ClickHouse rejects writes. Batch inserts or enable `async_insert=1`.
2. **Putting High-Cardinality `event_ts` First in `ORDER BY`:** Placing `ORDER BY (event_ts, device_id)` forces full-range scans when filtering a specific `device_id` over 30 days. Always lead with equality-filtered low/medium-cardinality dimensions.
3. **Expecting `ReplacingMergeTree` to Deduplicate Synchronously:** Duplicates remain visible until background merges run unless you query with `FINAL` or aggregate with `argMax(col, version)`.
4. **Over-Partitioning (`PARTITION BY device_id` or `toStartOfHour(ts)`):** Creates thousands of tiny parts, bloats ClickHouse Keeper metadata, and slows down queries that scan across partitions.
5. **Using `ALTER TABLE UPDATE/DELETE` Like PostgreSQL:** Mutations are heavy asynchronous full-part rewrites. Never use them for real-time OLTP-style row updates.

---

## 5. Hands-on Exercise

### Benchmark Columnar OLAP vs Row OLTP & Inspect Granule Pruning
1. Run the columnar vs row-store benchmark script in [005_columnar_olap_vs_row_oltp.py](../examples/005_columnar_olap_vs_row_oltp.py) to measure scan speed, I/O volume, and compression ratio differences between row-oriented and columnar storage:
   ```bash
   python ../examples/005_columnar_olap_vs_row_oltp.py
   ```
2. Inspect and execute the ClickHouse schema initialization script in [001_init_telemetry.sql](../lab/clickhouse/001_init_telemetry.sql) against the local ClickHouse container.
3. **Acceptance Criteria:**
   - Run `EXPLAIN indexes = 1` on a query filtering by the leading `ORDER BY` key vs a query filtering only on a trailing column, and compare the number of **Selected Granules / Total Granules**.
   - Compare on-disk size (`system.columns`) of a `Float64` column using default `LZ4` vs `CODEC(Gorilla, ZSTD(1))`.
   - Verify that inserting a batch of 50,000 rows into the raw table automatically populates the `AggregatingMergeTree` rollup table via the Materialized View without running any external batch job.

---

## 6. Official Documentation References

- ClickHouse MergeTree Engine Family: https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/mergetree
- Understanding Primary Keys & Sparse Indexes: https://clickhouse.com/docs/en/optimize/sparse-primary-indexes
- Data Skipping Indexes & Compression Codecs: https://clickhouse.com/docs/en/optimize/skipping-indexes
- Incremental Materialized Views Guide: https://clickhouse.com/docs/en/materialized-view/incremental-materialized-view
- ClickHouse Asynchronous Inserts & Batching Best Practices: https://clickhouse.com/docs/en/optimize/asynchronous-inserts

---

> **Previous:** [Chapter 010 — Apache Flink and Stream Processing](../010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_English.md) | **Next:** [Chapter 012 — PostgreSQL and SQL Server in Data Platforms](../012_PostgreSQL_and_SQL_Server_in_Data_Platforms/012_PostgreSQL_and_SQL_Server_in_Data_Platforms_English.md)
