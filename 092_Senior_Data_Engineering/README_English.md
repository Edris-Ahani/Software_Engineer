# Senior Data Engineering Handbook — Real-Time Streaming & Analytical Platforms

[Persian](README_Persian.md) · [Language Selector](README.md) · [Installation & Running Guide](RUNNING_English.md) · [Examples](examples/README_English.md) · [Docker Lab](lab/README_English.md) · [Validation Report](VALIDATION_English.md)

This self-contained, 22-chapter handbook is a complete, step-by-step preparation path for a **Senior Data Engineer** role focused on **scalable ETL/ELT pipelines, real-time distributed stream processing (Apache Kafka / Redpanda & Apache Flink), high-performance analytical databases (ClickHouse, PostgreSQL, SQL Server), large-scale telemetry/time-series data, data quality, lakehouse architectures, Kubernetes/CI-CD, Prometheus/Grafana observability, and AWS/Azure cloud platforms**.

---

## Prerequisites & How to Study

- **Prerequisites:** Familiarity with basic programming (any backend language), relational databases, SQL fundamentals, Git, and command-line usage.
- **Recommended 12-Week Study Cadence:**
  1. **Weeks 1–2 (Chapters 001–006):** Role foundations, environment setup, production Python, advanced analytical SQL, ETL/ELT ingestion, and distributed systems fundamentals.
  2. **Weeks 3–5 (Chapters 007–012):** Lambda/Kappa/Medallion architectures, Apache Kafka internals, Redpanda + Schema Registry + Avro/Protobuf, Apache Flink stream processing, ClickHouse deep dive, and PostgreSQL/SQL Server integration.
  3. **Weeks 6–8 (Chapters 013–015):** Large-scale telemetry & time-series engineering, data quality/reliability/governance, and Data Lakehouse architectures (Parquet, Iceberg, Delta Lake, Hudi).
  4. **Weeks 9–10 (Chapters 016–018):** Docker, Kubernetes, KEDA & CI/CD for data platforms, Prometheus & Grafana observability, and AWS/Azure cloud data architectures.
  5. **Weeks 11–12 (Chapters 019–022):** Performance optimization & capacity math, Senior System Design blueprints & interviews, 12 graded exercises, model solutions, and production incident runbooks.

---

## Complete Job Description Coverage Matrix

Every single requirement and nice-to-have from the target Senior Data Engineer role is mapped explicitly below:

| Role Requirement / Topic | Primary Chapters | Hands-On Artifact |
| :--- | :--- | :--- |
| Role overview, scalable pipelines, distributed processing | 001, 006, 007 | `examples/001`, `examples/003` |
| Strong Python & SQL programming | 003, 004 | `examples/001`, `examples/002` |
| Scalable ETL/ELT & data ingestion pipelines | 005, 012 | `examples/001`, `lab/postgres/` |
| Apache Kafka & distributed messaging systems | 006, 008 | `examples/003`, `lab/docker-compose.yml` |
| Redpanda, Schema Registry, Avro & Protobuf | 009 | `examples/006`, `lab/docker-compose.yml` |
| Apache Flink & real-time stream processing | 010 | `examples/004`, `lab/flink/` |
| ClickHouse & high-performance analytical DBs | 011, 019 | `examples/005`, `lab/clickhouse/` |
| PostgreSQL & SQL Server in data platforms | 004, 012 | `lab/postgres/` |
| Large-scale telemetry & time-series data | 013 | `examples/data/`, `lab/clickhouse/` |
| Data quality, consistency, reliability & availability | 006, 014 | `examples/001`, `examples/007` |
| Data Lakehouse architectures (Parquet, Iceberg, Delta, Hudi) | 015 | Chapters 015, 020, 021 |
| Docker, Kubernetes & CI/CD for data workloads | 016 | `lab/docker-compose.yml` |
| Monitoring & troubleshooting (Prometheus & Grafana) | 017, 022 | `examples/007`, `lab/monitoring/` |
| Cloud data engineering (AWS & Azure) | 018 | Chapter 018 |
| Query, storage & processing optimization + capacity planning | 011, 019 | `examples/005`, Chapter 019 |
| Architecture standards, cross-team collaboration & Senior interviews | 020, 021, 022 | Chapters 020–022 |

---

## Ordered Learning Path (22 Chapters)

