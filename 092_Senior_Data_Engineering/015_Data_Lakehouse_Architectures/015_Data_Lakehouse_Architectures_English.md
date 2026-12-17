# Chapter 015: Data Lakehouse Architectures

> **Navigation:** [Persian Version (نسخه فارسی)](./015_Data_Lakehouse_Architectures_Persian.md) | [Course Index](../README_English.md) | [Running the Lab](../RUNNING_English.md)

---

## Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Explain the architectural evolution from **Data Warehouses** and **Data Lakes** to the **Open Data Lakehouse**, and identify when a Lakehouse replaces or complements an analytical OLAP serving engine.
- Design object-storage layouts (Amazon S3, Azure ADLS Gen2, MinIO) respecting immutability, strong read-after-write consistency, and prefix request-rate partitioning.
- Dissect **Apache Parquet internals** (Row Groups, Column Chunks, Data/Dictionary Pages, Min/Max statistics) to maximize **Projection Pushdown** and **Predicate Pushdown**.
- Compare **Apache Iceberg**, **Delta Lake**, and **Apache Hudi** across metadata tree mechanics, ACID optimistic concurrency control, schema evolution, and hidden partitioning.
- Implement production Lakehouse **table maintenance** pipelines: bin-pack/sort compaction (solving the Small Files problem), Z-Order clustering, snapshot expiration, and orphan file cleanup.
- Architect a **Hybrid Hot/Cold Platform** pairing **ClickHouse** (sub-second high-concurrency serving) with an **Apache Iceberg Lakehouse** (petabyte-scale historical analytics and ML training).

### Prerequisites
- Understanding of columnar storage concepts (Chapter 011), telemetry/time-series workloads (Chapter 013), and data quality gates (Chapter 014).

---

## Core Concepts & Internals

### 1. Evolution: Data Warehouse -> Data Lake -> Data Lakehouse
- **1st Gen — Enterprise Data Warehouse:** Strong ACID transactions, SQL performance, and governance, but tightly coupled compute/storage, proprietary file formats, high storage cost, and poor support for unstructured/ML workloads.
- **2nd Gen — Data Lake (HDFS / S3 + Hive):** Cheap decoupled object storage and open formats (Parquet/ORC), but lacked ACID transactions, schema enforcement, row-level updates/deletes (GDPR), and suffered from "data swamp" reliability issues and slow `LIST` directory scans.
- **3rd Gen — Open Data Lakehouse:** Adds a **transactional metadata layer** (Iceberg, Delta, Hudi) directly on top of immutable Parquet files in cheap object storage, delivering ACID guarantees, Time Travel, multi-engine interoperability (Spark, Flink, Trino, DuckDB, ClickHouse), and open governance without vendor lock-in.

### 2. Object Storage Foundation (S3 / ADLS Gen2 / MinIO)
Object stores are **not POSIX filesystems**—understanding their physical behavior prevents severe production bottlenecks:
- **Immutability:** Objects cannot be modified in place; updating a single row requires rewriting an object (Copy-on-Write) or writing a delta delete file (Merge-on-Read).
- **Consistency Model:** Modern Amazon S3 (since Dec 2020), GCS, and ADLS Gen2 provide **strong read-after-write consistency** for `PUT`, `DELETE`, and `LIST`, yet **atomic compare-and-swap (CAS)** semantics vary—meaning table formats rely on either a **Catalog commit service** (Iceberg REST/Glue/Nessie) or conditional `If-None-Match` puts to serialize concurrent commits safely.
- **Prefix Throughput Limits:** S3 scales to **3,500 PUT/COPY/POST/DELETE** and **5,500 GET/HEAD requests/sec per partitioned prefix**. Avoid sequential Hive-style paths (`s3://bucket/events/dt=2026-03-14/...`) under massive parallel writes; Iceberg's `write.object-storage.enabled=true` prepends deterministic random hashes to file paths to spread IOPS evenly across storage shards.

### 3. Apache Parquet Internals
A Parquet file is self-describing and hierarchically structured for vectorized I/O pruning:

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

