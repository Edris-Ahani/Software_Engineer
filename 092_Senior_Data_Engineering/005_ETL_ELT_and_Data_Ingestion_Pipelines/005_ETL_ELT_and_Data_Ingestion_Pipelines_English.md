# Chapter 005: ETL, ELT, and Data Ingestion Pipelines

[Persian Version](005_ETL_ELT_and_Data_Ingestion_Pipelines_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives and Prerequisites

By the end of this chapter, you will be able to:

- Evaluate **ETL vs. ELT** architectural trade-offs across governance, PII masking, replayability, and compute economics.
- Select and implement the right ingestion pattern: **Push vs. Pull**, **Full Load**, **Incremental Watermark**, **Log-Based CDC (Debezium)**, and the **Transactional Outbox** pattern.
- Handle **schema drift** safely without silently corrupting downstream tables or halting production ingestion.
- Execute **idempotent backfills and historical reprocessing** without introducing duplicate records.
- Design production orchestration **DAGs** (Airflow/Dagster principles) with retries, SLAs, partition-aware tasks, and **Dead Letter Queues (DLQ) / Quarantine** routing.

**Prerequisites:** Completion of [Chapter 003](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_English.md) and [Chapter 004](../004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_English.md).

Runnable reference in this repository: [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py)

---

## 2. ETL vs. ELT Architectural Trade-Offs

```text
ETL (Transform BEFORE Landing):
[OLTP / API] --> [Extract] --> [Transform / Mask PII / Validate] --> [Load Curated Warehouse]

ELT (Land Raw FIRST, Transform IN Warehouse/Lakehouse):
[OLTP / API] --> [Extract] --> [Load Immutable Raw/Bronze] --> [SQL / dbt / Spark Transform] --> [Silver / Gold]
```

| Dimension | ETL (Extract-Transform-Load) | ELT (Extract-Load-Transform) |
| :--- | :--- | :--- |
| **Raw Data Replayability** | Hard; dropped fields or buggy transforms require re-extracting from source | High; raw immutable Bronze data stays in S3/warehouse for cheap replay |
| **PII & Compliance Boundary** | Strong; sensitive fields are hashed/redacted before entering analytical storage | Requires strict Bronze access controls, column-level encryption, or hybrid EtLT |
| **Compute Scalability** | Bound by external ETL worker fleet (Python/Spark/Flink) | Leverages elastic warehouse/lakehouse SQL engines (ClickHouse, Snowflake, Spark) |
| **Best Fit** | Streaming enrichment, strict PII scrubbing (HIPAA/PCI), edge normalization | Modern lakehouses, fast analytical iteration with dbt, audit-ready raw archives |

> **Senior Reality (Hybrid EtLT):** Production platforms frequently run a lightweight pre-load **"t"** (schema validation, PII tokenization, compression to Parquet) followed by heavy warehouse **"T"** (business joins, SCD Type 2, metric rollups).

---

## 3. Data Ingestion Patterns Compared

| Pattern | Mechanism | Captures Deletes? | Source DB Load | Operational Complexity |
| :--- | :--- | :--- | :--- | :--- |
| **Full Load (Snapshot)** | Dump entire table per run | Yes (via full replace) | Very High | Low (acceptable only for small `< 1M` row dims) |
| **Incremental Watermark (Pull)** | `WHERE updated_at > :last_watermark` | **No** (hard deletes vanish!) | Medium (needs index on `updated_at`) | Low–Medium |
| **Log-Based CDC (Debezium)** | Tail WAL / Binlog / Transaction Log | **Yes** (`op = 'd'` tombstone) | Very Low (sequential log read) | Medium–High (replication slots, WAL retention) |
| **Transactional Outbox (Push/CDC)** | App writes domain entity + `outbox_events` row in **one ACID TX** | Explicit domain event | Low | Medium (requires backend team partnership) |

### 3.1 Why Transactional Outbox Beats Dual Writes

If a microservice updates PostgreSQL and then calls `kafka.produce()` separately, a crash between the two calls creates permanent inconsistency. Writing both the state mutation and the outbound event into an `outbox_events` table inside the **same database transaction**, then tailing `outbox_events` via Debezium CDC, guarantees atomic event publication without two-phase commit (2PC).

```text
+-------------------------------------------------------+
| Microservice ACID Transaction (PostgreSQL)            |
|  1. INSERT INTO orders (...) VALUES (...);            |
|  2. INSERT INTO outbox_events (id, topic, payload);   |
|  COMMIT;                                              |
+---------------------------+---------------------------+
                            | WAL stream
                            v
                 +---------------------+       +----------------------+
                 | Debezium Connector  | ----> | Kafka / Redpanda     |
                 | (Outbox Router SMT) |       | (prod.orders.events) |
                 +---------------------+       +----------------------+
```

---

## 4. Schema Drift, Quarantine (DLQ), and Idempotent Backfills

### 4.1 Handling Schema Drift

Upstream teams add columns, widen numeric types, or change JSON nesting. Classify every schema change into three policies:

1. **Additive / Backward-Compatible (e.g., new optional column):** Auto-evolve target table (`mergeSchema`) or store overflow fields in a `JSONB` / `VARIANT` `_extra_payload` column.
2. **Breaking Change (e.g., column removed or `int` -> `string`):** Reject at the Schema Registry boundary or route violating records to a **Dead Letter Queue (DLQ)** with error reason, raw payload, and ingestion timestamp—never silently coerce corrupted values to `NULL`.
3. **Contract Violation Alerting:** Trigger PagerDuty/Slack alerts when DLQ rate exceeds a threshold (e.g., `> 0.5%` of batch rows).

### 4.2 Idempotent Backfilling and Reprocessing

Never build a pipeline that blindly `INSERT`s records for a date range. A pipeline is backfill-safe when every run operates on an explicit logical window (`logical_date` / `ds`) using one of two atomic patterns:

1. **Delete-Write / Dynamic Partition Overwrite (Batch Lakehouse & SQL):**
   ```sql
   -- Idempotent partition replacement inside a single transaction
   BEGIN;
   DELETE FROM silver_orders_daily
   WHERE order_date = DATE '2026-01-15';

   INSERT INTO silver_orders_daily (order_date, customer_id, net_amount_cents)
   SELECT order_date, customer_id, SUM(amount_cents)
   FROM bronze_orders_deduped
   WHERE order_date = DATE '2026-01-15'
   GROUP BY order_date, customer_id;
   COMMIT;
   ```
2. **Staging Table + `MERGE` / Partition Swap:** Build the new partition in `stg_orders_2026_01_15`, run data quality gates (row count, null checks, sum reconciliation), and atomically swap or `MERGE` into production only if all gates pass (**Write-Audit-Publish / WAP** pattern).

---

## 5. Orchestration Principles (Airflow / Dagster)

Modern orchestrators represent pipelines as **Directed Acyclic Graphs (DAGs)** of idempotent tasks or data assets.

```python
# Conceptual Airflow-style idempotent DAG structure (parameterized by logical date)
from datetime import datetime, timedelta


def build_dag_spec() -> dict[str, object]:
    """Declarative specification illustrating senior orchestration defaults."""
    return {
        "dag_id": "orders_daily_elt_v2",
        "schedule": "0 2 * * *",
        "catchup": False,
        "max_active_runs": 1,
        "default_args": {
            "owner": "core-data-platform",
            "retries": 3,
            "retry_delay": timedelta(minutes=5),
            "retry_exponential_backoff": True,
            "execution_timeout": timedelta(minutes=45),
            "sla": timedelta(hours=1),
        },
        "tasks": [
            "extract_incremental_to_bronze",  # Uses {{ data_interval_start }} .. {{ data_interval_end }}
            "validate_bronze_schema_and_dlq", # Routes bad rows to quarantine; fails if DLQ > 1%
            "stage_silver_partition",         # Write-Audit-Publish staging
            "audit_silver_quality_gates",     # Row count, uniqueness, financial reconciliation
            "publish_silver_partition",       # Atomic swap / MERGE into production table
        ],
    }
```

**Airflow vs. Dagster Quick Comparison:**
- **Apache Airflow:** Task-centric DAG scheduler with massive ecosystem of providers; ideal when orchestrating heterogeneous external compute (Spark, dbt, Snowflake, K8sPodOperator).
- **Dagster:** Software-Defined Asset (SDA) centric; tracks data lineage, partition status, and asset freshness natively with stronger local testing ergonomics.

---

## 6. Common Mistakes and Pitfalls

1. **Using `datetime.now()` Inside DAG Tasks:** Using wall-clock `now()` instead of the scheduler's logical execution window (`data_interval_start` / `data_interval_end`) makes historical backfills impossible.
2. **Unmonitored PostgreSQL Replication Slots in CDC:** If a Debezium connector crashes for 48 hours and its replication slot stays open, PostgreSQL retains WAL files until the primary database disk fills up and crashes production! Always set `max_slot_wal_keep_size` and alert on slot lag.
3. **Timestamp Watermark Gaps:** Querying `WHERE updated_at > :watermark` misses in-flight uncommitted transactions whose timestamps were assigned before commit. Use a lookback overlap window (e.g., `watermark - 5 minutes`) combined with downstream idempotent deduplication, or switch to log-based CDC.
4. **Silently Dropping Bad Records:** Dropping malformed rows without writing them to a DLQ causes permanent financial discrepancies that are impossible to debug later.

---

## 7. Hands-On Exercise: Idempotent Ingestion with DLQ and Replay

Run the repository's ETL and data quality example:

```bash
python examples/001_etl_pipeline_and_data_quality.py
```

On Windows automated shells:

```powershell
cmd /c python examples/001_etl_pipeline_and_data_quality.py
```

**Your Task:**
1. Examine how [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py) separates valid records from quarantined records.
2. Add a simulated **watermark checkpoint file** (`checkpoint.json`) that stores the highest processed `event_ts` and a 5-minute lookback overlap window.
3. Introduce a **schema drift record** (an unexpected extra JSON field `promo_code` and a malformed non-numeric `amount`) and verify:
   - Additive fields are preserved without crashing.
   - Malformed records are routed to the DLQ with an explicit `error_reason`.
   - Re-running the same logical date partition twice produces zero duplicate rows in the curated output.

**Acceptance Criteria:**
- Re-running a backfill window is 100% idempotent (identical output hash and row count).
- DLQ captures 100% of invalid records with raw payload + failure reason.
- Pipeline exits non-zero if the DLQ ratio exceeds a configurable threshold (e.g., `10%`).

---

## 8. Official Documentation and References

- [Debezium Documentation — Outbox Event Router & PostgreSQL Connector](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Apache Airflow Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Dagster Software-Defined Assets Guide](https://docs.dagster.io/concepts/assets/software-defined-assets)
- [Write-Audit-Publish (WAP) Pattern — Apache Iceberg / Nessie](https://iceberg.apache.org/docs/latest/branching/)

---

**Navigation:** [Previous: Chapter 004 — Analytical SQL Deep Dive](../004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_English.md) | [Next: Chapter 006 — Distributed Systems for Data Engineers](../006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_English.md)
