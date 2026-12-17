# Chapter 004: Analytical SQL Deep Dive

[Persian Version](004_Analytical_SQL_Deep_Dive_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives and Prerequisites

By the end of this chapter, you will be able to:

- Author complex analytical queries using **Window Functions** (`ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`, `LEAD`, `FIRST_VALUE`) and understand exact frame semantics (`ROWS BETWEEN` vs. `RANGE BETWEEN`).
- Structure readable, maintainable transformations using **CTEs** and traverse hierarchies or generate date spines using **Recursive CTEs**.
- Implement production warehouse patterns: **deterministic deduplication**, **gap-and-islands sessionization**, **Slowly Changing Dimensions (SCD Type 1 & Type 2)**, and **incremental upserts (`MERGE` / `ON CONFLICT`)**.
- Diagnose query bottlenecks via **`EXPLAIN ANALYZE`**, composite B-Tree indexing, and **partition pruning**.
- Navigate syntax and execution differences across **PostgreSQL**, **SQL Server**, and **ClickHouse**.

**Prerequisites:** Solid relational SQL fundamentals (`JOIN`, `GROUP BY`, `HAVING`, subqueries) and [Chapter 003](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_English.md).

Runnable reference in this repository: [../examples/002_analytical_sql_sqlite_lab.py](../examples/002_analytical_sql_sqlite_lab.py)

---

## 2. Logical SQL Execution Order and Window Internals

SQL is written starting with `SELECT`, but engines execute clauses in a strict logical pipeline. Window functions execute *after* `WHERE`, `GROUP BY`, and `HAVING`, which explains why you cannot filter a window function directly inside `WHERE` (unless your dialect supports `QUALIFY`).

```text
1. FROM / JOIN  --->  2. WHERE  --->  3. GROUP BY  --->  4. HAVING
                                                             |
                                                             v
7. LIMIT/OFFSET <--- 6. ORDER BY <--- 5. SELECT + WINDOW FUNCTIONS (PARTITION BY / ORDER BY / FRAME)
```

### 2.1 `ROWS BETWEEN` vs. `RANGE BETWEEN` Frame Semantics

- **`ROWS BETWEEN`**: Physical row-offset frame relative to the current row (e.g., `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` always includes at most 7 physical rows).
- **`RANGE BETWEEN`**: Logical value-based frame relative to the current `ORDER BY` key (e.g., `RANGE BETWEEN INTERVAL '7 days' PRECEDING AND CURRENT ROW` includes all rows whose timestamp falls within the 7-day range, including peer ties!).
- **Critical Default Gotcha:** When `ORDER BY` is present without an explicit frame, SQL defaults to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. Peer rows with identical `ORDER BY` values are aggregated together, and `LAST_VALUE()` returns only the current peer group unless you specify `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`.

---

## 3. Production Analytical SQL Patterns

### 3.1 Deterministic Deduplication & Sessionization (Gaps-and-Islands)

```sql
-- 1. Deterministic Deduplication: Keep the latest event per order_id
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        status,
        amount_cents,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY updated_at DESC, ingested_at DESC
        ) AS rn
    FROM raw_orders
)
SELECT order_id, customer_id, status, amount_cents, updated_at
FROM ranked_orders
WHERE rn = 1;

-- 2. Clickstream Sessionization: Start a new session after 30 minutes of inactivity
WITH lagged_events AS (
    SELECT
        user_id,
        event_ts,
        LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts) AS prev_ts
    FROM clickstream_events
),
session_flags AS (
    SELECT
        user_id,
        event_ts,
        CASE
            WHEN prev_ts IS NULL
              OR EXTRACT(EPOCH FROM (event_ts - prev_ts)) > 1800 THEN 1
            ELSE 0
        END AS is_new_session
    FROM lagged_events
)
SELECT
    user_id,
    event_ts,
    SUM(is_new_session) OVER (
        PARTITION BY user_id
        ORDER BY event_ts
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS user_session_seq
FROM session_flags;
```

### 3.2 Recursive CTE (Calendar Spine / Hierarchy Traversal)

```sql
-- Generate an unbroken daily calendar spine in PostgreSQL
WITH RECURSIVE date_spine AS (
    SELECT DATE '2026-01-01' AS dt
    UNION ALL
    SELECT (dt + INTERVAL '1 day')::DATE
    FROM date_spine
    WHERE dt < DATE '2026-01-31'
)
SELECT
    s.dt,
    COALESCE(SUM(o.amount_cents), 0) AS daily_revenue_cents
FROM date_spine s
LEFT JOIN fact_orders o
    ON o.order_date = s.dt
GROUP BY s.dt
ORDER BY s.dt;
```

### 3.3 Slowly Changing Dimensions (SCD Type 1 & Type 2) and Incremental Upserts

- **SCD Type 1 (Overwrite):** Overwrites the attribute in place; no historical tracking. Best for typo fixes or non-audited metadata.
- **SCD Type 2 (History-Preserving):** Closes the old version (`valid_to = current_ts, is_current = FALSE`) and inserts a new active row (`valid_from = current_ts, valid_to = '9999-12-31', is_current = TRUE`).

```sql
-- PostgreSQL Incremental Upsert (SCD Type 1 via ON CONFLICT)
INSERT INTO dim_customer (customer_id, tier, country, updated_at)
SELECT customer_id, tier, country, updated_at
FROM stg_customer_delta
ON CONFLICT (customer_id)
DO UPDATE SET
    tier       = EXCLUDED.tier,
    country    = EXCLUDED.country,
    updated_at = EXCLUDED.updated_at
WHERE EXCLUDED.updated_at > dim_customer.updated_at;

-- ANSI SQL MERGE (PostgreSQL 15+, SQL Server, Snowflake, BigQuery)
-- Step 1 of SCD Type 2: Expire changed active rows
MERGE INTO dim_customer_scd2 AS target
USING stg_customer_delta AS src
   ON target.customer_id = src.customer_id
  AND target.is_current = TRUE
WHEN MATCHED AND (target.tier IS DISTINCT FROM src.tier OR target.country IS DISTINCT FROM src.country) THEN
    UPDATE SET
        valid_to   = src.effective_ts,
        is_current = FALSE;

-- Step 2 of SCD Type 2: Insert newly arrived or changed current versions
INSERT INTO dim_customer_scd2 (customer_id, tier, country, valid_from, valid_to, is_current)
SELECT src.customer_id, src.tier, src.country, src.effective_ts, TIMESTAMP '9999-12-31 00:00:00', TRUE
FROM stg_customer_delta AS src
LEFT JOIN dim_customer_scd2 AS cur
    ON cur.customer_id = src.customer_id
   AND cur.is_current = TRUE
WHERE cur.customer_id IS NULL;
```

---

## 4. Execution Plans (`EXPLAIN ANALYZE`), Indexing, and Partition Pruning

Always verify query plans against realistic data volumes before deploying scheduled SQL jobs.

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT customer_id, SUM(amount_cents)
FROM fact_orders
WHERE order_date >= DATE '2026-01-01'
  AND order_date <  DATE '2026-02-01'
  AND status = 'COMPLETED'
GROUP BY customer_id;
```

**What a Senior Data Engineer Looks For in `EXPLAIN ANALYZE`:**
- **Partition Pruning:** Ensure only `fact_orders_2026_01` is scanned; wrapping the partition column in a function like `DATE_TRUNC('month', order_date) = ...` disables pruning (non-SARGable predicate)!
- **Estimated vs. Actual Rows:** Large divergence signals stale `ANALYZE` statistics, causing the planner to choose Nested Loops over Hash Joins.
- **Spills to Disk:** Look for `Sort Method: external merge Disk` or `Batches: >1` in Hash Aggregates, indicating `work_mem` pressure or missing pre-aggregation.
- **Composite Index Column Order:** Place equality predicates first (`status`), range predicates second (`order_date`), or use covering indexes (`INCLUDE (amount_cents)`) to achieve `Index Only Scan`.

---

## 5. Dialect Nuances: PostgreSQL vs. SQL Server vs. ClickHouse

| Feature / Pattern | PostgreSQL (15+) | SQL Server (T-SQL) | ClickHouse (OLAP) |
| :--- | :--- | :--- | :--- |
| **Upsert / Mutation** | `INSERT ... ON CONFLICT`, `MERGE` | `MERGE` (add `WITH (HOLDLOCK)` for concurrency safety) | Append-only `ReplacingMergeTree` + `FINAL` / `argMax()` (avoid row `UPDATE`) |
| **Filter Window Output** | Wrap in CTE / subquery | Wrap in CTE / subquery | Supports `QUALIFY` clause directly (v24.x+) |
| **Null-Safe Inequality** | `IS DISTINCT FROM` | `IS DISTINCT FROM` (SQL Server 2022+) | `!=` with `Nullable` or `coalesce()` / `isNotDistinctFrom` |
| **Execution Plan** | `EXPLAIN (ANALYZE, BUFFERS)` | `SET STATISTICS IO, TIME ON` + Actual Execution Plan | `EXPLAIN PIPELINE` / `EXPLAIN indexes = 1` + `system.query_log` |
| **Date Arithmetic** | `ts + INTERVAL '7 days'` | `DATEADD(day, 7, ts)` | `ts + INTERVAL 7 DAY` or `addDays(ts, 7)` |

---

## 6. Common Mistakes and Pitfalls

1. **Non-SARGable Predicates Breaking Partition Pruning:** Writing `WHERE YEAR(order_date) = 2026` forces a full table scan across all partitions instead of `WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'`.
2. **Non-Deterministic `ROW_NUMBER()` Tie-Breakers:** Ordering solely by `updated_at DESC` when two records share the exact same timestamp produces unpredictable rows across reruns. Always add a unique tie-breaker (`event_id DESC`).
3. **Forgetting `NULL` Semantics in `NOT IN`:** `WHERE id NOT IN (SELECT id FROM other)` returns **zero rows** if the subquery contains even a single `NULL`. Always prefer `NOT EXISTS` or `LEFT JOIN ... WHERE other.id IS NULL`.
4. **Assuming ClickHouse `ReplacingMergeTree` Deduplicates Synchronously:** Deduplication happens asynchronously during background merges; queries must use `argMax()` or `FINAL` when strict uniqueness is required.

---

## 7. Hands-On Exercise: Analytical SQL Lab

Execute the repository's SQLite analytical SQL lab and inspect every query output:

```bash
python examples/002_analytical_sql_sqlite_lab.py
```

On Windows automated shells:

```powershell
cmd /c python examples/002_analytical_sql_sqlite_lab.py
```

**Your Task:**
1. Study [../examples/002_analytical_sql_sqlite_lab.py](../examples/002_analytical_sql_sqlite_lab.py) covering rolling 7-day revenue, customer ranking (`RANK` vs `DENSE_RANK`), sessionization, and SCD Type 2 queries.
2. Add a query that computes **cohort retention** (month 0 vs month 1 active customers) using CTEs and `FIRST_VALUE`.
3. Run `EXPLAIN QUERY PLAN` on your deduplication query before and after adding a composite index `(order_id, updated_at DESC)` and document the plan difference.

**Acceptance Criteria:**
- The lab script runs with exit code 0 and prints verified window function, deduplication, and SCD Type 2 results.
- Your `EXPLAIN QUERY PLAN` output proves index usage replaces `USE TEMP B-TREE FOR ORDER BY` or reduces scanned rows.

---

## 8. Official Documentation and References

- [PostgreSQL Window Functions Documentation](https://www.postgresql.org/docs/current/tutorial-window.html)
- [PostgreSQL `EXPLAIN` and Query Planning](https://www.postgresql.org/docs/current/using-explain.html)
- [SQL Server `MERGE` Reference](https://learn.microsoft.com/en-us/sql/t-sql/statements/merge-transact-sql)
- [ClickHouse Window Functions & `EXPLAIN`](https://clickhouse.com/docs/en/sql-reference/window-functions)

---

**Navigation:** [Previous: Chapter 003 — Python for Data Engineering](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_English.md) | [Next: Chapter 005 — ETL, ELT, and Data Ingestion Pipelines](../005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_English.md)