| # | Chapter | Focus |
| :---: | :--- | :--- |
| 001 | [Role and Data Engineering Foundations](001_Role_and_Data_Engineering_Foundations/001_Role_and_Data_Engineering_Foundations_English.md) | Senior DE scope, OLTP vs OLAP, batch vs streaming, end-to-end ownership |
| 002 | [Environment and Tooling Setup](002_Environment_and_Tooling_Setup/002_Environment_and_Tooling_Setup_English.md) | Windows, Linux, and macOS installation for Python, Docker, CLI tools, and K8s |
| 003 | [Python for Data Engineering](003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_English.md) | Generators, memory-bounded ETL, typing, `asyncio`, retries, structured logs, testing |
| 004 | [Analytical SQL Deep Dive](004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_English.md) | Window functions, CTEs, deduplication, sessionization, SCD Type 2, `EXPLAIN` |
| 005 | [ETL, ELT, and Data Ingestion Pipelines](005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_English.md) | ETL vs ELT, CDC, transactional outbox, watermarks, backfilling, orchestration |
| 006 | [Distributed Systems for Data Engineers](006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_English.md) | Partitioning, skew & salting, replication, CAP/PACELC, delivery guarantees, backpressure |
| 007 | [Data Architectures: Lambda, Kappa, and Medallion](007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_English.md) | Lambda vs Kappa, Bronze/Silver/Gold tiers, hot/cold storage, data contracts |
| 008 | [Apache Kafka Deep Dive](008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_English.md) | Brokers, partitions, KRaft, ISR, producer/consumer tuning, EOS, Kafka vs RabbitMQ |
| 009 | [Redpanda, Schema Registry, Avro, and Protobuf](009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_English.md) | C++ Seastar Redpanda, `rpk`, schema compatibility modes, binary wire formats |
| 010 | [Apache Flink and Stream Processing](010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_English.md) | Stateful streaming, RocksDB, event time, watermarks, windows, checkpoints, Flink SQL |
| 011 | [ClickHouse and Analytical Databases](011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_English.md) | MergeTree engines, sparse granule index, `ORDER BY`, codecs, Materialized Views, TTL |
| 012 | [PostgreSQL and SQL Server in Data Platforms](012_PostgreSQL_and_SQL_Server_in_Data_Platforms/012_PostgreSQL_and_SQL_Server_in_Data_Platforms_English.md) | Safe OLTP extraction, logical replication/CDC, partitioning, BRIN/Columnstore, bulk load |
| 013 | [Large-Scale Telemetry and Time-Series Data](013_Large_Scale_Telemetry_and_Time_Series_Data/013_Large_Scale_Telemetry_and_Time_Series_Data_English.md) | High cardinality, downsampling rollups, Delta/Gorilla compression, clock skew |
| 014 | [Data Quality, Reliability, and Governance](014_Data_Quality_Reliability_and_Governance/014_Data_Quality_Reliability_and_Governance_English.md) | 6 quality dimensions, data contracts, validation gates, DLQ/circuit breakers, PII |
| 015 | [Data Lakehouse Architectures](015_Data_Lakehouse_Architectures/015_Data_Lakehouse_Architectures_English.md) | S3/ADLS object storage, Parquet internals, Iceberg/Delta/Hudi, compaction, hot+cold |
| 016 | [Docker, Kubernetes, and CI/CD for Data](016_Docker_Kubernetes_and_CICD_for_Data/016_Docker_Kubernetes_and_CICD_for_Data_English.md) | Graceful shutdown, StatefulSets, KEDA lag autoscaling, operators, safe savepoint deploys |
| 017 | [Observability with Prometheus and Grafana](017_Observability_Prometheus_and_Grafana/017_Observability_Prometheus_and_Grafana_English.md) | Golden signals, PromQL, Kafka/Flink/ClickHouse metrics, dashboards, actionable alerts |
| 018 | [Cloud Data Engineering on AWS and Azure](018_Cloud_Data_Engineering_AWS_and_Azure/018_Cloud_Data_Engineering_AWS_and_Azure_English.md) | AWS vs Azure service mapping, IAM/PrivateLink security, FinOps & egress optimization |
| 019 | [Performance Optimization and Capacity Planning](019_Performance_Optimization_and_Capacity_Planning/019_Performance_Optimization_and_Capacity_Planning_English.md) | Bottleneck methodology, storage/partition/memory sizing math, layer-by-layer tuning |
| 020 | [Senior System Design, Standards, and Interviews](020_Senior_System_Design_Standards_and_Interviews/020_Senior_System_Design_Standards_and_Interviews_English.md) | 3 full system design blueprints, ADRs/RFCs, cross-team collaboration, 15+ interview Q&As |
| 021 | [Exercises and Case Studies](021_Exercises_and_Case_Studies/021_Exercises_and_Case_Studies_English.md) | 12 progressive real-world engineering exercises with acceptance criteria |
| 022 | [Solutions, Runbooks, and Glossary](022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_English.md) | Complete model solutions, 4 production incident runbooks, 40+ term glossary |

---

## Quick Verification Commands

From `092_Senior_Data_Engineering/`:

```bat
cmd /c python -m unittest discover -s tests -v
cmd /c docker compose -f lab\docker-compose.yml config -q
```

See [RUNNING_English.md](RUNNING_English.md) for full OS setup and lab execution instructions, and [VALIDATION_English.md](VALIDATION_English.md) for the exact commands verified on this machine.
