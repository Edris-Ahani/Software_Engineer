# Chapter 002: Environment and Tooling Setup

[Persian Version](002_Environment_and_Tooling_Setup_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives and Prerequisites

By the end of this chapter, you will have a reproducible local data engineering workstation capable of running Python pipelines, analytical SQL labs, containerized Kafka/Redpanda clusters, ClickHouse OLAP nodes, PostgreSQL databases, and local Kubernetes workloads.

Specifically, you will install and verify:

- **Python 3.10+** and isolated virtual environments (`venv`).
- **Docker** and **Docker Compose v2** for multi-service local data stacks.
- **Redpanda CLI (`rpk`)** for Kafka-compatible topic administration and event inspection.
- **ClickHouse CLI (`clickhouse-client`)** and **PostgreSQL CLI (`psql`)** for OLAP and OLTP interaction.
- **Kubernetes tooling (`kubectl` + `kind` or `minikube`)** for cloud-native orchestration exercises.

**Prerequisites:** Administrator/sudo privileges on your local machine and at least 8 GB RAM (16 GB recommended for running Kafka + ClickHouse + Spark/Kubernetes containers simultaneously).

Related guides in this repository:
- [Course Running Guide](../RUNNING_English.md)
- [Runnable Python Examples](../examples/README_English.md)
- [Docker & Local Stack Labs](../lab/README_English.md)

---

## 2. Local Data Engineering Workstation Topology

```text
+-------------------------------------------------------------------+
| Host Machine (Windows 11 + WSL2 / Ubuntu Linux / macOS)           |
|                                                                   |
|  +---------------------------+   +-----------------------------+  |
|  | Python 3.10+ (.venv)      |   | Admin CLIs                  |  |
|  | - stdlib / pytest / mypy  |   | - rpk (Kafka/Redpanda)      |  |
|  | - SQLite / ETL examples   |   | - psql / clickhouse-client  |  |
|  +------------+--------------+   | - kubectl / kind / minikube |  |
|               |                  +--------------+--------------+  |
|               | localhost ports                 |                 |
|  +------------v---------------------------------v--------------+  |
|  | Docker Engine / Docker Desktop (Compose v2 Network)         |  |
|  |  [PostgreSQL:5432]  [Redpanda/Kafka:9092]  [ClickHouse:8123]|  |
|  |  [MinIO S3:9000]    [Airflow/Dagster]      [kind K8s node]  |  |
|  +-------------------------------------------------------------+  |
+-------------------------------------------------------------------+
```

---

## 3. Tooling Matrix and Roles

| Tool | Minimum Version | Role in This Course | Fallback Option |
| :--- | :--- | :--- | :--- |
| **Python** | 3.10+ (3.11/3.12 ideal) | ETL pipelines, stream simulators, data quality validation, tests | `uv` or `pyenv` managed runtime |
| **Docker & Compose** | Docker 24+, Compose v2 | Spinning up local Kafka, PostgreSQL, ClickHouse, MinIO, Prometheus | Podman + `podman-compose` |
| **rpk** | v23.x+ | Managing Kafka topics, consumer groups, producing/consuming messages | `docker exec ... rpk` inside container |
| **psql** | 15+ | Executing OLTP/analytical SQL, inspecting `EXPLAIN ANALYZE` plans | `docker exec -it postgres psql` |
| **clickhouse-client** | 24.x+ | Running MergeTree DDL, materialized views, high-speed OLAP benchmarks | `docker exec -it clickhouse clickhouse-client` |
| **kubectl + kind/minikube** | kubectl 1.29+ | Deploying CronJobs, StatefulSets, and streaming workers on K8s | `minikube` or Docker Desktop K8s |

---

## 4. Step-by-Step Installation by Operating System

### 4.1 Windows 10/11 (PowerShell / Command Prompt + WSL2)

> **Windows Automation Note:** When running verification commands through automated shells or Windows Command Prompt scripts, prefix commands with `cmd /c` (for example, `cmd /c python --version`) to ensure child processes terminate cleanly and return exit codes without blocking.

```powershell
# 1. Install WSL2 (required for optimal Docker Desktop performance)
wsl --install

# 2. Install Python 3.12, Docker Desktop, PostgreSQL CLI, kubectl, and kind via winget
winget install -e --id Python.Python.3.12
winget install -e --id Docker.DockerDesktop
winget install -e --id PostgreSQL.PostgreSQL.16
winget install -e --id Kubernetes.kubectl
winget install -e --id Kubernetes.kind

# 3. Install Redpanda CLI (rpk) via Scoop or download binary from GitHub Releases
# Optional via WSL2 Ubuntu shell for native Linux rpk and clickhouse-client:
# wsl -e bash -c "curl -LO https://github.com/redpanda-data/redpanda/releases/latest/download/rpk-linux-amd64.zip"
```

### 4.2 Linux (Ubuntu 22.04 / 24.04 & Debian)

```bash
# 1. System packages, Python 3, venv, and PostgreSQL client
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip curl ca-certificates gnupg unzip postgresql-client

# 2. Docker Engine & Docker Compose plugin (official convenience repository setup)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"

# 3. Redpanda CLI (rpk)
curl -LO https://github.com/redpanda-data/redpanda/releases/latest/download/rpk-linux-amd64.zip
unzip -o rpk-linux-amd64.zip -d /tmp/rpk
sudo mv /tmp/rpk/rpk /usr/local/bin/rpk
sudo chmod +x /usr/local/bin/rpk

# 4. ClickHouse client binary (single static binary)
curl https://clickhouse.com/ | sh
sudo mv clickhouse /usr/local/bin/clickhouse

# 5. kubectl and kind
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.24.0/kind-linux-amd64
sudo install -o root -g root -m 0755 kind /usr/local/bin/kind
```

### 4.3 macOS (Apple Silicon / Intel with Homebrew)

```bash
# 1. Install Homebrew if missing, then core CLIs
brew update
brew install python@3.12 libpq kubectl kind minikube
brew install redpanda-data/tap/redpanda
brew install --cask docker

# 2. ClickHouse client (native macOS binary)
curl https://clickhouse.com/ | sh
sudo mv clickhouse /usr/local/bin/clickhouse

# 3. Link psql from libpq onto PATH
echo 'export PATH="$(brew --prefix libpq)/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

---

## 5. Python Virtual Environment Setup

Always isolate course dependencies inside a project-level virtual environment so system Python packages remain untouched.

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

```powershell
# Windows PowerShell / CMD (using cmd /c for non-blocking execution)
cmd /c python -m venv .venv
.\.venv\Scripts\Activate.ps1
cmd /c .\.venv\Scripts\python.exe -m pip install --upgrade pip
```

---

## 6. Verification Checklist and Smoke Commands

Run the verification script matching your OS to confirm every binary is reachable and functioning:

```bash
# Linux / macOS verification
python3 --version
docker --version
docker compose version
rpk version
psql --version
clickhouse client --version
kubectl version --client
kind version
```

```powershell
# Windows verification using cmd /c
cmd /c python --version
cmd /c docker --version
cmd /c docker compose version
cmd /c psql --version
cmd /c kubectl version --client
cmd /c kind version
```

If you prefer not to install `rpk`, `psql`, or `clickhouse-client` natively on the host, you can run them directly inside the Docker containers defined in [../lab/README_English.md](../lab/README_English.md):

```bash
# Containerized CLI fallback examples
docker exec -it <redpanda_container> rpk cluster info
docker exec -it <postgres_container> psql -U postgres -c "SELECT version();"
docker exec -it <clickhouse_container> clickhouse-client -q "SELECT version()"
```

---

## 7. Common Setup Pitfalls and Fixes

1. **Docker Daemon Permission Denied on Linux:** After running `usermod -aG docker "$USER"`, you must log out and back in (or run `newgrp docker`) for group membership to take effect.
2. **WSL2 Memory Exhaustion on Windows:** Docker Desktop with WSL2 can consume up to 50%–80% of host RAM by default. Cap it explicitly in `%UserProfile%\.wslconfig` (`memory=8GB`, `processors=4`).
3. **Port Collisions (`5432`, `8123`, `9092`):** A local PostgreSQL service on the host often occupies port `5432`. Either stop the host service or remap the container host port (e.g., `5433:5432`) in Compose.
4. **Line Ending Issues (`CRLF` vs `LF`) on Windows:** Shell scripts mounted into Linux containers fail with `/bin/sh^M: bad interpreter` if checked out with CRLF. Configure Git with `git config --global core.autocrlf input`.
5. **ARM64 (Apple Silicon) Image Emulation Slowdowns:** Prefer multi-arch official images (`postgres:16`, `clickhouse/clickhouse-server:24.8`, `redpandadata/redpanda`) rather than forcing `linux/amd64` emulation.

---

## 8. Hands-On Exercise: Verify Your Workstation End-to-End

1. Create and activate `.venv` in the repository root.
2. Verify Python, Docker, Docker Compose, and at least one Kubernetes tool (`kind` or `minikube`) report valid versions.
3. Run the first standalone Python script from [../examples/README_English.md](../examples/README_English.md) to confirm your Python runtime executes cleanly without external dependencies.
4. Review [../RUNNING_English.md](../RUNNING_English.md) and [../lab/README_English.md](../lab/README_English.md) to validate your Docker daemon can pull images and bind local ports.

**Acceptance Criteria:**
- `python --version` reports `3.10` or higher inside the active `.venv`.
- `docker compose version` returns `v2.x` and `docker ps` succeeds without permission errors.
- You can invoke `psql`, `rpk`, and `clickhouse-client` either natively or via `docker exec`.

---

## 9. Official Documentation and References

- [Python Official Downloads & venv Documentation](https://docs.python.org/3/library/venv.html)
- [Docker Engine & Compose v2 Installation](https://docs.docker.com/engine/install/)
- [Redpanda `rpk` CLI Reference](https://docs.redpanda.com/current/reference/rpk/)
- [ClickHouse Installation & Client Guide](https://clickhouse.com/docs/en/install)
- [PostgreSQL `psql` Reference](https://www.postgresql.org/docs/current/app-psql.html)
- [Kubernetes `kubectl` & `kind` Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)

---

**Navigation:** [Previous: Chapter 001 — Role and Foundations](../001_Role_and_Data_Engineering_Foundations/001_Role_and_Data_Engineering_Foundations_English.md) | [Next: Chapter 003 — Python for Data Engineering](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_English.md)
