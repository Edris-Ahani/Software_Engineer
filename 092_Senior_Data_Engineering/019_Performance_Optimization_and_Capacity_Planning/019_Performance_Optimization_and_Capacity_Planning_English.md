# Chapter 019: Performance Optimization and Capacity Planning

[فارسی (Persian)](./019_Performance_Optimization_and_Capacity_Planning_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. End-to-End Bottleneck Methodology

Optimizing a data platform at a single layer in isolation often shifts the bottleneck downstream or causes cascading instability (for example, speeding up a Kafka producer before tuning ClickHouse insert batching triggers `Too many parts`). Senior data engineers treat performance as an **end-to-end queuing system** and diagnose bottlenecks **from sink back to source**.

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

### The Sink-to-Source Triage Framework (USE + RED)

| Layer | Primary Saturation Signal (USE) | Throughput / Latency Signal (RED) | Typical Root Cause |
| :--- | :--- | :--- | :--- |
| **Analytical DB (ClickHouse)** | Disk I/O saturation, merge pool queue, RAM > 80% | Insert latency spikes, `Too many parts`, slow `SELECT` | Small micro-batches, poor `ORDER BY` key, high-cardinality `GROUP BY` |
| **Stream Processor (Flink)** | `isBackPressured = 1`, RocksDB disk IOPS, GC pauses | Checkpoint alignment time, end-to-end event lag | Hot keys (data skew), undersized managed memory, synchronous external calls |
| **Message Broker (Kafka)** | Disk utilization > 70%, Page Cache miss rate, NIC saturation | Produce/fetch latency, consumer lag growth | Too few partitions, uncompressed payloads, excessive `acks=all` round trips without batching |
| **Source / Ingestion (Python / CDC)** | Source DB WAL bloat, CPU/RAM spikes in ETL pods | Extraction EPS below target, retry rate | Row-by-row queries, missing pagination index, loading full datasets into memory |

> **Golden Rule:** Never increase upstream concurrency while downstream backpressure is active. Fix the slowest sink first, verify headroom, then scale upstream.

---

## 2. Concrete Capacity Planning Math (Worked Example)

Assume a production telemetry platform with the following baseline requirements:

* **Average ingress rate:** `50,000 events/sec` (EPS)
* **Peak burst rate (3x):** `150,000 events/sec`
* **Average raw JSON payload:** `1,200 bytes` (`1.2 KB`)
* **Serialized Protobuf + Zstd payload:** `360 bytes` (effective compression ratio $\approx 3.33\times$)
* **Kafka retention:** `7 days` (`604,800 seconds`), `replication.factor = 3`
* **Flink stateful window:** `1-hour` tumbling/sliding aggregation across `2,000,000` active keys
* **ClickHouse hot retention:** `90 days` raw events + `365 days` 1-minute rollups

### 2.1 Ingestion Bandwidth & EPS Sizing

```text
Average Raw Throughput  = 50,000 EPS * 1,200 B   = 60.0 MB/s  (~480 Mbps)
Peak Raw Throughput     = 150,000 EPS * 1,200 B  = 180.0 MB/s (~1.44 Gbps)

Average Wire (Protobuf+Zstd) = 50,000 * 360 B    = 18.0 MB/s  (~144 Mbps)
Peak Wire (Protobuf+Zstd)    = 150,000 * 360 B   = 54.0 MB/s  (~432 Mbps)
```

Account for **replication traffic** (`RF = 3` adds `2x` inter-broker traffic) and **consumer fan-out** (`C` independent consumer groups, e.g., Flink + Iceberg archiver = `2` consumers):

```text
Total Broker Network (Peak) = Ingress * (1 + (RF - 1) + Consumer_Groups)
                            = 54 MB/s * (1 + 2 + 2)
                            = 270 MB/s (~2.16 Gbps aggregate across brokers)
```

### 2.2 Kafka Storage Capacity Formula

$$\text{Storage}_{\text{total}} = R_{\text{disk}} \times T_{\text{retention}} \times RF \times (1 + O_{\text{index}}) \times \frac{1}{U_{\text{max}}}$$

Where:
* $R_{\text{disk}}$ = sustained compressed bytes/sec written to broker disk (`18.0 MB/s` average; budget `1.25x` for daily bursts = `22.5 MB/s`)
* $T_{\text{retention}}$ = `7 * 86,400 = 604,800 s`
* $RF$ = `3`
* $O_{\text{index}}$ = `0.15` (15% for `.index`, `.timeindex`, transaction logs, and filesystem metadata)
* $U_{\text{max}}$ = `0.70` (keep Kafka disks below 70% utilization to preserve OS page cache and prevent log segment stalls)

```text
Raw Retained Data   = 22.5 MB/s * 604,800 s = 13,608,000 MB (~13.61 TB)
With Replication 3x = 13.61 TB * 3          = 40.82 TB
With 15% Overhead   = 40.82 TB * 1.15       = 46.95 TB
At 70% Max Disk     = 46.95 TB / 0.70       = 67.07 TB total cluster storage
```

With **6 brokers** (NVMe SSDs), each broker needs `67.07 TB / 6 ≈ 11.2 TB` (provision `12 TB` or `16 TB` per broker).

### 2.3 Kafka Partition Count Sizing

$$P = \max\left(\left\lceil \frac{T_{\text{peak}}}{P_{\text{prod}}} \right\rceil,\; \left\lceil \frac{T_{\text{peak}}}{P_{\text{cons}}} \right\rceil,\; N_{\text{parallel}}\right)$$

* Target peak throughput $T_{\text{peak}}$ = `54 MB/s` (`150,000 EPS`)
* Single partition producer throughput $P_{\text{prod}}$ = `10 MB/s` (safe baseline with `acks=all`, batching)
* Single partition consumer throughput $P_{\text{cons}}$ = `5 MB/s` (`~14,000 EPS` per Flink subtask doing stateful enrichment)
* Future growth headroom (`2x` traffic without repartitioning breaking key ordering):

```text
By Producer: ceil(54 / 10) = 6 partitions
By Consumer: ceil(54 / 5)  = 11 partitions
With 2x Growth Headroom    = 24 partitions (divisible by 2, 3, 4, 6, 8, 12, 24)
```

> **Rule of Thumb:** Choose partition counts that are highly composite numbers (`12`, `24`, `36`, `48`, `60`, `96`) so consumer scaling distributes partitions evenly. Keep total partitions per Kafka broker `< 4,000` (and leaders `< 1,000`–`2,000`).

### 2.4 Flink Parallelism & RocksDB State Sizing

Assume `2,000,000` active keys in a 1-hour window, where each serialized key + accumulator value in RocksDB is `256 bytes`:

```text
Logical State Size    = 2,000,000 * 256 B  = 512 MB (0.51 GB)
RocksDB Disk Footprint (LSM Space Amplification ~2.0x + Write Buffer/WAL):
                      = 0.51 GB * 2.5      = ~1.28 GB total active state
Across Parallelism 12 = ~107 MB state per TaskManager slot
```

If we add a 24-hour deduplication window with `100,000,000` distinct event IDs (`64 B` each):

```text
Logical Dedup State   = 100M * 64 B        = 6.4 GB
RocksDB Disk (2.5x)   = 16.0 GB across cluster -> ~1.33 GB per slot (at P=12)
Managed Memory Target = 30%-40% of hot working set for RocksDB Block Cache + Write Buffers
                      = ~6-8 GB aggregate managed memory across TaskManagers
Checkpoint Storage    = Full State * (1 + Incremental_History_Factor)
                      = 6.4 GB * 3 (retain 3 checkpoints) = ~20 GB on S3/Blob
```

**Parallelism Sizing:**
* `150,000 EPS` peak / `12,500 EPS` per subtask = `12` subtasks (maps cleanly 2:1 to `24` Kafka partitions).
* Provision `4 TaskManagers × 4 slots = 16 slots` (25% spare capacity for HA failover without immediate lag explosion).

### 2.5 ClickHouse Batch Sizing, Memory per Query & Compression

1. **Insert Batch Sizing:** ClickHouse MergeTree creates a new data part on every `INSERT`. Keep inserts at **<= 1 insert/sec per shard per table** (minimum `10,000`–`100,000` rows per batch).
   * At `50,000 EPS` average, flushing every `2 seconds` yields `100,000 rows/insert` (`0.5 inserts/sec`) — well inside MergeTree's sweet spot.
   * Flushing every `100 rows` would generate `500 inserts/sec` and trigger `DB::Exception: Too many parts (300)`.

2. **Storage & Compression Ratio Estimation:**
   * Columnar storage with `ZSTD(3)` + specialized codecs (`Delta`, `DoubleDelta`, `Gorilla`, `T64`, `LowCardinality`) typically achieves **5x to 12x compression** over raw JSON.
   * For `50,000 EPS * 86,400 s/day = 4.32 billion rows/day`:

```text
Raw JSON per Day         = 4.32B * 1,200 B = 5.18 TB/day
ClickHouse Compressed    = 5.18 TB / 8.0   = ~648 GB/day (at 8x compression)
90-Day Hot Storage       = 648 GB * 90     = 58.3 TB
With 2 Replicas (RF=2)   = 116.6 TB
Merge Headroom (1.35x)   = ~157 TB cluster storage (e.g., 8 shards * 2 replicas * 10 TB NVMe)
```

3. **Memory per Query Estimation:**
   * A `GROUP BY high_card_key` query builds an in-memory hash table:
   * `Memory ≈ Unique_Groups_Per_Shard * (Key_Bytes + State_Bytes) * 2.0 (hash table load factor)`
   * Example: `10,000,000` unique `user_id` (`UInt64`, 8B) + `sum/count` state (`16B`) on 1 shard:
     `10M * 24 B * 2.0 = 480 MB` per query. With `20` concurrent dashboard users = `9.6 GB` RAM.
   * Always set `max_memory_usage`, `max_bytes_before_external_group_by`, and `max_memory_usage_for_all_queries` to avoid Linux OOM killer crashes.

### Reusable Capacity Estimator Script (Python)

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

## 3. Layer-by-Layer Tuning Checklist

### 3.1 Python / Ingestion Layer
* Stream records using **generators** (`yield`) and fixed-size batches (`10,000`–`50,000` rows); never materialize full result sets with `.fetchall()` or load multi-GB CSVs into unfiltered Pandas DataFrames.
* Prefer **vectorized engines** (`Polars`, `DuckDB`, `PyArrow`) over pure Python loops for transformations and Parquet serialization.
* Use **binary serialization** (Protobuf/Avro) + `orjson` when JSON is unavoidable.
* Reuse HTTP/DB connection pools (`psycopg_pool`, `httpx.Client`) and enforce bounded `asyncio.Semaphore` concurrency with jittered exponential backoff.

### 3.2 Kafka / Redpanda Layer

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

* **Broker OS tuning:** Use XFS/ext4 on NVMe, leave 50%+ RAM to Linux Page Cache (keep Kafka JVM heap modest at `6–8 GB`), and set `vm.swappiness=1`.

### 3.3 Apache Flink Layer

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

* Enable **Local KeyBy / Two-Phase Aggregation** (`table.optimizer.agg-phase-strategy=TWO_PHASE` and `table.exec.mini-batch.enabled=true`) to defeat hot-key skew before shuffling.
* Always configure **State TTL** (`StateTtlConfig`) so unbounded keys never exhaust RocksDB disk space.

### 3.4 ClickHouse Layer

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

* Put **low-to-medium cardinality filter columns first** in `ORDER BY`, followed by the timestamp (`tenant_id, service_name, event_ts`).
* Partition coarse-grained (`toYYYYMM` or `toYYYYMMDD` only if daily volume is tens/hundreds of GB); never partition by high-cardinality IDs.
* Use `async_insert = 1` + `wait_for_async_insert = 1` if many lightweight producers cannot batch client-side.

### 3.5 PostgreSQL / SQL Server (OLTP Protection)
* Extract from a **dedicated read replica** (or CDC via logical replication / WAL) — never run analytical scans against the primary OLTP instance.
* Enforce `statement_timeout` and `lock_timeout` on ETL roles (`ALTER ROLE etl_reader SET statement_timeout = '30s'`).
* Paginate snapshots using **keyset pagination** (`WHERE id > $last_id ORDER BY id LIMIT 10000`), never `OFFSET N` (which degrades to $O(N)$).
* In SQL Server, use `READ COMMITTED SNAPSHOT` (RCSI) or Snapshot Isolation to avoid blocking OLTP writers without dirty reads (`NOLOCK` risks duplicate/skipped rows during page splits).

---

## 4. Safe Profiling & Benchmarking Before Production

Never guess performance in production. Follow a disciplined **Measure -> Hypothesize -> Change One Variable -> Re-measure** cycle in staging using synthetic or anonymized shadow traffic.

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

### Benchmarking Guardrails
1. **Warm up caches first** (OS Page Cache, JIT, ClickHouse mark cache), then test both **cold-cache** (worst case) and **warm-cache** (steady state).
2. **Test realistic data skew (Zipfian distribution)** — uniform random keys hide Flink hot-key backpressure and ClickHouse granule skew.
3. **Run soak tests (4–24 hours)** — memory leaks, RocksDB disk growth, and ClickHouse merge debt rarely appear in 5-minute tests.

---

## 5. Common Pitfalls & Limitations

* **Over-partitioning Kafka:** Creating 500 partitions for a `5 MB/s` topic wastes broker file descriptors, increases leader election time, and degrades producer batch efficiency.
* **Ignoring Tail Latency (p99/p99.9):** Averages hide GC pauses, checkpoint stalls, and slow merge periods that violate SLA contracts.
* **Over-indexing ClickHouse:** Adding many secondary skipping indexes (`bloom_filter`, `minmax`) slows down writes and bloats disk without helping if the primary `ORDER BY` already prunes granules.
* **Unbounded State in Flink:** Forgetting TTL on deduplication or join state turns a healthy job into a guaranteed crash days or weeks later.

---

## 6. Quick Self-Check Exercises

1. **Capacity Recalculation:** Re-run the capacity model for `200,000 EPS` average, `2.5x` peak, `500 B` compressed Kafka events, `14-day` Kafka retention (`RF=3`), and `180-day` ClickHouse retention (`6x` compression, `RF=2`).
2. **Bottleneck Diagnosis:** Your Flink job shows `100%` backpressure on the ClickHouse sink operator while Kafka lag grows linearly and ClickHouse CPU is `95%` in `MergePool`. Which layer do you tune first, and which exact metric proves your fix worked?

---

## 7. Official Documentation & References

* [Apache Kafka Operations & Performance Tuning](https://kafka.apache.org/documentation/#operations)
* [Apache Flink Memory Configuration & RocksDB Tuning](https://nightlies.apache.org/flink/flink-docs-stable/docs/deployment/memory/mem_setup/)
* [ClickHouse Optimizing Performance & MergeTree Schema Design](https://clickhouse.com/docs/en/optimize/sparse-primary-indexes)
* [PostgreSQL Performance Tips & EXPLAIN](https://www.postgresql.org/docs/current/performance-tips.html)

---

**Navigation:** [← Chapter 018: Cloud Data Engineering (AWS & Azure)](../018_Cloud_Data_Engineering_AWS_and_Azure/018_Cloud_Data_Engineering_AWS_and_Azure_English.md) | [Chapter 020: Senior System Design, Standards & Interviews →](../020_Senior_System_Design_Standards_and_Interviews/020_Senior_System_Design_Standards_and_Interviews_English.md)