- **Projection Pushdown:** Readers fetch the **File Footer** first (1–2 range `GET` requests), read column byte offsets, and issue targeted byte-range `GET` calls **only for columns referenced in `SELECT` / `WHERE`**.
- **Predicate Pushdown (Row Group & Page Skipping):** Engines compare query predicates (`WHERE event_time >= '2026-03-14'`) against each Row Group's `min/max` statistics (and optional Column Index / Bloom Filter). Non-overlapping Row Groups are skipped completely without reading data bytes.
- **Dictionary & RLE Encoding:** Repeated low-cardinality strings (`region`, `service_name`) are mapped to compact integer IDs and Run-Length Encoded, shrinking disk size and enabling vectorized filtering directly on dictionary codes.

### 4. Open Table Formats: Apache Iceberg vs. Delta Lake vs. Apache Hudi
All three solve ACID transactions on object storage using optimistic concurrency control (OCC) and immutable snapshots, but their internal metadata layouts differ significantly:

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

| Capability | Apache Iceberg | Delta Lake (3.x / UniForm) | Apache Hudi |
| :--- | :--- | :--- | :--- |
| **Metadata Architecture** | Hierarchical tree: `metadata.json` -> Manifest List -> Manifests (Avro) | Sequential `_delta_log/*.json` + periodic Parquet checkpoints | Timeline log (`.hoodie/`) + embedded metadata table |
| **Hidden Partitioning** | **Native** (transforms like `days(ts)`, `bucket(16, id)` decoupled from queries) | Liquid Clustering (replaces rigid Hive partitions) | Partition path + record-level indexing |
| **Schema & Partition Evolution** | Full in-place evolution via immutable Field IDs (no data rewrite) | Column Mapping mode (`id`/`name`) + Liquid Clustering | Avro-based schema evolution |
| **Update / Delete Modes** | Copy-on-Write (CoW) & Merge-on-Read (Position/Equality Deletes) | CoW & Deletion Vectors (lightweight roaring bitmaps) | CoW & MoR (Avro delta logs + async compaction) |
| **Multi-Engine Neutrality** | **Industry standard** (Spark, Flink, Trino, Snowflake, BigQuery, ClickHouse) | Strongest in Databricks/Spark; UniForm exports Iceberg metadata | Strong in AWS EMR / streaming CDC upserts |

### 5. Time Travel, Schema Evolution & Maintenance Operations
- **Time Travel & Auditability:** Every commit creates an immutable **Snapshot ID**. Analysts can reproduce ML training datasets or recover from accidental `DELETE` statements via `SELECT ... FOR SYSTEM_TIME AS OF '2026-03-14 08:00:00'` or roll back metadata instantly (`rollback_to_snapshot`).
- **Hidden Partitioning:** In legacy Hive, users had to write `WHERE dt = '2026-03-14' AND event_time >= ...` or trigger full-table scans. Iceberg derives partition bounds automatically from `WHERE event_time >= ...` and allows changing partitioning from `days(event_time)` to `hours(event_time)` without rewriting historical files.
- **Essential Maintenance Jobs (Never Optional!):**
  1. **Compaction (`rewrite_data_files`):** Streaming sinks (Flink/Kafka Connect) produce thousands of tiny 1–5 MB files every hour (**Small Files Problem**), degrading query planning and S3 `GET` latency. Schedule periodic bin-pack compaction to merge files to **128–512 MB** and apply **Sort / Z-Order clustering** on high-selectivity filter columns (`tenant_id, event_time`).
  2. **Snapshot Expiration (`expire_snapshots`):** Removes references to snapshots older than retention (e.g., 7 days) so storage stops growing indefinitely.
  3. **Orphan File Cleanup (`remove_orphan_files`):** Deletes unreferenced Parquet files left behind by crashed Spark/Flink tasks (always set `older_than` >= 3 days to protect in-flight writers!).

### 6. Hybrid Architecture: ClickHouse (Hot) + Iceberg Lakehouse (Cold/Historical/ML)
No single engine is optimal for every SLA. Mature data platforms combine a **Hot Serving Layer** with a **Cold Open Lakehouse**:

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

## Production Examples & Configurations

### 1. Creating an Iceberg Table with Hidden Partitioning & Sort Order (Spark SQL)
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

### 2. Scheduled Table Maintenance Procedures (Iceberg + Spark SQL)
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

### 3. Time Travel & Federated Cold Query from ClickHouse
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

## Common Mistakes & Pitfalls

