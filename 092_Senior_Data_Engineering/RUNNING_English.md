# Installation, Running, and Verification Guide

[Persian](RUNNING_Persian.md) · [Course Handbook](README_English.md) · [Examples](examples/README_English.md) · [Docker Lab](lab/README_English.md) · [Validation Report](VALIDATION_English.md)

This guide covers installing the required tools across Windows, Linux, and macOS, running the zero-dependency Python examples and tests, and operating the local Docker Compose streaming lab.

---

## 1. Prerequisites & Official Installation Sources

### Python 3.10+ (Required for Core Examples & Tests)

- **Windows:** Download from [python.org/downloads/windows](https://www.python.org/downloads/windows/) (check "Add python.exe to PATH") or run `cmd /c winget install Python.Python.3.12`.
- **Ubuntu / Debian Linux:** `sudo apt update && sudo apt install -y python3 python3-venv python3-pip`
- **macOS:** `brew install python@3.12` (via [Homebrew](https://brew.sh/)) or installer from [python.org](https://www.python.org/downloads/macos/).
- **Verify:** `cmd /c python --version` (Windows) or `python3 --version` (Linux/macOS).

### Docker & Docker Compose v2 (Optional — Required Only for `lab/`)

- **Windows & macOS:** Install [Docker Desktop](https://docs.docker.com/get-docker/). On Windows, enable the WSL 2 backend and allocate at least 4–6 GB RAM for running Redpanda, ClickHouse, Flink, PostgreSQL, Prometheus, and Grafana together.
- **Ubuntu / Debian Linux:** Follow the official [Docker Engine installation guide](https://docs.docker.com/engine/install/ubuntu/) including the `docker-compose-plugin`.
- **Verify:** `cmd /c docker --version` and `cmd /c docker compose version`.

### Optional CLIs (For Deeper Hands-On Practice)

- **Redpanda `rpk` CLI:** [Redpanda `rpk` install docs](https://docs.redpanda.com/current/get-started/rpk-install/) (also bundled inside the `sde-redpanda` container via `docker exec sde-redpanda rpk ...`).
- **ClickHouse Client:** [ClickHouse install docs](https://clickhouse.com/docs/en/install) (also available via `docker exec -it sde-clickhouse clickhouse-client`).
- **kubectl & kind (Kubernetes local practice):** [kubectl docs](https://kubernetes.io/docs/tasks/tools/) and [kind docs](https://kind.sigs.k8s.io/docs/user/quick-start/).

---

## 2. Running the Zero-Dependency Examples & Unit Tests

Working directory: `092_Senior_Data_Engineering/`

### Windows (`cmd /c`)

```bat
cmd /c python examples\001_etl_pipeline_and_data_quality.py
cmd /c python examples\002_analytical_sql_sqlite_lab.py
cmd /c python examples\003_partitioned_event_stream_sim.py
cmd /c python examples\004_flink_style_stream_processor.py
cmd /c python examples\005_columnar_olap_vs_row_oltp.py
cmd /c python examples\006_schema_evolution_and_binary_encoding.py
cmd /c python examples\007_prometheus_metrics_and_lag_monitor.py
cmd /c python -m unittest discover -s tests -v
```

### Linux / macOS

```bash
python3 examples/001_etl_pipeline_and_data_quality.py
python3 examples/002_analytical_sql_sqlite_lab.py
python3 examples/003_partitioned_event_stream_sim.py
python3 examples/004_flink_style_stream_processor.py
python3 examples/005_columnar_olap_vs_row_oltp.py
python3 examples/006_schema_evolution_and_binary_encoding.py
python3 examples/007_prometheus_metrics_and_lag_monitor.py
python3 -m unittest discover -s tests -v
```

---

## 3. Running the Local Docker Streaming Lab

Working directory: `092_Senior_Data_Engineering/lab/`

```bat
cmd /c docker compose config -q
cmd /c docker compose up -d
cmd /c docker exec sde-redpanda rpk topic create telemetry.raw -p 3 -r 1
cmd /c docker exec sde-redpanda rpk topic create telemetry.agg.1m -p 3 -r 1
```

Then from `092_Senior_Data_Engineering/`:

```bat
cmd /c python lab\scripts\001_produce_telemetry.py --count 100
cmd /c python lab\scripts\002_verify_pipeline.py
```

Optional Python Kafka client environment (kept strictly separate from core examples):

```bat
cmd /c python -m venv .venv_lab
cmd /c .venv_lab\Scripts\pip install -r lab\scripts\requirements.txt
```

To stop and clean up lab containers and volumes:

```bat
cmd /c docker compose -f lab\docker-compose.yml down -v
```

---

## 4. Troubleshooting Common Setup Issues

- **Port conflict on `3000`, `8123`, `9090`, or `19092`:** Stop local services using those ports or remap host ports in `lab/docker-compose.yml`.
- **Docker daemon not running:** Start Docker Desktop (Windows/macOS) or `sudo systemctl start docker` (Linux) before running `docker compose up -d`.
- **ClickHouse Kafka table not receiving messages immediately:** Confirm the `telemetry.raw` topic exists in Redpanda before producing and wait 3–5 seconds for the consumer poll cycle.
