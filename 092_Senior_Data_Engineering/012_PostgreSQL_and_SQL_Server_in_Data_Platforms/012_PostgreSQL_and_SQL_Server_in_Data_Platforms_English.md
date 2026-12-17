# Chapter 012 — PostgreSQL and SQL Server in Modern Data Platforms

> **Navigation:** [فارسی (Persian)](./012_PostgreSQL_and_SQL_Server_in_Data_Platforms_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Define the exact role of **PostgreSQL** and **Microsoft SQL Server** as operational OLTP sources and low-latency application serving stores inside a modern data platform.
- Extract data safely without degrading customer-facing OLTP performance (read replicas, batch throttling, statement timeouts, connection pooling).
- Architect **Change Data Capture (CDC)** pipelines comparing **PostgreSQL Logical Replication (`pgoutput`)** (and preventing WAL slot bloat!) against **SQL Server CDC & Change Tracking**.
- Design scalable table partitioning and high-impact indexing strategies (**B-Tree**, **BRIN** for time-series in Postgres, **Clustered & Columnstore Indexes** in SQL Server).
- Execute ultra-fast bulk loads (`COPY` in Postgres, `BULK INSERT` / `bcp` in SQL Server) and integrate both engines cleanly with **Kafka / Debezium** and **ClickHouse**.

### Prerequisites
- OLAP design patterns from [Chapter 011](../011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_English.md) and Kafka/CDC fundamentals from [Chapters 007–008](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_English.md).

---

## 2. Core Concepts & Internals

### 2.1 Operational Source vs Analytical Consumer Roles
Relational engines like PostgreSQL and SQL Server remain the backbone of transactional business state (orders, billing, device registries, user accounts). In a data platform, they serve two distinct roles:
1. **Upstream Operational Source (System of Record):** Emits row-level mutations into the streaming bus via CDC so downstream analytical stores (ClickHouse, Iceberg) stay fresh within sub-seconds.
2. **Downstream Operational Serving (Reverse ETL / Low-Latency Point Lookups):** Stores pre-aggregated customer-facing summary tables or ML feature scores where APIs need `< 5 ms` primary-key lookups with strict ACID consistency.

### 2.2 Extracting Safely Without Hurting OLTP
Running `SELECT * FROM orders WHERE updated_at >= ...` directly against a busy primary OLTP database causes buffer pool eviction, lock contention, and production outages. Follow four safety guardrails:
1. **Read Replicas First (for batch extracts):** Route scheduled polling/snapshots to a dedicated physical read replica—never the primary—while setting `max_standby_streaming_delay` appropriately in Postgres (or `READ UNCOMMITTED` / Snapshot Isolation in SQL Server) to avoid query cancellations vs replication lag.
2. **Keyset Pagination & Batch Throttling:** Never use `OFFSET 1000000` (scans and discards 1M rows every page). Use keyset pagination (`WHERE id > last_seen_id ORDER BY id LIMIT 5000`) with small sleep/rate-limit intervals.
3. **Hard Timeouts & Dedicated Roles:** Assign ETL jobs a dedicated database user with strict `statement_timeout = '30s'`, `lock_timeout = '5s'`, and limited `work_mem` / SQL Server Resource Governor pools.
4. **Connection Pooling (`PgBouncer` / `RDS Proxy`):** Prevent hundreds of Airflow/Flink workers from exhausting PostgreSQL's `max_connections` (each Postgres backend process consumes ~5–10 MB RAM).

### 2.3 Change Data Capture (CDC): PostgreSQL vs SQL Server

```text
[OLTP Primary: Postgres / SQL Server]
         |
         +--> [Transaction Log: WAL (pgoutput) / LDF (Capture Agent)]
                      |
                      v  (Zero polling queries on hot tables!)
            [Debezium Kafka Connect] --> [Kafka Topics: db.public.orders]
                                                |
                         +----------------------+----------------------+
                         v                                             v
               [Flink Enrichment]                       [ClickHouse ReplacingMergeTree]
```

| Capability | PostgreSQL Logical Replication (`pgoutput`) | SQL Server CDC | SQL Server Change Tracking (CT) |
| :--- | :--- | :--- | :--- |
| **Mechanism** | Decodes binary **WAL** stream via a **Replication Slot** (`wal_level = logical`). | SQL Agent job reads **Transaction Log (LDF)** into `_CT` mirror tables. | Lightweight synchronous tracking of **changed PKs only** (no old/new column values). |
| **Captures Full Row History?** | Yes (exact `before`/`after` with `REPLICA IDENTITY FULL` if needed). | Yes (every intermediate update captured asynchronously). | No (only latest state when joined back to base table). |
| **Primary Operational Risk** | **WAL Slot Bloat!** If Debezium stops, Postgres retains WAL files forever until primary disk hits 100% and crashes! | Transaction log (`LDF`) cannot truncate if Capture Agent stalls; extra I/O writing `_CT` tables. | Minimal overhead, but misses intermediate changes between polls. |
| **Mitigation** | Set `max_slot_wal_keep_size` (PG 13+), monitor `pg_replication_slots` lag & heartbeat table! | Alert on `sys.dm_cdc_errors` & log reuse wait (`log_reuse_wait_desc`). | Keep retention window > max pipeline outage window. |

### 2.4 Table Partitioning & Indexing Strategies
- **Partitioning Large Tables:** Both PostgreSQL (declarative `PARTITION BY RANGE (created_at)`) and SQL Server (Partition Functions & Schemes) allow instant `DROP TABLE` / `SWITCH PARTITION` retention cleanup instead of catastrophic `DELETE FROM huge_table` vacuum/log storms.
- **PostgreSQL Indexing:**
  - **B-Tree:** Default for high-selectivity equality/range lookups and primary/foreign keys. Large size (`O(N)` entries).
  - **BRIN (Block Range Index):** Stores only `min/max` per 128 disk pages (~1 MB). For physically ordered append-only time-series tables (`created_at`), a BRIN index is **~1,000x smaller** than B-Tree while skipping 99% of blocks!
  - **GIN / Partial Indexes:** Use partial indexes (`WHERE status = 'PENDING'`) to keep hot queue indexes tiny in RAM.
- **SQL Server Indexing:**
  - **Clustered Index:** Defines physical B-Tree table storage order (choose narrow, static, ever-increasing keys like `BIGINT IDENTITY` or `(created_date, id)` to prevent page splits).
  - **Columnstore Index (Clustered / Nonclustered):** Stores segments in compressed columnar rowgroups (1M rows)—turning SQL Server into a capable hybrid HTAP engine for medium-scale analytical reporting without impacting row-based OLTP inserts.

### 2.5 High-Speed Bulk Loading & Platform Integration
- **PostgreSQL `COPY`:** Bypasses SQL parser overhead and writes directly to table heap pages (`COPY tbl FROM STDIN WITH (FORMAT binary)`). Achieves 100K–500K+ rows/sec—orders of magnitude faster than individual `INSERT` statements.
- **SQL Server `BULK INSERT` / `bcp` / `SqlBulkCopy`:** With `TABLOCK` and `SIMPLE`/`BULK_LOGGED` recovery model, achieves **minimally logged** parallel bulk loads into heaps or columnstore rowgroups.
- **Integrating with ClickHouse:**
  1. **Real-Time Mirror (Recommended):** `Postgres/SQL Server -> Debezium -> Kafka -> ClickHouse ReplacingMergeTree(ver)` using `_lsn` / `_ts_ms` as version column and `_is_deleted` flag for soft deletes.
  2. **Direct Federated Lookups:** ClickHouse's `postgresql(...)` table function or `PostgreSQL` Dictionary caches small dimension tables (e.g., `devices`, `customers`) in ClickHouse RAM for ultra-fast joins without streaming everything.

---

## 3. Production Configurations & Code Examples

### 3.1 PostgreSQL Logical Replication, Partitioning, BRIN Index, and `COPY`
```sql
-- 1. Required postgresql.conf settings for safe Debezium CDC (restart required)
-- wal_level = logical
-- max_replication_slots = 10
-- max_wal_senders = 10
-- max_slot_wal_keep_size = '20GB'  -- CRITICAL safety cap preventing disk exhaustion!

-- 2. Partitioned append-only event/audit table with BRIN index
CREATE TABLE public.device_commands (
    command_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    device_id    TEXT NOT NULL,
    command_type TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'PENDING',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (command_id, created_at)
) PARTITION BY RANGE (created_at);

CREATE TABLE public.device_commands_2026_12
    PARTITION OF public.device_commands
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

-- Tiny BRIN index (~48 KB instead of hundreds of MB for B-Tree) on append-only timestamp
CREATE INDEX idx_device_commands_created_brin
    ON public.device_commands USING BRIN (created_at) WITH (pages_per_range = 64);

-- Partial B-Tree index covering only active pending rows
CREATE INDEX idx_device_commands_pending
    ON public.device_commands (device_id, created_at)
    WHERE status = 'PENDING';

-- 3. Create publication for Debezium pgoutput connector
CREATE PUBLICATION dbz_platform_pub FOR TABLE public.device_commands;

-- 4. Monitor replication slot WAL retention lag (alert if retained_mb > 5120)
SELECT
    slot_name,
    active,
    wal_status,
    round(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) / 1024.0 / 1024.0, 2) AS retained_mb
FROM pg_replication_slots;
```

### 3.2 SQL Server CDC, Nonclustered Columnstore Index, and `BULK INSERT`
```sql
-- 1. Enable CDC at database and table level (requires SQL Server Agent running)
EXEC sys.sp_cdc_enable_db;

EXEC sys.sp_cdc_enable_table
    @source_schema = N'dbo',
    @source_name   = N'DeviceOrders',
    @role_name     = N'cdc_reader',
    @supports_net_changes = 1;

-- 2. Add a Nonclustered Columnstore Index for HTAP analytical queries over OLTP table
CREATE NONCLUSTERED COLUMNSTORE INDEX ncci_DeviceOrders_analytics
    ON dbo.DeviceOrders (TenantId, DeviceId, OrderStatus, TotalAmount, CreatedAt);

-- 3. High-speed minimally logged bulk ingestion
BULK INSERT dbo.StagingTelemetrySummary
FROM '/var/opt/mssql/import/telemetry_summary_20261217.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    BATCHSIZE = 50000,
    TABLOCK,
    KEEPNULLS
);
```

### 3.3 Debezium PostgreSQL Connector Config (JSON) with Heartbeat
```json
{
  "name": "pg-oltp-telemetry-cdc",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium_cdc",
    "database.password": "${env:PG_CDC_PASSWORD}",
    "database.dbname": "telemetry_oltp",
    "topic.prefix": "oltp",
    "plugin.name": "pgoutput",
    "slot.name": "debezium_telemetry_slot",
    "publication.name": "dbz_platform_pub",
    "table.include.list": "public.devices,public.device_commands",
    "heartbeat.interval.ms": "10000",
    "heartbeat.action.query": "INSERT INTO public.debezium_heartbeat(id, ts) VALUES (1, now()) ON CONFLICT (id) DO UPDATE SET ts = EXCLUDED.ts",
    "snapshot.mode": "initial"
  }
}
```

---

## 4. Common Mistakes & Pitfalls

1. **Unmonitored PostgreSQL Replication Slots Causing Out-of-Disk Outages:** On a low-traffic CDC table inside a high-traffic Postgres database, `restart_lsn` stops advancing if no captured table receives writes—retaining hundreds of GBs of WAL! Always set `max_slot_wal_keep_size` AND enable Debezium's `heartbeat.action.query`.
2. **Using `OFFSET` Pagination for Large OLTP Backfills:** `LIMIT 10000 OFFSET 5000000` forces Postgres/SQL Server to scan 5,010,000 rows per page (`O(N^2)` total work). Always use keyset pagination on an indexed column.
3. **Creating BRIN Indexes on Randomly Updated / Unordered Columns:** BRIN only works when column values correlate strongly with physical disk page order (e.g., append-only `created_at` or `id`). On random UUIDs or heavily updated timestamps, BRIN scans 100% of the table.
4. **Running `DELETE` Loops Instead of `DROP PARTITION`:** Deleting 50 million old rows in Postgres creates massive dead-tuple bloat and `autovacuum` wraparound emergencies; in SQL Server it fills the `LDF` transaction log. Partition by date and drop/switch partitions instantaneously.
5. **Forgetting `REPLICA IDENTITY FULL` When Downstream Needs `BEFORE` Values:** By default, PostgreSQL WAL logs only the primary key for `DELETE`/`UPDATE` old rows. If your Flink/ClickHouse CDC pipeline needs previous column values on updates, set `ALTER TABLE ... REPLICA IDENTITY FULL` selectively (mind the extra WAL volume).

---

## 5. Hands-on Exercise

### Inspect OLTP Schema, Run High-Speed `COPY`, and Verify BRIN vs B-Tree Pruning
1. Inspect and initialize the local PostgreSQL OLTP schema in [001_init_oltp.sql](../lab/postgres/001_init_oltp.sql).
2. Connect to the local PostgreSQL container and practice safe extraction and bulk loading:
   ```bash
   # Bulk load 500,000 synthetic rows into a staging table using COPY via stdin
   python -c "import time; [print(f'dev-{i%1000},2026-12-17T00:{(i//10000)%60:02d}:00Z,{40+(i%30)}') for i in range(500000)]" \
     | docker exec -i postgres psql -U postgres -d telemetry_oltp \
       -c "COPY public.staging_readings (device_id, recorded_at, cpu_temp) FROM STDIN WITH (FORMAT csv);"
   ```
3. **Acceptance Criteria:**
   - Compare index size (`pg_size_pretty(pg_relation_size(...))`) and `EXPLAIN (ANALYZE, BUFFERS)` execution time between a **B-Tree index** and a **BRIN index** on `recorded_at` over 500,000 chronologically ordered rows.
   - Verify `SHOW wal_level;` and query `pg_replication_slots` to confirm you can measure retained WAL megabytes.
   - Write a keyset-paginated Python extraction query with `SET LOCAL statement_timeout = '15s'` that extracts batches of 10,000 rows cleanly without `OFFSET`.

---

## 6. Official Documentation References

- PostgreSQL Logical Replication & Slots (`max_slot_wal_keep_size`): https://www.postgresql.org/docs/current/logical-replication.html
- PostgreSQL BRIN Indexes & Table Partitioning: https://www.postgresql.org/docs/current/brin.html
- Microsoft SQL Server Change Data Capture (CDC) vs Change Tracking: https://learn.microsoft.com/en-us/sql/relational-databases/track-changes/track-data-changes-sql-server
- Microsoft SQL Server Columnstore Indexes Architecture: https://learn.microsoft.com/en-us/sql/relational-databases/indexes/columnstore-indexes-overview
- Debezium PostgreSQL & SQL Server Connectors: https://debezium.io/documentation/reference/stable/connectors/postgresql.html

---

> **Previous:** [Chapter 011 — ClickHouse and Analytical Databases](../011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_English.md) | **Next:** [Chapter 013 — Large-Scale Telemetry and Time-Series Data](../013_Large_Scale_Telemetry_and_Time_Series_Data/013_Large_Scale_Telemetry_and_Time_Series_Data_English.md)
