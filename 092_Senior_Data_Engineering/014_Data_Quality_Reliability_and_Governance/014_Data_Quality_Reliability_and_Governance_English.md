# Chapter 014: Data Quality, Reliability, and Governance

> **Navigation:** [Persian Version (نسخه فارسی)](./014_Data_Quality_Reliability_and_Governance_Persian.md) | [Course Index](../README_English.md) | [Running the Lab](../RUNNING_English.md)

---

## Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Operationalize the **six dimensions of data quality** (Completeness, Accuracy, Consistency, Uniqueness, Timeliness/Freshness, and Validity) as automated assertions in batch and streaming pipelines.
- Author versioned **Data Contracts** combining structural schemas, semantic invariants, ownership metadata, and freshness/completeness SLAs.
- Implement **shift-left validation gates** using Great Expectations, Soda, dbt tests, or custom lightweight validators, coupled with **Quarantine / Dead Letter Queue (DLQ)** replay workflows.
- Design **Circuit Breakers** (Write-Audit-Publish / WAP) that halt corrupted releases before poisoning executive dashboards or ML feature stores.
- Execute end-to-end **Data Reconciliation** (row counts, cryptographic checksums, aggregate parity) across source OLTP systems and analytical targets.
- Establish **Data Lineage**, **Data Catalogs**, and **Security/PII Governance** including tokenization, RBAC, and GDPR right-to-erasure in immutable append-only systems.

### Prerequisites
- Familiarity with ETL/ELT pipelines, schema registries, and analytical table patterns (Chapters 004–013).
- Reference workspace file: [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py).

---

## Core Concepts & Internals

### 1. The Six Dimensions of Production Data Quality
Silent data corruption is far more damaging than a hard crash: a broken pipeline triggers an immediate alert, whereas silently duplicated revenue rows corrupt quarterly decisions for weeks.

| Dimension | Definition | Automated Production Check | Typical Failure Mode |
| :--- | :--- | :--- | :--- |
| **Completeness** | Required fields and expected volumes are present | `null_ratio < 0.001`; daily row count within $\pm 3\sigma$ | Upstream producer drops optional field or stalls |
| **Accuracy** | Values reflect real-world ground truth | Cross-source reconciliation vs. payment gateway ledger | Currency conversion bug or wrong unit (`cents` vs `USD`) |
| **Consistency** | Agreement across datasets and derived views | Foreign-key integrity; `sum(line_items) == order_total` | Partial write or unsynchronized dimension tables |
| **Uniqueness** | Zero unintended duplicate business entities | `COUNT(*) == COUNT(DISTINCT event_id)` per partition | At-least-once Kafka redelivery without dedup |
| **Timeliness / Freshness** | Data arrives within agreed latency SLO | `now() - max(event_time) < 5 minutes` | Consumer lag spike or stuck Airflow task |
| **Validity** | Conformance to domain rules, types, and formats | Regex, enums, numeric bounds (`amount >= 0`) | Negative latency, invalid ISO-4217 currency code |

### 2. Data Contracts (Schema + Semantics + SLAs)
A **Data Contract** is a machine-enforceable agreement between a data producer (application engineering team) and downstream consumers (data/ML teams). Unlike passive schemas that only validate wire types, a contract specifies:
1. **Structural Schema:** Field names, strict data types, nullability, and backward-compatible evolution rules (Avro/Protobuf/JSON Schema).
2. **Semantic Constraints:** Business invariants (`net_amount <= gross_amount`, valid status transitions, PII classification tags).
3. **Operational SLAs:** Availability (99.9%), freshness (p99 < 2 min), expected volume bands, and explicit breaking-change deprecation windows (e.g., 30 days).
4. **Ownership & Escalation:** Team Slack/PagerDuty handle and Git repository owning the producer contract.

### 3. Validation Gates, Quarantine/DLQ, and Circuit Breakers
Production pipelines combine **record-level quarantine** (keep valid records flowing while isolating bad ones) with **batch/window circuit breakers** (halt promotion if the error ratio crosses a critical threshold):

