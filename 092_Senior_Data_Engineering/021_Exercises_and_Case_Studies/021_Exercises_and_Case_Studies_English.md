# Chapter 021: Progressive Exercises and Real-World Case Studies

[فارسی (Persian)](./021_Exercises_and_Case_Studies_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## Progression Roadmap

These **12 graded exercises** progress from core data engineering craftsmanship to Principal/Senior Architect incident response and distributed platform design. Complete each exercise independently before consulting the model solutions in [Chapter 022: Solutions, Runbooks & Glossary](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md).

```text
Tier 1: Foundations (Ex 1-4)          Tier 2: Streaming & OLAP (Ex 5-8)        Tier 3: Production Architect (Ex 9-12)
+-------------------------------+     +---------------------------------+      +-------------------------------------+
| 01. Memory-Bounded Python ETL | --> | 05. Flink Windows & Watermarks  | ---> | 09. Data Quality Circuit Breaker    |
| 02. Analytical SQL & SCD2     |     | 06. ClickHouse Schema & MVs     |      | 10. Iceberg Compaction & Hot/Cold   |
| 03. Kafka Hot-Keys & Lag      |     | 07. Safe OLTP CDC & Snapshots   |      | 11. K8s Stateful & KEDA Autoscaling |
| 04. Schema Registry Evolution |     | 08. High-Cardinality Telemetry  |      | 12. Full Production Incident Triage |
+-------------------------------+     +---------------------------------+      +-------------------------------------+
```

| Exercise | Tier | Primary Stack | Target Time |
| :--- | :--- | :--- | :--- |
| 1–4 | Mid -> Senior | Python, SQL, Kafka, Avro/Protobuf | 30–45 min each |
| 5–8 | Senior | Flink, ClickHouse, Postgres/SQL Server, Telemetry | 45–60 min each |
| 9–12 | Senior -> Staff | Data Quality, Iceberg, Kubernetes/KEDA, SRE Triage | 60–90 min each |

---

## Exercise 1: Memory-Bounded Python ETL with Quarantine & Checkpointing
* **Difficulty:** Tier 1 (Foundational Senior) | **Estimated Time:** 35 min

### Scenario
You must ingest daily `40 GB` newline-delimited JSON (JSONL) clickstream files into compressed Parquet files inside a Kubernetes pod restricted to **`1.5 GB RAM`**. Roughly `0.2%` of lines contain malformed JSON or negative `duration_ms`. If the pod crashes halfway through a file, restarting it must not re-process already committed chunks.

### Requirements
1. Read input via a streaming generator in fixed-size batches (`25,000` rows) without loading the entire file into memory.
2. Validate every record against a strict schema (`event_id`, `user_id`, `event_ts`, `duration_ms >= 0`); route invalid rows with error reasons to a separate quarantine JSONL file.
3. Persist an atomic checkpoint (`last_committed_line` + batch output path) after each Parquet chunk flush so restarts resume safely.

### Acceptance Criteria
* Peak RSS memory stays strictly `< 512 MB` regardless of input file size.
* Valid rows are written as Zstd-compressed Parquet; malformed rows appear in the quarantine sink with line number and error message.
* Killing and restarting the process mid-file produces zero duplicate Parquet chunks.
* **Model Solution:** [View Solution 1](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-1)

---

## Exercise 2: Analytical SQL — Deduplication, Sessionization, Rolling Windows & SCD Type 2
* **Difficulty:** Tier 1 (Foundational Senior) | **Estimated Time:** 45 min

### Scenario
An e-commerce analytics warehouse receives append-only raw event logs (`raw_events(event_id, user_id, event_type, amount_cents, event_ts, ingested_at)`) containing duplicates caused by mobile client retries, plus daily customer tier snapshots (`stg_customer_tier(customer_id, tier, effective_date)`).

### Requirements
1. Write a deduplication CTE keeping exactly one row per `event_id` (latest `ingested_at`, deterministic tie-breaker).
2. Group user events into **sessions** where a gap `> 30 minutes` starts a new `session_id` per `user_id`.
3. Compute a **7-day rolling revenue sum** per `user_id` using a true time-range window frame (not a 7-row frame).
4. Write the SQL transformation to build an **SCD Type 2** dimension table (`dim_customer_tier`) with `valid_from`, `valid_to`, and `is_current` collapsing consecutive identical tier rows.

### Acceptance Criteria
* Queries run cleanly on PostgreSQL 15+ / DuckDB without Cartesian joins or `OFFSET` hacks.
* Rolling window handles users with missing days accurately (`RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW`).
* SCD Type 2 produces gap-free, non-overlapping `[valid_from, valid_to)` intervals.
* **Model Solution:** [View Solution 2](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-2)

---

## Exercise 3: Kafka Partitioning, Hot-Key Mitigation & Consumer Lag Diagnosis
* **Difficulty:** Tier 1 (Foundational Senior) | **Estimated Time:** 40 min

### Scenario
Your `payments.events` topic has `24` partitions keyed by `merchant_id`. During a flash sale, **one mega-merchant** generates `45%` of total traffic (`90,000 EPS`). Partition `7` hits `18 million` messages of lag while the other `23` partitions sit at `< 200` lag.

### Requirements
1. Diagnose why scaling the consumer group from `12` to `24` pods (or `48` pods) fails to resolve the lag on Partition `7`.
2. Design a **salted partition key strategy** (`merchant_id#salt`) that preserves per-order ordering where needed while distributing load across multiple partitions, plus how downstream aggregation recombines salted keys.
3. Provide the exact CLI commands to inspect partition skew and consumer group lag per partition.

### Acceptance Criteria
* Explains Kafka's 1-partition-to-1-consumer concurrency ceiling clearly.
* Provides a concrete producer key function + downstream two-phase aggregation design without breaking idempotency.
* Includes runnable `kafka-consumer-groups.sh` / PromQL diagnostic checks.
* **Model Solution:** [View Solution 3](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-3)

---

## Exercise 4: Schema Registry Compatibility Evolution (Avro / Protobuf)
* **Difficulty:** Tier 1 (Foundational Senior) | **Estimated Time:** 35 min

### Scenario
Topic `orders.placed-value` uses Avro with `BACKWARD_TRANSITIVE` compatibility in Schema Registry. Version 1 has fields `order_id (string)`, `amount (double)`, and `status (enum: NEW, PAID)`. Product engineering requests three changes:
* Add `discount_cents (long)`
* Rename `amount (double)` to `amount_cents (long)`
* Add enum symbol `REFUNDED` to `status`

### Requirements
1. Classify each of the three changes as **compatible** or **breaking** under `BACKWARD_TRANSITIVE` and explain why.
2. Design a zero-downtime **Expand-and-Contract** migration plan to safely adopt all three changes.
3. Write the valid Avro Version 2 schema (strictly English identifiers) that passes Registry validation.

### Acceptance Criteria
* Correctly identifies that renaming/retyping `amount` is breaking and adding an enum symbol requires a default/unknown fallback or `FORWARD`-safe handling depending on reader/writer order.
* Provides step-by-step rollout order (Consumers -> Producers -> Backfill -> Deprecation).
* Valid Avro JSON with proper `default` values on all newly added fields.
* **Model Solution:** [View Solution 4](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-4)

---

## Exercise 5: Flink Event-Time Tumbling/Sliding Windows, Watermarks & Late Data
* **Difficulty:** Tier 2 (Senior) | **Estimated Time:** 50 min

### Scenario
IoT edge gateways send device telemetry to a `16`-partition Kafka topic. Some cellular gateways buffer offline data for up to `90 seconds` routinely, and occasionally up to `10 minutes`. Two partitions carry low-volume staging devices that go silent for hours.

### Requirements
1. Configure a Flink `WatermarkStrategy` that tolerates `90 seconds` of normal out-of-orderness **without letting idle partitions stall the global watermark**.
2. Compute `5-minute` tumbling averages of `temperature_c` per `device_id`, allowing `5 minutes` of `allowedLateness` for updated emissions, and capture anything later into a **late-data side output** (`OutputTag`).
3. Specify checkpointing and RocksDB state settings to prevent unbounded state growth.

### Acceptance Criteria
* Uses `forBoundedOutOfOrderness(Duration.ofSeconds(90))` combined with `.withIdleness(Duration.ofMinutes(1))`.
* Properly separates on-time updates vs late side output so no data is silently dropped.
* Includes explicit TTL / incremental RocksDB configuration.
* **Model Solution:** [View Solution 5](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-5)

---

## Exercise 6: ClickHouse Table Design (`ORDER BY`, `PARTITION BY`, Materialized View & Codecs)
* **Difficulty:** Tier 2 (Senior) | **Estimated Time:** 50 min

### Scenario
You are ingesting `60,000` API access logs/sec (`5.18 billion rows/day`). Primary dashboards filter by `tenant_id`, `endpoint_group`, and `event_ts` (last 1h to 30d), computing request counts, error counts (`status >= 500`), and **p95/p99 latency**. Retention is `30 days` for raw logs and `365 days` for 1-minute summaries.

### Requirements
1. Design the `ReplicatedMergeTree` raw table DDL with optimal `ORDER BY`, `PARTITION BY`, `TTL`, `LowCardinality`, and compression `CODEC`s.
2. Design an `AggregatingMergeTree` 1-minute summary table plus a `MATERIALIZED VIEW` that incrementally populates it using `-State` combinators (`countState`, `sumState`, `quantileState`).
3. Write the `SELECT` query against the rollup table using `-Merge` combinators to retrieve p99 latency for a given tenant over 7 days.

### Acceptance Criteria
* Raw table uses coarse monthly/daily partitioning (not hourly/tenant) and optimal `ORDER BY` prefix.
* Materialized View writes strictly to a separate target table (never inline storage) and avoids `quantile` re-averaging mistakes by using `quantileState` / `quantileMerge`.
* Includes tailored codecs (`DoubleDelta`, `T64`, `ZSTD`).
* **Model Solution:** [View Solution 6](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-6)

---

## Exercise 7: Safe PostgreSQL & SQL Server CDC / Bulk Extraction Without OLTP Impact
* **Difficulty:** Tier 2 (Senior) | **Estimated Time:** 45 min

### Scenario
A mission-critical `orders` table (`800 GB`, `2,500 writes/sec`) lives on PostgreSQL 16 (and a sibling `ledger` table lives on SQL Server). A junior engineer proposed running `SELECT * FROM orders OFFSET ...` every 15 minutes against Primary, which caused production lock contention and CPU spikes.

### Requirements
1. Replace the polling anti-pattern with a safe **PostgreSQL Debezium CDC** configuration (including replication slot protection and incremental snapshotting).
2. Design a safe **keyset-paginated** bulk backfill strategy for SQL Server using Snapshot Isolation (`RCSI`) without `WITH (NOLOCK)`.
3. List the exact OLTP guardrail metrics and Postgres/SQL Server settings required to protect Primary storage and IOPS.

### Acceptance Criteria
* Configures `max_slot_wal_keep_size`, heartbeat topic (`heartbeat.interval.ms`), and `snapshot.mode=initial` with incremental signaling.
* Explains why `OFFSET` degrades to $O(N)$ and why `NOLOCK` causes phantom/duplicate reads.
* Includes concrete DBA safety SQL & Debezium JSON config.
* **Model Solution:** [View Solution 7](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-7)

---

## Exercise 8: High-Cardinality Telemetry Pipeline & Multi-Tier Rollups
* **Difficulty:** Tier 2 (Senior) | **Estimated Time:** 55 min

### Scenario
An observability platform tracks `120,000` spans/sec with high-cardinality tags (`trace_id`, `user_id`, `container_id`, `http_route`). Storing everything in Prometheus caused OOM crashes (`20 million` active time series), while querying raw 90-day ClickHouse spans for 30-day SLO dashboards takes `45 seconds`.

### Requirements
1. Propose a **dual-store observability boundary**: what belongs in Prometheus vs ClickHouse.
2. Design a **3-tier rollup strategy** (`raw` 7d -> `1m` 90d -> `1h` 2yr) that keeps 30-day SLO queries under `300 ms`.
3. Define how to safely extract RED metrics (Rate, Errors, Duration histograms) from high-cardinality spans without label explosion.

### Acceptance Criteria
* Clearly caps Prometheus label cardinality and moves unbounded dimensions to ClickHouse.
* Shows exact rollup tier retention, storage savings math, and query routing strategy.
* Prevents histogram distortion across rollups (using `quantilesTDigestState` or fixed bucket counts).
* **Model Solution:** [View Solution 8](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-8)

---

## Exercise 9: End-to-End Data Quality Circuit Breaker & Reconciliation Design
* **Difficulty:** Tier 3 (Senior -> Staff) | **Estimated Time:** 60 min

### Scenario
Last quarter, an upstream checkout deployment introduced a silent bug that set `tax_amount = 0` for `EU` orders. Schema validation passed, and incorrect financials flowed into executive dashboards and partner payouts for 3 days before discovery.

### Requirements
1. Design a **Write-Audit-Publish (WAP)** pipeline pattern on Apache Iceberg so bad batches never reach production consumers.
2. Define **4 concrete quality gates** (schema, completeness, statistical anomaly / z-score vs 7-day baseline, and cross-system source-to-sink reconciliation).
3. Write the SQL reconciliation query + Python circuit-breaker logic that aborts table promotion and triggers a PagerDuty alert if discrepancy `> 0.05%`.

### Acceptance Criteria
* Uses Iceberg branching (`staging` branch -> audit checks -> fast-forward merge to `main`).
* Catches silent semantic/distribution drift even when schemas are 100% valid.
* Includes concrete reconciliation SQL and automated gate logic.
* **Model Solution:** [View Solution 9](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-9)

---

## Exercise 10: Iceberg Lakehouse Small-File Compaction & Hot/Cold Query Strategy
* **Difficulty:** Tier 3 (Senior -> Staff) | **Estimated Time:** 60 min

### Scenario
A Flink job streams `40,000 EPS` into an Apache Iceberg table on S3 with `30-second` checkpoints across `24` parallel writers. After 48 hours, the table has `138,000` tiny Parquet files (~`600 KB` each). Trino queries over 7 days now take `4 minutes` just in metadata planning and S3 `GET` overhead. Meanwhile, analysts want seamless queries spanning today's real-time data (ClickHouse) and 3-year history (Iceberg).

### Requirements
1. Diagnose the exact math behind the `138,000` small files and tune Flink commit/buffering behavior to cut raw file creation by `>= 10x`.
2. Write the Apache Iceberg maintenance commands (`rewrite_data_files`, `rewrite_manifests`, `expire_snapshots`, `remove_orphan_files`) with safe retention intervals.
3. Architect a **Hot/Cold unified query pattern** combining ClickHouse (last 30d) and Iceberg (historical) without double-counting boundary days.

### Acceptance Criteria
* Shows exact file count math (`writers * checkpoints/day * partitions`) and fixes upstream + downstream.
* Target compacted file size is `128–512 MB` with Z-order / sort order aligned to common filters.
* Clean boundary cutoff predicate (`event_date >= cutoff` vs `event_date < cutoff`) prevents overlap.
* **Model Solution:** [View Solution 10](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-10)

---

## Exercise 11: Kubernetes Stateful Deployment, Graceful Shutdown & KEDA Lag Scaling
* **Difficulty:** Tier 3 (Senior -> Staff) | **Estimated Time:** 60 min

### Scenario
Your Python/Kafka ingestion workers run on Kubernetes. During rolling deployments or HPA scale-downs, pods get `SIGKILL`ed mid-batch, causing duplicate inserts into ClickHouse and repeated Kafka consumer group rebalance storms lasting `2–3 minutes`.

### Requirements
1. Write a production-grade Kubernetes **KEDA `ScaledObject`** scaling consumer replicas from `4` to `24` (matching partition count) based on Kafka consumer group lag, with cooldown/stabilization windows to prevent flapping.
2. Implement **graceful shutdown** (`SIGTERM` handler + `terminationGracePeriodSeconds` + `PodDisruptionBudget` + `CooperativeStickyAssignor`) so pods finish their in-flight batch and commit offsets cleanly before exiting.
3. Configure anti-affinity and resource requests/limits suitable for stateful data workloads.

### Acceptance Criteria
* Valid KEDA `ScaledObject` YAML + `PodDisruptionBudget` YAML + Python `SIGTERM` shutdown loop.
* `maxReplicaCount` never exceeds topic partition count (`24`).
* Rebalance disruption minimized via cooperative rebalancing and proper termination grace period.
* **Model Solution:** [View Solution 11](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-11)

---

## Exercise 12: End-to-End Production Incident Triage (Multi-Layer Cascading Failure)
* **Difficulty:** Tier 3 (Staff / Principal Capstone) | **Estimated Time:** 75 min

### Scenario
At **02:15 UTC**, PagerDuty fires three simultaneous alerts on your real-time telemetry pipeline (`Kafka -> Flink -> ClickHouse`):
1. `KafkaConsumerLagHigh`: `telemetry.raw` lag jumped from `5,000` to `42,000,000` messages in 20 minutes.
2. `FlinkCheckpointFailed`: 4 consecutive checkpoints timed out at `120s`; `Sink: ClickHouse` reports `backPressuredTimeMsPerSecond = 1000`.
3. `ClickHouseInsertErrors`: Logs show `DB::Exception: Too many parts (300) in partition 202604. Merges are processing significantly slower than inserts.`

### Requirements
1. Identify the **true root cause** versus downstream symptoms using sink-to-source triage.
2. Write the exact **first 15 minutes containment & stabilization steps** (without losing data or dropping the table).
3. Write the **diagnostic queries & PromQL checks** to verify ClickHouse merge recovery, Flink checkpoint restoration, and Kafka lag burn-down.
4. Propose **3 permanent architectural/config fixes** for the postmortem action items so this failure class cannot recur.

### Acceptance Criteria
* Correctly identifies ClickHouse micro-batching / merge backlog as the root cause driving Flink backpressure -> checkpoint timeouts -> Kafka lag.
* Never recommends unsafe fixes (like blindly increasing `parts_to_throw_insert` to `10000` or dropping Kafka lag).
* Provides runnable ClickHouse `system.parts` / `system.merges` SQL, Flink tuning, and postmortem safeguards.
* **Model Solution:** [View Solution 12](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md#solution-12)

---

**Navigation:** [← Chapter 020: Senior System Design, Standards & Interviews](../020_Senior_System_Design_Standards_and_Interviews/020_Senior_System_Design_Standards_and_Interviews_English.md) | [Chapter 022: Solutions, Runbooks & Glossary →](../022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md)
