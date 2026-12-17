# Local Streaming & Analytical Data Platform Lab (Docker Compose)

[Persian](./README_Persian.md) · [Course Handbook](../README_English.md) · [Execution Guide](../RUNNING_English.md)

This self-contained Docker Compose lab runs the core production stack described in the Senior Data Engineer job description on your local machine:

- **Redpanda** (Kafka-compatible broker + built-in Schema Registry + HTTP Pandaproxy + Prometheus metrics)
- **ClickHouse** (Columnar analytical DB pre-initialized with `MergeTree`, `AggregatingMergeTree`, `MATERIALIZED VIEW`, and Kafka ingestion engine)
- **PostgreSQL 16** (Configured with `wal_level=logical` and `REPLICA IDENTITY FULL` for CDC/incremental extraction labs)
- **Apache Flink 1.20** (JobManager + TaskManager configured with RocksDB state backend and Prometheus reporter)
- **Prometheus & Grafana** (Scraping Redpanda and Flink metrics with pre-provisioned Prometheus datasource)

## Architecture

```text
[001_produce_telemetry.py]
           |
           v  (HTTP Pandaproxy / Kafka API)
   [Redpanda Broker + Schema Registry] ---> [Prometheus] ---> [Grafana :3000]
       |                        |                ^
       v                        v                |
  [Apache Flink :8088]     [ClickHouse :8123] ---+
  (Tumbling Windows)       (MergeTree + 1m Rollup MV)

  [PostgreSQL OLTP :5439] (wal_level=logical for CDC practice)
```

## Step-by-Step Usage

Run commands from `092_Senior_Data_Engineering/lab/`:

### 1. Validate and Start the Stack

Windows (`cmd /c`):

```bat
cmd /c docker compose config -q
cmd /c docker compose up -d
cmd /c docker compose ps
```

Linux / macOS:

```bash
docker compose config -q
docker compose up -d
docker compose ps
```

### 2. Create Topics in Redpanda

```bat
cmd /c docker exec sde-redpanda rpk topic create telemetry.raw -p 3 -r 1
cmd /c docker exec sde-redpanda rpk topic create telemetry.agg.1m -p 3 -r 1
```

### 3. Produce Synthetic Telemetry Events

From `092_Senior_Data_Engineering/`:

```bat
cmd /c python lab\scripts\001_produce_telemetry.py --count 100
```

### 4. Verify ClickHouse Raw Table & 1-Minute Rollup Materialized View

```bat
cmd /c python lab\scripts\002_verify_pipeline.py
```

### 5. Explore Flink UI, Prometheus, and Grafana

- **Flink Web UI**: `http://localhost:8088` (SQL job template: `lab/flink/001_telemetry_aggregation.sql`)
- **Prometheus**: `http://localhost:9090/targets`
- **Grafana**: `http://localhost:3000` (user: `admin`, password: `admin_dev_password`)
- **Schema Registry API**: `http://localhost:18081/subjects`

### 6. Tear Down Cleanly

From `092_Senior_Data_Engineering/lab/`:

```bat
cmd /c docker compose down -v
```

## Notes and Limitations

- This lab uses single-node replication (`-r 1`) and development credentials for local learning only. Never reuse dev passwords or single-broker topologies in production.
- Running all seven containers simultaneously requires roughly 4–6 GB of free RAM allocated to Docker.
- To run the Flink SQL Kafka connector inside Flink SQL Client, attach the matching `flink-sql-connector-kafka` JAR to `/opt/flink/lib/` according to the [Apache Flink SQL Kafka Connector docs](https://nightlies.apache.org/flink/flink-docs-stable/docs/connectors/table/kafka/).
