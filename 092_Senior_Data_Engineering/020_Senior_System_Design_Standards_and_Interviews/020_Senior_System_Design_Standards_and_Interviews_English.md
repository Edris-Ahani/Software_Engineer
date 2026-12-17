# Chapter 020: Senior System Design, Architecture Standards, and Interviews

[فارسی (Persian)](./020_Senior_System_Design_Standards_and_Interviews_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Blueprint 1: High-Volume Real-Time Telemetry & Alerting Platform (100k EPS)

### Requirements
* **Scale:** `100,000 events/sec` sustained, `300,000 EPS` peak bursts across thousands of multi-tenant hosts.
* **Latency:** Alerting within `<= 15 seconds` end-to-end; interactive dashboard queries in `< 500 ms` (p95) over 90 days.
* **Durability:** Zero silent event loss; malformed payloads routed to a Dead-Letter Queue (DLQ).

### Architecture Diagram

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

### Schema & Design Decisions
* **Wire Format:** Protobuf with `BACKWARD` compatibility in Schema Registry (smaller payloads, strict numeric types, ~3x smaller than JSON).
* **Kafka Partition Key:** `(tenant_id, service_name)` — avoids hot single-tenant skew when one giant tenant dominates; for mega-tenants, add salt (`tenant_id + hash(host_id) % N`) and perform two-phase aggregation in Flink.
* **ClickHouse Schema:** Separate `metrics_raw` (30-day TTL, `ORDER BY (tenant_id, service_name, host_id, event_ts)`) and `metrics_1m_rollup` (`AggregatingMergeTree` with `quantilesState` and `sumState`, 365-day TTL).

### Tradeoffs & Failure Modes
* **Tradeoff (Flink Rollups vs ClickHouse Materialized Views):** Computing alerts and complex session/sliding windows in Flink prevents heavy CPU load on ClickHouse and supports low-latency alerting; ClickHouse MVs are simpler for pure additive rollups.
* **Failure Mode — ClickHouse Sink Slowdown:** Flink backpressure propagates to Kafka source; Kafka's 7-day retention absorbs hours of outage. Alert fires on `kafka_consumergroup_lag` slope before retention expires.
* **Failure Mode — High-Cardinality Metric Explosion:** Never put unbounded IDs (`request_id`, `user_id`) into Prometheus labels; store high-cardinality attributes in ClickHouse, and keep Prometheus strictly for bounded operational telemetry.

---

## 2. Blueprint 2: Operational OLTP CDC to Real-Time Analytics & Iceberg Lakehouse

### Requirements
* Stream row-level changes (`INSERT`/`UPDATE`/`DELETE`) from **PostgreSQL** and **SQL Server** without degrading OLTP latency.
* Serve **sub-second operational dashboards** (last 30 days in ClickHouse) AND **multi-year historical / ML analytics** (Apache Iceberg on S3/ADLS).

### Architecture Diagram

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

### Schema & Design Decisions
* **ClickHouse CDC Engine:** `ReplicatedReplacingMergeTree(updated_at_ms, is_deleted)` where `is_deleted = 1` represents tombstones. Query via `FINAL` (or `argMax` view) on narrow time windows so updates/deletes are reflected accurately.
* **Iceberg Strategy:** Write **Merge-on-Read (MoR)** equality/position deletes during streaming for low-latency ingestion, then run hourly/daily Spark or Flink **compaction jobs** (`rewrite_data_files`, `expire_snapshots`) to eliminate small files and maintain fast Trino/DuckDB scans.

### Tradeoffs & Failure Modes
* **Failure Mode — PostgreSQL WAL Bloat:** If Debezium stops for hours, an inactive logical replication slot prevents WAL recycling and can fill primary disk. **Mitigation:** Set `max_slot_wal_keep_size` in Postgres, monitor `pg_replication_slots` lag, and implement automated re-snapshot procedures (Debezium incremental snapshots).
* **Failure Mode — Schema Change in OLTP:** `ALTER TABLE` dropping or renaming a column can break downstream Flink SQL or Iceberg casting. **Mitigation:** Enforce CI schema linting + Data Contracts + Schema Registry compatibility checks before DBA migrations execute.

---

## 3. Blueprint 3: Multi-Tenant Usage Metering & Billing Pipeline

### Requirements
* **Financial accuracy:** Every billable API call / compute second must be counted **exactly once** (no double-charging, no missed revenue).
* **Late-arriving events:** Edge gateways may flush offline buffers up to `24 hours` late.
* **Auditability:** Finance must be able to trace every invoice line item back to raw usage events and run daily automated reconciliation.

### Architecture Diagram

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

### Schema & Correctness Guarantees
* **End-to-End Exactly-Once:**
  1. Producers generate deterministic `event_id` (UUIDv7 or `hash(tenant_id, request_id, timestamp)`).
  2. Flink maintains a RocksDB deduplication state (`48h` TTL) for near-real-time duplicates AND writes **idempotent upserts** keyed by `(tenant_id, billing_hour, metric_type, adjustment_seq)` into an **immutable double-entry ledger**.
* **Late Data Handling:** Never silently mutate a closed/invoiced billing period. Events arriving after the period closes emit a **positive/negative adjustment row** in the next open ledger cycle with a `reference_period` pointer.
* **Reconciliation:** An independent batch job reads raw immutable Parquet/Iceberg usage archives directly from S3 and compares aggregated totals against the Billing Ledger DB. Any discrepancy `> 0.01%` halts automated invoice generation (circuit breaker).

---

## 4. Architecture Standards & Senior Engineering Leadership

### 4.1 Writing Effective ADRs (Architecture Decision Records)
Before introducing a new database, streaming engine, or schema pattern, publish a concise 1–2 page ADR in Git:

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

### 4.2 Data Contracts
A **Data Contract** is a versioned, CI-enforced agreement between a Data Producer (Backend team) and Data Consumers (Data/ML teams):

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

### 4.3 Code & SQL Review Checklist (Senior Bar)
* **Correctness & Idempotency:** If this job runs twice on the same date/offset, will it duplicate rows or corrupt aggregates?
* **Memory & Complexity:** Are all Python iterators bounded? Does SQL avoid accidental Cartesian joins, `SELECT *`, or non-SARGable predicates (`WHERE YEAR(created_at) = 2026`)?
* **Observability:** Are lag, throughput, error counts, and DLQ rates exported as Prometheus metrics with bounded labels?
* **Graceful Failure:** Are retries bounded with exponential backoff? Do invalid rows go to DLQ instead of poison-pilling the consumer loop?

### 4.4 Cross-Team Collaboration
* **With Backend Engineers:** Co-design event schemas before feature launch; push for Outbox Pattern or clean CDC tables rather than scraping internal private tables.
* **With DBAs:** Agree on replica routing, WAL slot safety caps (`max_slot_wal_keep_size`), index coverage for incremental extraction, and change-management hooks for DDL migrations.
* **With Infrastructure / SRE:** Define Kubernetes PDBs (`PodDisruptionBudget`), anti-affinity rules for Kafka/ClickHouse replicas, disk IOPS SLAs, and clear on-call ownership boundaries.

### 4.5 Production Readiness Review (PRR) Checklist
1. **Capacity verified:** Peak 3x load tested in staging; storage & partition headroom documented.
2. **Backfill / Replay plan tested:** Documented command to replay 7 days from Kafka or 90 days from Iceberg without duplicating sinks.
3. **Monitoring & Alerting live:** Grafana dashboards + actionable alerts (symptom-based, linked to runbooks).
4. **Security & PII:** Encryption in transit (TLS) and at rest, least-privilege IAM/RBAC, PII tokenized/masked before OLAP.
5. **Disaster Recovery:** Tested checkpoint/savepoint restore and ClickHouse replica recovery within defined RPO/RTO.

---

## 5. High-Signal Senior Data Engineer Interview Questions (16 Frameworks)

1. **Python — Memory & Concurrency:** *How do you process a 50 GB JSONL file on a container with 2 GB RAM?*
   * **Answer Framework:** Stream line-by-line via generators (`yield`), parse with `orjson`, batch into Arrow/Polars chunks (e.g., 50k rows), write Zstd Parquet row groups directly to S3, bound memory with explicit flushing and `tracemalloc` verification.
2. **SQL — Deduplication & Late Updates:** *How do you deduplicate an append-only event table keeping the latest state per `order_id`?*
   * **Answer Framework:** `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, ingestion_seq DESC) = 1` (with deterministic tie-breaker); explain why `DISTINCT` fails on changing columns and how ClickHouse `ReplacingMergeTree` / `argMax` handles it at scale.
3. **Kafka — Ordering vs Parallelism:** *How do you guarantee ordering per customer while scaling to 100k EPS?*
   * **Answer Framework:** Partition by `customer_id`; ordering is guaranteed strictly within a partition. Address hot-key skew via sub-sharding + downstream re-aggregation when strict global ordering isn't required.
4. **Kafka — Delivery Semantics:** *Explain At-Least-Once vs Exactly-Once in Kafka.*
   * **Answer Framework:** Producer idempotence (`enable.idempotence=true`, `acks=all`) eliminates broker duplicates from retries; Kafka Transactions (`isolation.level=read_committed`) provide EOS for Kafka-to-Kafka; for external sinks, combine at-least-once with **idempotent upserts** or 2PC.
5. **Kafka — Consumer Lag Spike:** *Consumer lag is rising linearly. How do you triage?*
   * **Answer Framework:** Check sink latency/backpressure first -> check partition skew (is 1 partition lagging?) -> check rebalance storms (`max.poll.interval.ms` exceeded) -> check GC/CPU -> scale consumers up to partition count.
6. **Flink — Event Time vs Processing Time & Watermarks:** *How does Flink handle out-of-order events?*
   * **Answer Framework:** Assign event timestamps + bounded-out-of-orderness watermarks (`forBoundedOutOfOrderness(Duration.ofSeconds(30))`), handle late events via `allowedLateness` + `sideOutputLateData`, and set `withIdleness` so idle Kafka partitions don't stall watermarks globally.
7. **Flink — Checkpoints vs Savepoints & State Backends:** *When do you use RocksDB vs HashMapStateBackend?*
   * **Answer Framework:** HashMap for small in-heap state with ultra-low latency; RocksDB for multi-GB/TB state spilling to NVMe with incremental checkpoints. Checkpoints are automatic for fault recovery; Savepoints are manual, portable snapshots for code upgrades/rescaling.
8. **ClickHouse — `ORDER BY` vs `PARTITION BY`:** *Why shouldn't you partition ClickHouse by `user_id` or `event_hour`?*
   * **Answer Framework:** Partitioning creates physical directories/parts; too many partitions cause `Too many parts` and hurt merges. Use coarse `PARTITION BY` (month/day) strictly for TTL lifecycle management, and use `ORDER BY` (sparse primary index over 8192-row granules) for query pruning.
9. **ClickHouse — Updating & Deleting Rows:** *Why are `ALTER TABLE UPDATE/DELETE` anti-patterns in ClickHouse?*
   * **Answer Framework:** Mutations rewrite entire data parts asynchronously, causing heavy disk I/O. Prefer append-only patterns with `ReplacingMergeTree` (version + `is_deleted`), `CollapsingMergeTree`, or lightweight deletes (`DELETE FROM`) for rare compliance removals.
10. **CDC — Protecting OLTP:** *How do you extract real-time changes from PostgreSQL without harming production transactions?*
    * **Answer Framework:** Logical replication (WAL) via Debezium, preferably off a read replica (PG 16+ supports logical replication from standbys) or tightly guarded primary slot with `max_slot_wal_keep_size`, incremental watermarked snapshots, and zero long-running `SELECT` locks.
11. **Schema Evolution — Breaking Changes:** *A backend team wants to rename `amount` to `amount_cents` and change type from `float` to `int64`. How do you ship this with zero downtime?*
    * **Answer Framework:** Expand-and-Contract pattern: (1) Add nullable/default `amount_cents` (BACKWARD compatible), (2) dual-write both fields, (3) migrate all downstream consumers & backfill, (4) deprecate and remove `amount` in a new major version/topic after deprecation window.
12. **Lakehouse — Small File Problem:** *Streaming writes to Iceberg/Parquet every 30 seconds cause slow queries. Why, and how do you fix it?*
    * **Answer Framework:** Thousands of tiny Parquet files overwhelm S3 LIST/GET APIs and metadata planning. Fix via larger Flink checkpoint/commit intervals (2–5 min), writer sorting/clustering by partition key, and scheduled Iceberg `rewrite_data_files` compaction to target `128–512 MB` files.
13. **Distributed Systems — Backpressure & Circuit Breakers:** *How do you prevent a downstream warehouse outage from crashing upstream services?*
    * **Answer Framework:** Decouple via durable Kafka buffer, isolate poisoned records to DLQ, apply bounded retries with jitter, and trigger circuit breakers / shedding alerts before buffer retention expires.
14. **Kubernetes — Stateful Workloads & Autoscaling:** *Why shouldn't you autoscale Kafka consumers solely on CPU?*
    * **Answer Framework:** Consumers are typically I/O-bound (waiting on network/DB sinks), so CPU stays low while lag skyrockets. Use **KEDA** to scale deployments based on Kafka consumer group lag (capped at partition count), with `terminationGracePeriodSeconds` to flush batches and commit offsets cleanly.
15. **Observability — Prometheus & Grafana:** *What are the top 5 SLIs you put on a Data Platform executive dashboard?*
    * **Answer Framework:** (1) End-to-end data freshness latency (p95/p99), (2) Consumer lag in seconds (not just offset count), (3) Pipeline error / DLQ ratio, (4) Completeness / reconciliation drift %, (5) Saturation (Flink backpressure ratio, ClickHouse active parts, broker disk %).
16. **Data Quality — Silent Corruption:** *How do you catch a bug where a producer starts sending `0` instead of actual revenue, even though schema validation passes?*
    * **Answer Framework:** Schema checks only catch structural issues. Add statistical & business-rule monitors (null rate, zero-value spike, distribution drift / z-score vs 7-day rolling baseline, row-count reconciliation) and implement a staging-publish (Write-Audit-Publish / WAP) gate on Iceberg branches before promoting data.

---

## 6. Official Documentation & References

* [Google SRE Workbook — Production Readiness Review & Monitoring](https://sre.google/workbook/table-of-contents/)
* [Debezium Architecture & Incremental Snapshots](https://debezium.io/documentation/reference/stable/architecture.html)
* [Apache Iceberg Table Maintenance & Compaction](https://iceberg.apache.org/docs/latest/maintenance/)
* [KEDA Apache Kafka Scaler Documentation](https://keda.sh/docs/latest/scalers/apache-kafka/)

---

**Navigation:** [← Chapter 019: Performance Optimization & Capacity Planning](../019_Performance_Optimization_and_Capacity_Planning/019_Performance_Optimization_and_Capacity_Planning_English.md) | [Chapter 021: Exercises & Case Studies →](../021_Exercises_and_Case_Studies/021_Exercises_and_Case_Studies_English.md)
