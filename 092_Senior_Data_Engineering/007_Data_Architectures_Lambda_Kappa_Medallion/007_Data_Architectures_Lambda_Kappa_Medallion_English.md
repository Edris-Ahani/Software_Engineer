# Chapter 007 — Modern Data Architectures: Lambda, Kappa, Medallion, and Data Mesh

> **Navigation:** [فارسی (Persian)](./007_Data_Architectures_Lambda_Kappa_Medallion_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Contrast **Lambda**, **Kappa**, and **Medallion** architectures in terms of operational complexity, latency, replayability, and data consistency.
- Design **Hot / Warm / Cold** storage tiering strategies that balance sub-second analytical SLAs against cloud object-storage economics.
- Separate the **Operational Plane (OLTP)** from the **Analytical Plane (OLAP)** cleanly without introducing fragile tightly coupled integrations.
- Apply **Data Mesh** principles and enforceable **Data Contracts** (schema, SLA, semantic guarantees) across autonomous domain teams.
- Select the right reference architecture for real-time telemetry, financial ledgers, and enterprise analytics platforms.

### Prerequisites
- Understanding of distributed consensus, replication, and partitioning from [Chapter 006](../006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_English.md).
- Familiarity with OLTP vs OLAP workload characteristics and basic event-driven concepts.

---

## 2. Core Concepts & Internals

### 2.1 Lambda Architecture: Dual-Path Reconciliation
Proposed to handle both massive historical accuracy and low-latency updates, the **Lambda Architecture** splits ingestion into two parallel paths:
1. **Batch Layer**: Stores the immutable master dataset (append-only data lake) and periodically recomputes exact batch views (e.g., hourly/daily Spark or dbt jobs).
2. **Speed Layer**: Processes recent events in real time (e.g., Flink) to produce low-latency approximate or incremental views covering only the gap since the last batch run.
3. **Serving Layer**: Merges Batch Views and Real-Time Views at query time (or swaps batch partitions in) to present a unified answer.

```text
                        +---> [Batch Layer: Raw Lake -> Spark/dbt] ---> [Batch Views] ---+
                        |                                                                |
[Producers] -> [Log] ---+                                                                +--> [Serving Layer / Query]
                        |                                                                |
                        +---> [Speed Layer: Flink / Stream] ----------> [Speed Views] ---+
```

**The Dual-Codebase Pain:** Maintaining identical business logic (deduplication, late-event handling, currency conversion, sessionization) in two different execution engines inevitably leads to **semantic drift** between real-time dashboards and end-of-day batch reports. Debugging discrepancies requires reconciling two stacks, doubling engineering overhead.

### 2.2 Kappa Architecture: Unified Streaming Log + Replay
Jay Kreps introduced the **Kappa Architecture** to eliminate the batch layer's separate codebase. The central premise: **batch is just a special case of streaming over a bounded dataset**.
- An immutable, append-only **distributed commit log** (Apache Kafka / Redpanda with long retention or tiered object storage) acts as the source of truth.
- A single **stream processing engine** (Apache Flink) computes all transformations and materializes serving tables (e.g., ClickHouse, Pinot, or Iceberg).
- **Reprocessing / Backfilling:** When business logic changes or a bug is fixed, you deploy version `v2` of the streaming job reading from offset `0` (or a timestamp / archived Parquet snapshots via hybrid source), write to a new serving table `table_v2`, validate parity, and atomically swap the serving view alias.

```text
[Producers] --> [Immutable Distributed Log (Tiered Storage / Retention)]
                        |
                        +---> [Stream Job v1 (Live)]   ---> [Serving Table v1] --+
                        |                                                         +--> [Atomic View / Alias Swap]
                        +---> [Stream Job v2 (Replay)] ---> [Serving Table v2] --+
```

**Real-world Caveat:** Pure Kappa works exceptionally well for telemetry, observability, fraud detection, and operational analytics. However, replaying petabytes of 5-year history through a streaming engine can be expensive unless paired with **Tiered Storage** or a **Lakehouse Hybrid Source** (reading historical Parquet/Iceberg files first, then seamlessly switching to Kafka offsets).

### 2.3 Medallion Architecture (Bronze / Silver / Gold)
Originally popularized in Lakehouse platforms, the **Medallion Architecture** is a **data-quality layering pattern** orthogonal to Lambda vs Kappa (you can implement Medallion on streaming Kafka + Flink + ClickHouse, or on batch Iceberg + dbt):

| Layer | Purpose & Characteristics | Typical Transformations | Consumers |
| :--- | :--- | :--- | :--- |
| **Bronze (Raw)** | Immutable, append-only exact copy of source events + ingestion metadata (`_ingested_at`, `_source_offset`). Zero destructive transforms. | Schema envelope validation, partitioning by ingestion date, dead-letter routing for corrupt payloads. | Data engineers, audit/compliance, replay jobs. |
| **Silver (Conformed)** | Cleaned, deduplicated, typed, enriched, and normalized domain entities / event streams. | Deduplication, timestamp normalization (UTC), null handling, PII masking/tokenization, joining reference dimensions. | Data scientists, ML pipelines, domain analytics. |
| **Gold (Curated)** | Business-level aggregates, star schemas, wide serving tables, feature stores, and SLA-backed metrics. | Rollups (1m/1h/1d), KPI definitions, pre-joined denormalized tables, ClickHouse materialized views. | BI dashboards, customer-facing APIs, executives. |

### 2.4 Hot, Warm, and Cold Storage Tiering
Storing every raw telemetry event on NVMe SSDs inside ClickHouse forever is financially reckless. Production platforms tier data by **access frequency and latency SLA**:

```text
+--------------------+------------------------+--------------------+------------------------+
| Tier               | Storage Engine         | Typical Retention  | Latency / Cost Profile |
+--------------------+------------------------+--------------------+------------------------+
| HOT                | ClickHouse Local NVMe  | 7 - 30 days        | < 100 ms | $$$$        |
| WARM               | ClickHouse S3 Disk /   | 30 - 365 days      | 0.5 - 5 s | $$         |
|                    | Cached Object Store    |                    |                        |
| COLD / ARCHIVE     | Iceberg / Parquet on   | 1 - 7+ years       | Seconds - Mins | $     |
|                    | S3 Glacier / Coldline  |                    |                        |
+--------------------+------------------------+--------------------+------------------------+
```

### 2.5 Operational vs Analytical Plane Separation
Never allow analytical queries (`GROUP BY` scans over millions of rows) to execute directly against customer-facing OLTP databases (PostgreSQL / SQL Server).
- **Operational Plane (OLTP):** Optimized for low-latency point lookups, high-concurrency ACID transactions, row-oriented storage, strict isolation.
- **Analytical Plane (OLAP):** Optimized for high-throughput scans, columnar compression, aggregations, and historical retention.
- **The Bridge:** Decouple them asynchronously via **Change Data Capture (CDC)** (Debezium / logical replication) or **Transactional Outbox** publishing domain events to Kafka/Redpanda.

### 2.6 Data Mesh & Data Contracts
As organizations scale beyond 50+ engineers, a single centralized data team becomes an organizational bottleneck.
- **Data Mesh** introduces four pillars: (1) Domain-oriented decentralized ownership, (2) Data as a Product (discoverable, addressable, trustworthy, self-describing), (3) Self-serve data infrastructure platform, and (4) Federated computational governance.
- **Data Contracts** are machine-readable agreements (YAML / JSON Schema / Avro / Protobuf) between **data producers** and **downstream consumers** enforced in CI/CD and Schema Registry. A contract specifies:
  - Physical schema and evolution compatibility rules (`BACKWARD`).
  - Semantic constraints (e.g., `amount_cents >= 0`, `currency` matches ISO-4217).
  - Operational SLAs (freshness `< 60s`, completeness `>= 99.95%`, retention `90d`).
  - Ownership & deprecation policy (e.g., 30-day notice before removing fields).

### 2.7 Architecture Comparison Matrix

| Criterion | Lambda | Kappa | Streaming Medallion (Kappa + Lakehouse) |
| :--- | :--- | :--- | :--- |
| **Codebases to Maintain** | 2 (Batch + Speed) | 1 (Unified Streaming) | 1 core stream + optional SQL dbt Gold |
| **End-to-End Latency** | Seconds (Speed) + Hours (Batch) | Sub-second to seconds | Sub-second (Hot) + Minutes (Lakehouse) |
| **Reprocessing / Backfill** | Easy (re-run batch job) | Requires log replay / tiered storage | Hybrid: Iceberg backfill + Kafka live |
| **Consistency Guarantee** | Eventual (batch corrects speed) | Consistent single pipeline | Consistent with Bronze replayability |
| **Best Fit** | Legacy Hadoop stacks | Real-time telemetry, fraud, IoT | Modern enterprise real-time + BI platforms |

---

## 3. Production Configurations & Code Examples

### 3.1 Declarative Data Contract Specification (YAML)
A production data contract checked in CI/CD before a producer service can deploy schema changes:

```yaml
# contracts/telemetry_device_metrics_v1.yaml
apiVersion: datacontract.io/v1
kind: DataContract
metadata:
  name: telemetry.device_metrics
  version: 1.2.0
  domain: edge-iot
  owner: team-device-platform@company.internal
  slack: "#data-edge-iot"

delivery:
  transport: kafka
  topic: prod.iot.telemetry.raw.v1
  format: avro
  schemaRegistrySubject: prod.iot.telemetry.raw.v1-value
  compatibility: BACKWARD_TRANSITIVE
  partitionKey: device_id

schema:
  fields:
    - name: event_id
      type: string
      format: uuid
      required: true
      unique: true
    - name: device_id
      type: string
      required: true
    - name: event_ts_ms
      type: int64
      required: true
      description: "UTC epoch milliseconds recorded on device"
    - name: cpu_temp_c
      type: double
      required: true
      constraints:
        min: -50.0
        max: 150.0
    - name: firmware_version
      type: string
      required: false
      default: "unknown"

quality:
  freshness:
    maxLatencySeconds: 30
  completeness:
    minRowDeliveryRatio: 0.999
  lateArrival:
    maxAllowedLatenessMinutes: 15
  dlqTopic: prod.iot.telemetry.dlq.v1

lifecycle:
  retentionDays:
    hot: 14
    warm: 180
    cold: 1825
  deprecationNoticeDays: 30
```

### 3.2 Atomic Blue-Green Table Swap for Kappa Replay (ClickHouse SQL)
When replaying a Kafka topic into a rebuilt Gold table, never mutate the live serving table in place. Build `v2` side-by-side and swap atomically:

```sql
-- 1. Create the replayed target table with updated aggregation logic
CREATE TABLE analytics.device_metrics_1m_v2 AS analytics.device_metrics_1m_v1;

-- 2. Start Flink job v2 reading from replay offset and writing to device_metrics_1m_v2
-- 3. Validate row counts and checksum parity between v1 and v2 over an overlapping window
SELECT
    'v1' AS version,
    count() AS rows,
    round(avg(avg_cpu_temp), 4) AS mean_temp
FROM analytics.device_metrics_1m_v1
WHERE window_start >= now() - INTERVAL 1 HOUR
UNION ALL
SELECT
    'v2' AS version,
    count() AS rows,
    round(avg(avg_cpu_temp), 4) AS mean_temp
FROM analytics.device_metrics_1m_v2
WHERE window_start >= now() - INTERVAL 1 HOUR;

-- 4. Atomically swap tables with zero query downtime
EXCHANGE TABLES analytics.device_metrics_1m_v1 AND analytics.device_metrics_1m_v2;
```

---

## 4. Common Mistakes & Pitfalls

1. **Building Lambda by Default in Greenfield Projects:** Choosing Lambda when Flink + Kafka/Redpanda + ClickHouse/Iceberg can handle both real-time and backfill via a single codebase creates permanent reconciliation bugs.
2. **Mutating Bronze Data In Place:** Filtering out "bad" fields or overwriting Bronze records destroys auditability and makes recovering from downstream transformation bugs impossible.
3. **Treating Data Mesh as Purely a Tooling Purchase:** Deploying a data catalog without assigning domain ownership, SLAs, and federated governance produces a **Data Swamp** faster.
4. **Silent Schema Drift Without Contracts:** Allowing upstream microservice engineers to rename a JSON column or change an enum without automated CI/CD contract checks breaks downstream pipelines at 3 AM.
5. **Querying OLTP Replicas for Heavy Ad-Hoc BI:** Even read replicas suffer replication lag, WAL apply stalls, and cache eviction when analysts run multi-table full scans. Always offload analytical scans to OLAP.

---

## 5. Hands-on Exercise

### Scenario: Designing a Real-Time Fleet Telemetry Platform
You are the lead data architect for an EV fleet platform with **200,000 connected vehicles**, each emitting 1 telemetry event per second (~200K events/sec, ~17B events/day). Product requires:
- Live fleet anomaly dashboard with `< 3 seconds` end-to-end latency.
- Interactive 30-day vehicle diagnostics queries in `< 500 ms`.
- 5-year regulatory compliance retention at minimal storage cost.
- Ability to recompute battery-health metrics whenever ML engineers revise the formula.

### Tasks & Acceptance Criteria
1. **Architecture Selection:** Write an Architecture Decision Record (ADR) comparing Lambda vs Streaming Medallion (Kappa + Lakehouse). Justify your choice across latency, backfill cost, and operational simplicity.
2. **Layer Mapping:** Define concrete Bronze, Silver, and Gold datasets (Kafka topics, Flink jobs, ClickHouse tables, and S3 Iceberg archive) along with Hot/Warm/Cold retention thresholds.
3. **Data Contract:** Extend the YAML contract in Section 3.1 to include `battery_soc_pct` (`0.0` to `100.0`), `gps_lat`/`gps_lon` bounds, and a DLQ routing rule for invalid GPS coordinates.
4. **Replay Runbook:** Document the step-by-step zero-downtime replay procedure (including Kafka consumer group offset reset or Iceberg hybrid source backfill, parity checks, and `EXCHANGE TABLES`).
5. **Verification:** Inspect the local lab architecture in [Lab Guide](../lab/README_English.md) and map each running container (`redpanda`, `flink`, `clickhouse`, `postgres`) to its architectural plane (Operational, Streaming Bus, Stream Compute, Analytical Serving).

---

## 6. Official Documentation References

- Jay Kreps — Questioning the Lambda Architecture: https://www.oreilly.com/radar/questioning-the-lambda-architecture/
- Apache Flink — Hybrid Source (Batch + Streaming Unified Replay): https://nightlies.apache.org/flink/flink-docs-stable/docs/connectors/datastream/hybridsource/
- Data Contract Specification (Open Standard): https://datacontract.com/
- Martin Fowler / Zhamak Dehghani — Data Mesh Principles: https://martinfowler.com/articles/data-mesh-principles.html
- Databricks — Medallion Architecture Overview: https://www.databricks.com/glossary/medallion-architecture

---

> **Previous:** [Chapter 006 — Distributed Systems for Data Engineers](../006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_English.md) | **Next:** [Chapter 008 — Apache Kafka Deep Dive](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_English.md)