```text
+-------------------+     +------------------------------+     +----------------------------+
| Upstream Producer | --> | Shift-Left Validation Gate   | --> | Staging / Branch Table     |
| (CI Contract Test)|     | (Schema + Domain + PII Rules)|     | (Unpublished Snapshot)     |
+-------------------+     +--------------+---------------+     +-------------+--------------+
                                         |                                   |
                         Invalid Records |                   Circuit Breaker | (Audit Gate:
                         (Per-Record)    v                   Error Rate < 1% |  Row Parity,
                          +----------------------------+     Freshness OK)   |  No Dupes)
                          | Quarantine / DLQ Store     |                     v
                          | (Payload + Error Metadata  |          +----------+-----------+
                          |  + Schema Version + Offset)|          | Pass?                |
                          +--------------+-------------+          +----+------------+----+
                                         |                             | YES        | NO
                               Fix Bug & | Replay CLI                  v            v
                                         |                    +--------------+  +------------------+
                                         +------------------> | Atomic Swap  |  | Abort & Alert    |
                                                              | Production   |  | (Zero Poisoning) |
                                                              +--------------+  +------------------+
```

**Choosing the right validation framework:**
- **Great Expectations / Soda Core:** Rich declarative rule suites, data docs, and anomaly detection for batch warehouses/lakehouses.
- **dbt Tests (`not_null`, `unique`, `relationships`, `dbt-expectations`):** Ideal inside SQL transformation layers (Silver -> Gold) with native lineage integration.
- **Custom In-Process Validators (Pydantic / Pandera / Flink ProcessFunction):** Mandatory for sub-second streaming pipelines where external validation engines introduce unacceptable latency.

### 4. Data Reconciliation Patterns
Even when schema checks pass, silent record drops occur across network hops. Senior data engineers run automated **reconciliation jobs** across pipeline boundaries:
- **Level 1 — Count Parity:** Compare `COUNT(*)` and `COUNT(DISTINCT business_key)` per time window between source OLTP and target warehouse.
- **Level 2 — Aggregate Parity:** Compare `SUM(amount_cents)`, `MIN(ts)`, and `MAX(ts)` grouped by business date and currency.
- **Level 3 — Row-Level Hash Diff:** Compute deterministic `SHA256` or `xxHash64` per row and XOR-aggregate hashes per partition (`bitXor(cityHash64(*))`) to locate the exact missing or mutated keys in $O(N)$ time.

### 5. Data Lineage, Catalogs, and PII / GDPR Governance
- **Data Lineage (OpenLineage / Marquez / DataHub / OpenMetadata):** Tracks **table-level** and **column-level** dependencies from upstream Kafka topics through Flink/dbt jobs to BI dashboards. Essential for blast-radius analysis before a schema change and root-cause analysis during incidents.
- **Security & Access Control:** Enforce **RBAC** (Role-Based Access Control) and **ABAC** (Attribute-Based Access Control) via tag-based masking policies (`pii_email`, `pii_ssn`) so analysts read masked hashes while authorized compliance roles access cleartext.
- **GDPR Right-to-Erasure in Append-Only Systems:** Deleting a single user across immutable Kafka logs and multi-terabyte Parquet/ClickHouse files is expensive. Use **Crypto-Shredding**:
  1. Encrypt each user's PII columns using a per-user Data Encryption Key (DEK) stored in a dedicated Key Management Store (`user_key_vault`).
  2. Store encrypted blobs in append-only logs and historical Parquet partitions.
  3. On a GDPR erasure request, **permanently delete the user's DEK** (plus run asynchronous table compaction/DELETE on hot Lakehouse tables). All historical backups and immutable logs immediately become cryptographically unreadable.

---

## Production Examples & Configurations

### 1. Data Contract Specification (YAML)
```yaml
# contracts/orders_v2.contract.yaml
contract_id: "orders.checkout_completed"
version: "2.1.0"
owner:
  team: "payments-platform"
  slack: "#payments-data-oncall"
sla:
  freshness_p99_seconds: 120
  availability_percent: 99.9
  max_quarantine_rate_percent: 0.5
schema:
  format: "json_schema"
  compatibility: "BACKWARD"
  fields:
    - name: "event_id"
      type: "string"
      nullable: false
      unique: true
    - name: "customer_email"
      type: "string"
      classification: "PII_DIRECT"
      masking_policy: "sha256_salted"
    - name: "gross_amount_cents"
      type: "integer"
      constraints: { min: 1, max: 100000000 }
    - name: "currency"
      type: "string"
      allowed_values: ["USD", "EUR", "GBP"]
quality_gates:
  circuit_breaker:
    halt_on_quarantine_ratio_above: 0.01
    halt_on_volume_drop_percent_below: 50
```

