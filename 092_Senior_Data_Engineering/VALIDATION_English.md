# Validation and Verification Report

[Persian](VALIDATION_Persian.md) · [Course Handbook](README_English.md) · [Execution Guide](RUNNING_English.md)

This report records the exact commands executed on this machine, their verified outcomes, and the checks that were intentionally not run locally so you know precisely what has been verified end-to-end.

---

## 1. Environment Verified

- **OS:** Windows (`cmd /c` execution)
- **Python:** `Python 3.10.0`
- **Docker:** `Docker version 28.4.0, build d8eb465`

---

## 2. Commands Executed and Verified

All commands below were executed from `092_Senior_Data_Engineering/` (or `092_Senior_Data_Engineering/lab/` for Docker Compose):

| Check | Exact Command Executed | Result |
| :--- | :--- | :--- |
| Automated Unit Tests (7 tests) | `cmd /c python -m unittest discover -s tests -v` | **PASS** — `Ran 7 tests in 0.622s — OK` |
| Example 001 (ETL & Data Quality) | `cmd /c python examples\001_etl_pipeline_and_data_quality.py` | **PASS** — 14 lines read, 10 valid unique, 1 duplicate, 3 quarantined, `Reconciled: True` |
| Example 002 (Analytical SQL Lab) | `cmd /c python examples\002_analytical_sql_sqlite_lab.py` | **PASS** — Dedup, 3-day moving avg, 3 sessions, SCD2 lookup, `idx_click_user_ts` index used |
| Example 003 (Partitioned Event Stream) | `cmd /c python examples\003_partitioned_event_stream_sim.py` | **PASS** — Skew reduced by salting, `Lag after full drain: 0`, 100 unique applied, 100 duplicates skipped |
| Example 004 (Flink-Style Processor) | `cmd /c python examples\004_flink_style_stream_processor.py` | **PASS** — 4 tumbling windows emitted, 1 late event routed to side output, `Checkpoint recovery verified: True` |
| Example 005 (Columnar OLAP vs Row) | `cmd /c python examples\005_columnar_olap_vs_row_oltp.py` | **PASS** — 48.57x compression ratio vs JSON, sparse index pruned to 2/7 granules |
| Example 006 (Schema Evolution & Binary) | `cmd /c python examples\006_schema_evolution_and_binary_encoding.py` | **PASS** — v1->v2 compatible, v2->v3 rejected, 85.47% wire size savings |
| Example 007 (Prometheus & Alerting) | `cmd /c python examples\007_prometheus_metrics_and_lag_monitor.py` | **PASS** — Valid Prometheus exposition + 3 expected SLO alerts fired |
| Docker Compose Syntax Validation | `cmd /c docker compose -f lab\docker-compose.yml config -q` | **PASS** — Exit code 0 (`DOCKER_COMPOSE_CONFIG_OK`) |
| Documentation & Repository Hygiene Audit | Automated audit of all 55 Markdown files and 18 code/config files | **PASS** — 0 missing bilingual pairs, 0 missing RTL wrappers, 0 Persian chars in code/config/fenced code blocks, 0 broken relative links |

---

## 3. Checks Not Executed Locally

The following runtime checks require pulling multi-gigabyte container images or cloud accounts and were **not executed** during automated validation:

- **Live `docker compose up -d` execution of `lab/`:** Pulling and running Redpanda, ClickHouse, PostgreSQL, Flink JobManager/TaskManager, Prometheus, and Grafana live containers (along with `lab/scripts/001_produce_telemetry.py` and `002_verify_pipeline.py`) was not started in order to keep validation non-blocking and avoid downloading large container images automatically. The `docker-compose.yml` syntax was validated with `docker compose config -q`.
- **Cloud-hosted services (AWS / Azure) and Kubernetes cluster deployments:** Architectural examples and YAML manifests in Chapters 016 and 018 are provided as production reference patterns and were not deployed to a live cloud account or Kubernetes cluster.