1. **Neglecting Compaction on Streaming Iceberg/Delta Tables:** Writing 1 commit per minute from Flink generates 43,200+ tiny files per month per partition, making query planning take longer than execution itself. Always pair streaming sinks with automated compaction.
2. **Running `remove_orphan_files` with a Short `older_than` Window:** Setting `older_than => now() - INTERVAL 1 HOUR` can delete uncommitted Parquet files belonging to a long-running Spark/Flink job, corrupting the table on commit. Keep the safety buffer at **72+ hours**.
3. **Never Expiring Snapshots:** Retaining unbounded snapshots prevents old Parquet files (including GDPR-deleted rows!) from ever being physically removed, causing runaway S3 bills and compliance violations.
4. **Over-Partitioning by High-Cardinality Columns:** Partitioning an Iceberg table by `user_id` or `device_id` creates millions of tiny partitions and destroys Parquet Row Group efficiency. Keep partitions coarse (100 MB–10 GB per partition) and use `bucket(N, col)` + Z-Order sorting instead.
5. **Using a Lakehouse for Sub-100ms, 500-QPS Customer Dashboards:** Object storage TTFB (30–100 ms per `GET`) makes raw Parquet/Iceberg unsuitable for high-concurrency low-latency APIs. Offload hot serving to ClickHouse or materialize pre-aggregated views.
6. **Direct File Deletions on S3 Outside the Catalog:** Running `aws s3 rm` on table directories breaks metadata pointers and causes `FileNotFoundException` across readers. Always mutate data exclusively through table-format APIs.

---

## Hands-on Exercise

### Objective
Benchmark Parquet Row Group pruning and Iceberg compaction impact using PySpark or DuckDB against a local MinIO/filesystem Lakehouse directory.

### Tasks
1. Generate 500,000 synthetic telemetry rows spanning 10 days across 50 tenants and write them in two layouts:
   - **Layout A (Small Files / Unsorted):** 200 tiny unsorted Parquet files (~2,500 rows each).
   - **Layout B (Compacted & Sorted):** 4 sorted Parquet files ordered by `(tenant_id, event_time)` with `row_group_size = 100_000` and `ZSTD` compression.
2. Inspect Parquet footers (using `pyarrow.parquet.ParquetFile(path).metadata`) to compare file sizes, Row Group counts, and `min/max` bounds for `tenant_id` and `event_time`.
3. Execute a selective analytical query (`WHERE tenant_id = 'tenant_012' AND event_time BETWEEN ...`) against Layout A and Layout B using DuckDB (`EXPLAIN ANALYZE`) or Spark SQL, recording wall-clock latency and Row Groups scanned vs. skipped.
4. Simulate a Lakehouse commit workflow by writing an Iceberg table (or documenting the exact Spark SQL maintenance DAG) that compacts files to 256 MB, expires snapshots older than 7 days, and cleans orphan files older than 3 days.

### Acceptance Criteria
- Layout B achieves at least **3x–10x faster** selective query execution than Layout A.
- Footer inspection confirms **>80% of Row Groups are skipped** via `min/max` predicate pushdown on Layout B compared to `<10%` on Layout A.
- Total compressed size of Layout B (`ZSTD` + sorted) is measurably smaller than Layout A due to higher Dictionary/RLE compression efficiency.

---

## Official Documentation References
- [Apache Iceberg Specification & Table Maintenance](https://iceberg.apache.org/docs/latest/maintenance/)
- [Apache Parquet File Format Specification](https://parquet.apache.org/docs/file-format/)
- [Delta Lake Protocol & Liquid Clustering](https://docs.delta.io/latest/delta-clustering.html)
- [Apache Hudi Architecture & Table Types](https://hudi.apache.org/docs/table_types/)
- [Amazon S3 Best Practices & Request Rate Performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
- [ClickHouse Apache Iceberg Table Engine](https://clickhouse.com/docs/en/engines/table-engines/integrations/iceberg)

---

> **Prev:** [Chapter 014: Data Quality, Reliability, and Governance](../014_Data_Quality_Reliability_and_Governance/014_Data_Quality_Reliability_and_Governance_English.md) | **Next:** [Chapter 016: Docker, Kubernetes, and CI/CD for Data](../016_Docker_Kubernetes_and_CICD_for_Data/016_Docker_Kubernetes_and_CICD_for_Data_English.md)