### 2. Validation Gate, DLQ Quarantine, and Circuit Breaker (Python)
This production pattern aligns with [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py), enforcing strict validation, structured DLQ metadata, PII pseudonymization, and a circuit breaker:

```python
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any

VALID_CURRENCIES = {"USD", "EUR", "GBP"}
MAX_QUARANTINE_RATIO = 0.01


@dataclass(frozen=True)
class ValidationResult:
    valid_records: list[dict[str, Any]]
    dlq_records: list[dict[str, Any]]
    quarantine_ratio: float


def hash_pii(value: str, salt: str) -> str:
    """Return deterministic salted SHA-256 hash for PII pseudonymization."""
    return hashlib.sha256(f"{salt}:{value.strip().lower()}".encode("utf-8")).hexdigest()


def validate_and_partition_batch(
    raw_batch: list[dict[str, Any]],
    pii_salt: str,
    contract_version: str = "2.1.0",
) -> ValidationResult:
    """Validate batch records, route failures to DLQ, and trigger circuit breaker."""
    valid_records: list[dict[str, Any]] = []
    dlq_records: list[dict[str, Any]] = []
    seen_event_ids: set[str] = set()

    for idx, record in enumerate(raw_batch):
        errors: list[str] = []
        event_id = record.get("event_id")
        amount = record.get("gross_amount_cents")
        currency = record.get("currency")
        email = record.get("customer_email")

        if not isinstance(event_id, str) or not event_id:
            errors.append("MISSING_EVENT_ID")
        elif event_id in seen_event_ids:
            errors.append("DUPLICATE_EVENT_ID")

        if not isinstance(amount, int) or amount <= 0:
            errors.append("INVALID_GROSS_AMOUNT")

        if currency not in VALID_CURRENCIES:
            errors.append(f"UNSUPPORTED_CURRENCY:{currency}")

        if not isinstance(email, str) or "@" not in email:
            errors.append("INVALID_EMAIL")

        if errors:
            dlq_records.append(
                {
                    "failed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "contract_version": contract_version,
                    "batch_index": idx,
                    "error_codes": errors,
                    "raw_payload": json.dumps(record, sort_keys=True),
                }
            )
            continue

        seen_event_ids.add(event_id)
        sanitized = dict(record)
        sanitized["customer_email_hash"] = hash_pii(email, pii_salt)
        sanitized.pop("customer_email", None)
        valid_records.append(sanitized)

    total = max(len(raw_batch), 1)
    quarantine_ratio = len(dlq_records) / total

    # Circuit breaker: stop promotion before bad upstream release poisons Gold tables
    if quarantine_ratio > MAX_QUARANTINE_RATIO:
        raise RuntimeError(
            f"Circuit breaker tripped: quarantine_ratio={quarantine_ratio:.4f} "
            f"exceeds threshold {MAX_QUARANTINE_RATIO:.4f}"
        )

    return ValidationResult(valid_records, dlq_records, quarantine_ratio)
```

### 3. Automated Cross-System Reconciliation SQL (Source vs. Target)
```sql
-- Daily aggregate & hash parity check between OLTP mirror and Gold warehouse table
WITH source_agg AS (
    SELECT
        DATE(created_at) AS business_date,
        currency,
        COUNT(*) AS row_count,
        SUM(gross_amount_cents) AS total_amount_cents
    FROM oltp_replica.orders
    WHERE created_at >= CURRENT_DATE - INTERVAL '1 day'
      AND created_at < CURRENT_DATE
    GROUP BY 1, 2
),
target_agg AS (
    SELECT
        DATE(created_at) AS business_date,
        currency,
        COUNT(*) AS row_count,
        SUM(gross_amount_cents) AS total_amount_cents
    FROM gold.fct_orders
    WHERE created_at >= CURRENT_DATE - INTERVAL '1 day'
      AND created_at < CURRENT_DATE
    GROUP BY 1, 2
)
SELECT
    COALESCE(s.business_date, t.business_date) AS business_date,
    COALESCE(s.currency, t.currency) AS currency,
    COALESCE(s.row_count, 0) - COALESCE(t.row_count, 0) AS row_diff,
    COALESCE(s.total_amount_cents, 0) - COALESCE(t.total_amount_cents, 0) AS amount_diff
FROM source_agg s
FULL OUTER JOIN target_agg t
    ON s.business_date = t.business_date AND s.currency = t.currency
WHERE COALESCE(s.row_count, 0) <> COALESCE(t.row_count, 0)
   OR COALESCE(s.total_amount_cents, 0) <> COALESCE(t.total_amount_cents, 0);
```

---

## Common Mistakes & Pitfalls

1. **Write-Only Dead Letter Queues ("DLQ Graveyards"):** Routing bad records to a DLQ without monitoring DLQ volume, storing schema version/error reason, or building an automated **replay CLI** simply hides data loss under the rug.
2. **Unsalted Hashing of PII (`SHA256(email)` or `SHA256(phone)`):** Phone numbers and common email lists are trivially reversed via rainbow tables. Always use keyed HMAC (`HMAC-SHA256`) with rotated KMS-backed secrets or proper tokenization vaults.
3. **Alert Fatigue from Static Thresholds:** Setting alerts on every single bad row or hard-coding `row_count > 10000` causes weekend false alarms and leads engineers to mute alerts. Use seasonal baselines and tiered severity (warn vs. circuit-breaker halt).
4. **Validating Only at the Gold Layer:** Catching corrupt records only after multi-hour Spark/dbt runs wastes compute and leaks bad data into intermediate Silver tables. Always **shift validation left** to producer CI and Bronze ingestion.
5. **No Idempotent Replay Strategy:** Replaying fixed DLQ records without deduplication keys (`event_id`) or `MERGE` semantics creates duplicate metrics in downstream tables.
6. **Ignoring Semantic Drift:** A producer changing `amount` from dollars to cents passes every JSON Schema type check (`integer`), yet inflates revenue 100x. Pair schema checks with statistical distribution bounds.

---

## Hands-on Exercise

### Objective
Extend the data quality and ETL pipeline in [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py) with a production-grade DLQ replay workflow, circuit breaker, and reconciliation check.

### Tasks
1. Run [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py) and inspect which records pass validation and which are quarantined.
2. Add a **Data Contract validator** that enforces: non-null `event_id`, uniqueness within the batch, valid currency allowlist, non-negative amounts, and PII masking for email/user identifiers using `HMAC-SHA256`.
3. Implement a **Circuit Breaker** that aborts publishing to the target output file/table whenever the invalid record ratio exceeds `5%`, leaving the previous valid target intact (Write-Audit-Publish pattern).
4. Write a **DLQ Replay script** that reads quarantined records, applies a corrective transformation (e.g., normalizing lowercase `"usd"` -> `"USD"`), re-validates against the contract, and idempotently merges fixed rows into the target without creating duplicates.
5. Implement a **Reconciliation check** verifying `source_count == valid_count + dlq_count` and exact aggregate sum parity.

### Acceptance Criteria
- When injecting 10% malformed rows, the circuit breaker trips and zero corrupted records are written to the published output.
- Zero cleartext PII fields appear in the published output or in application logs.
- Running the DLQ replay script twice produces the exact same output row count (100% idempotent).
- Reconciliation report exits with status `0` and `row_diff == 0` after replay.

---

## Official Documentation References
- [Open Data Contract Standard (ODCS / Bitol)](https://bitol-io.github.io/open-data-contract-standard/)
- [Great Expectations Documentation](https://docs.greatexpectations.io/)
- [Soda Core & SodaCL Checks](https://docs.soda.io/soda-cl/soda-cl-overview.html)
- [dbt Data Tests & Contracts](https://docs.getdbt.com/docs/build/data-tests)
- [OpenLineage Specification](https://openlineage.io/docs/)
- [DataHub Metadata & Governance Platform](https://datahubproject.io/docs/)

---

> **Prev:** [Chapter 013: Large-Scale Telemetry and Time-Series Data](../013_Large_Scale_Telemetry_and_Time_Series_Data/013_Large_Scale_Telemetry_and_Time_Series_Data_English.md) | **Next:** [Chapter 015: Data Lakehouse Architectures](../015_Data_Lakehouse_Architectures/015_Data_Lakehouse_Architectures_English.md)
