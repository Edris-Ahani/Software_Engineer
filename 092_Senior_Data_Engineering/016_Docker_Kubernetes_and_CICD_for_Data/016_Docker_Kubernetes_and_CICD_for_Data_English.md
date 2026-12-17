# Chapter 016: Docker, Kubernetes, and CI/CD for Data

> **Navigation:** [Persian Version (نسخه فارسی)](./016_Docker_Kubernetes_and_CICD_for_Data_Persian.md) | [Course Index](../README_English.md) | [Running the Lab](../RUNNING_English.md)

---

## Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Build hardened, production-grade **Docker images** for data workloads using multi-stage builds, pinned digest/version tags, non-root users, and graceful `SIGTERM` signal handling to flush in-memory buffers and commit Kafka offsets cleanly.
- Architect resilient **Kubernetes** deployments for both stateless consumers (**Deployments**) and stateful engines (**StatefulSets** + PVCs, StorageClasses, PodDisruptionBudgets, and pod anti-affinity).
- Configure CPU/memory **requests and limits** properly (especially for JVM/RocksDB/ClickHouse workloads) to eliminate surprise `OOMKilled` (`Exit Code 137`) crashes and CPU throttling.
- Autoscale streaming consumers dynamically based on **Kafka consumer lag** using **KEDA** (`ScaledObject`).
- Leverage production **Kubernetes Operators** (**Strimzi** for Kafka, **Flink Kubernetes Operator**, and **Altinity ClickHouse Operator**) for declarative lifecycle management.
- Design a complete **CI/CD & GitOps pipeline** for data engineering covering linting, unit/integration tests, schema/SQL compatibility gates, and safe zero-data-loss **Flink Savepoint upgrades**.

### Prerequisites
- Working knowledge of Kafka, Flink, and ClickHouse (Chapters 008–013).
- Reference workspace file: [`../lab/docker-compose.yml`](../lab/docker-compose.yml).

---

## Core Concepts & Internals

### 1. Docker Best Practices for Data Workloads
Unlike stateless web APIs, a data container often holds **unflushed Parquet/ClickHouse batches**, **uncommitted Kafka offsets**, or **RocksDB state**.
- **Multi-Stage Builds & Pinned Base Images:** Compile native wheels/C++ extensions (`librdkafka`, `pyarrow`, `dbt`) in a `builder` stage and copy only runtime artifacts into a slim final image. Always pin exact image tags and SHA256 digests (`python:3.11.11-slim@sha256:...`), never `:latest`.
- **Non-Root Execution:** Run as an explicit non-root UID (`USER 10001:10001`) so container escape bugs cannot compromise host storage volumes.
- **Exec Form (`ENTRYPOINT ["python", "-u", "worker.py"]`) & Graceful `SIGTERM`:** Shell form (`CMD python worker.py`) spawns `/bin/sh -c` as PID 1, which swallows `SIGTERM`. Always use JSON **exec form** so PID 1 receives `SIGTERM`, pauses Kafka polling, flushes buffered batches to ClickHouse/S3, commits offsets synchronously, and exits `0` before `terminationGracePeriodSeconds` expires (`SIGKILL`).

### 2. Kubernetes Essentials for Data Engineers
Understanding how Kubernetes schedules and protects stateful data systems separates fragile dev clusters from resilient production platforms:

| Primitive | Stateless Workers (Consumers, Spark Drivers) | Stateful Data Engines (Kafka, ClickHouse, Flink JM) |
| :--- | :--- | :--- |
| **Workload Controller** | `Deployment` (ephemeral pod names) | `StatefulSet` (stable DNS `broker-0`, ordered rollout) |
| **Storage** | Ephemeral `emptyDir` (memory/NVMe scratch) | `volumeClaimTemplates` + fast `StorageClass` (`gp3`/`io2`/`local-nvme`) |
| **Config & Secrets** | `ConfigMap` + External Secrets Operator / Vault | Same + mounted TLS certs & SASL JAAS configs |
| **Availability Guard** | `PodDisruptionBudget` (`minAvailable: 80%`) | `PodDisruptionBudget` (`maxUnavailable: 1`) + `podAntiAffinity` across AZs |
| **Health Probes** | `livenessProbe` + `readinessProbe` | `startupProbe` (critical for slow WAL/recovery!) + `readinessProbe` |

**Preventing `OOMKilled` (`Exit 137`) & Guaranteed QoS:**
- For stateful databases and JVM engines (Flink/Kafka), set **`requests.memory == limits.memory`** to achieve Kubernetes **Guaranteed QoS** so the kubelet never evicts brokers under node pressure.
- For JVM containers, size heap to **50–65% of container memory limit** (`-XX:MaxRAMPercentage=60.0`) leaving headroom for off-heap RocksDB state, Netty direct buffers, and OS page cache.
- Avoid overly tight CPU limits on latency-sensitive Kafka/ClickHouse pods—Linux CFS quota throttling introduces severe tail-latency spikes.

### 3. Autoscaling Streaming Consumers with KEDA & Production Operators
Standard Kubernetes HPA scales on CPU/memory, which is a **lagging indicator** for I/O-bound Kafka consumers. **KEDA (Kubernetes Event-driven Autoscaling)** queries Kafka broker metadata directly and scales consumer pods linearly with consumer group lag (capped by the topic's partition count!).

**Production Kubernetes Operators** encode domain-specific Day-2 SRE runbooks directly into Kubernetes CRDs:
- **Strimzi Kafka Operator:** Automates Kafka KRaft clusters, rolling broker upgrades, Cruise Control partition rebalancing, TLS cert rotation, and topic/user CRDs.
- **Apache Flink Kubernetes Operator:** Manages `FlinkDeployment` lifecycles, **automatic Savepoint-before-upgrade**, HA metadata cleanup, and reactive autoscaling.
- **Altinity ClickHouse Operator:** Manages multi-shard/multi-replica `ClickHouseInstallation` clusters, Keeper quorums, schema propagation, and zero-downtime rolling upgrades.

### 4. CI/CD & GitOps Architecture for Data Platforms
```text
[ Developer PR ]
       |
       v
+-----------------------------------------------------------------------+
| CI Pipeline (GitHub Actions / GitLab CI)                              |
|  1. Lint & Static Checks (ruff, sqlfluff, yamllint, hadolint)         |
|  2. Schema & Contract Gate (Avro/Protobuf BACKWARD compatibility)     |
|  3. Unit + Ephemeral Integration Tests (Testcontainers / Docker Comp.)|
|  4. Build Immutable Container Image + Trivy CVE Scan + Push Digest    |
+----------------------------------+------------------------------------+
                                   | PR Merged to main
                                   v
+-----------------------------------------------------------------------+
| GitOps Continuous Delivery (Argo CD / Flux)                           |
|  - Updates image digest in Helm/Kustomize repo (declarative state)    |
|  - Flink Operator: upgradeMode: savepoint -> stops job -> takes       |
|    consistent Savepoint to S3 -> starts new image from Savepoint      |
|  - Post-deploy Smoke Test + Prometheus SLO Burn Check -> Auto-Rollback|
+-----------------------------------------------------------------------+
```

---

## Production Examples & Configurations

### 1. Hardened Multi-Stage Dockerfile with Graceful Shutdown
This pattern mirrors how custom Python ingestion services alongside [`../lab/docker-compose.yml`](../lab/docker-compose.yml) should be packaged for Kubernetes:

```dockerfile
# Stage 1: Build dependencies in an isolated wheelhouse
FROM python:3.11.11-slim AS builder
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends gcc librdkafka-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# Stage 2: Minimal non-root runtime image
FROM python:3.11.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends librdkafka1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 dataeng \
    && useradd --uid 10001 --gid 10001 --shell /usr/sbin/nologin --create-home dataeng

WORKDIR /app
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels
COPY --chown=dataeng:dataeng src/ ./src/

USER 10001:10001
# Exec form ensures Python runs as PID 1 and receives SIGTERM directly
ENTRYPOINT ["python", "-m", "src.telemetry_consumer"]
```

### 2. Graceful `SIGTERM` Handler for Kafka-to-ClickHouse Consumers (Python)
```python
import logging
import signal
import sys
from types import FrameType

logger = logging.getLogger("telemetry_consumer")
shutdown_requested = False


def handle_sigterm(signum: int, frame: FrameType | None) -> None:
    """Stop polling cleanly so in-flight batch flushes and offsets commit."""
    global shutdown_requested
    logger.info("Received signal %s; initiating graceful drain...", signum)
    shutdown_requested = True


def run_consumer(consumer, sink, batch_size: int = 10000) -> None:
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    buffer: list[dict] = []

    try:
        while not shutdown_requested:
            msg = consumer.poll(timeout=1.0)
            if msg is None or msg.error():
                continue
            buffer.append(msg.value())
            if len(buffer) >= batch_size:
                sink.flush_batch(buffer)
                consumer.commit(asynchronous=False)
                buffer.clear()
    finally:
        # Final drain before Kubernetes sends SIGKILL
        if buffer:
            logger.info("Flushing final %d buffered records before exit...", len(buffer))
            sink.flush_batch(buffer)
            consumer.commit(asynchronous=False)
        consumer.close()
        logger.info("Consumer closed cleanly.")
        sys.exit(0)
```

### 3. KEDA `ScaledObject` & Stateful Upgrade (`FlinkDeployment` CRD)
```yaml
# k8s/keda-telemetry-consumer.yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: telemetry-consumer-scaler
  namespace: data-platform
spec:
  scaleTargetRef:
    name: telemetry-consumer
  pollingInterval: 15
  cooldownPeriod: 120
  minReplicaCount: 2
  maxReplicaCount: 12        # Never exceed Kafka topic partition count!
  triggers:
    - type: kafka
      metadata:
        bootstrapServers: kafka-cluster-kafka-bootstrap.kafka.svc:9092
        consumerGroup: telemetry-clickhouse-ingestor
        topic: telemetry.raw.v1
        lagThreshold: "50000"
---
# k8s/flink-telemetry-job.yaml (Apache Flink Kubernetes Operator CRD)
apiVersion: flink.apache.org/v1beta1
kind: FlinkDeployment
metadata:
  name: telemetry-aggregator
  namespace: data-platform
spec:
  image: registry.internal/data/flink-telemetry:1.19.1-sha256-abc123
  flinkVersion: v1_19
  serviceAccount: flink-runner
  flinkConfiguration:
    state.backend.type: rocksdb
    state.checkpoints.dir: s3a://corp-flink-state/checkpoints/telemetry-agg
    state.savepoints.dir: s3a://corp-flink-state/savepoints/telemetry-agg
    execution.checkpointing.interval: "30000"
  jobManager:
    resource: { memory: "2048m", cpu: 1 }
  taskManager:
    resource: { memory: "4096m", cpu: 2 }
  job:
    jarURI: local:///opt/flink/usrlib/telemetry-aggregator.jar
    parallelism: 6
    upgradeMode: savepoint   # Guarantees zero state loss during rolling upgrades
```

---

## Common Mistakes & Pitfalls

1. **Ignoring `SIGTERM` or Short `terminationGracePeriodSeconds`:** Default Kubernetes grace period is 30 seconds. If a consumer ignores `SIGTERM` (shell-form `CMD`) or takes 45 seconds to flush a huge Parquet buffer, kubelet sends `SIGKILL`, triggering duplicate writes and Kafka consumer group rebalance storms.
2. **Setting KEDA `maxReplicaCount` Higher Than Kafka Partition Count:** Extra consumer pods sit 100% idle because a Kafka partition can only be assigned to one consumer per consumer group—wasting cluster RAM/CPU.
3. **Aggressive `livenessProbe` on Stateful Databases:** If ClickHouse or Kafka is replaying a WAL during restart and a `livenessProbe` kills the container after 15 seconds, you enter an infinite `CrashLoopBackOff` loop that can corrupt local recovery progress. Always configure a generous `startupProbe`.
4. **Running `StatefulSet` Replicas on the Same Availability Zone / Node:** Without `topologySpreadConstraints` or `podAntiAffinity`, all 3 Kafka brokers or ClickHouse replicas can land on a single physical host—making a single node failure a total outage.
5. **Upgrading Flink Jobs in `stateless` Mode:** Deploying a new container image without `upgradeMode: savepoint` wipes windowed aggregations, deduplication caches, and Kafka offsets, forcing costly historical backfills.
6. **Storing Plaintext Credentials in Git or `docker-compose.yml`:** Even in dev-to-prod transitions, hardcoding S3 keys or ClickHouse passwords inside manifests leaks secrets into cluster etcd and Git history. Use Kubernetes Secrets backed by AWS Secrets Manager / Azure Key Vault (External Secrets Operator).

---

## Hands-on Exercise

### Objective
Audit [`../lab/docker-compose.yml`](../lab/docker-compose.yml) for production readiness, containerize a graceful-shutdown consumer, and write a CI + Kubernetes deployment bundle.

### Tasks
1. Inspect [`../lab/docker-compose.yml`](../lab/docker-compose.yml) and list every gap between the local lab setup and production Kubernetes requirements (image tags, resource limits, healthchecks, non-root users, persistent storage, restart policies).
2. Create a multi-stage `Dockerfile` for a Python telemetry consumer using pinned base tags, non-root UID `10001`, and exec-form `ENTRYPOINT`, and verify with `docker inspect` that it does not run as `root`.
3. Test graceful shutdown locally: start the consumer container, send `docker kill --signal=SIGTERM <container_id>`, and verify logs confirm final buffer flush and exit code `0` within 5 seconds.
4. Author a Kubernetes manifest bundle containing:
   - A `Deployment` with Guaranteed QoS memory requests/limits, `terminationGracePeriodSeconds: 60`, `readinessProbe`, and `PodDisruptionBudget`.
   - A KEDA `ScaledObject` scaling between 2 and 6 replicas when Kafka lag exceeds `25000`.
5. Write a GitHub Actions workflow (`.github/workflows/data-ci.yml`) that runs `ruff`, `sqlfluff`, pytest unit tests, and Docker build validation on every Pull Request.

### Acceptance Criteria
- `docker run --rm <image> id` reports `uid=10001`, not `uid=0(root)`.
- `SIGTERM` triggers a clean buffer flush and container exit code `0` (verified via `docker inspect --format='{{.State.ExitCode}}'`).
- `kubectl apply --dry-run=client` (or `kubeconform`) validates all Kubernetes YAML manifests with zero schema errors.
- CI workflow fails fast on syntax/lint errors and blocks merging breaking schema changes.

---

## Official Documentation References
- [Docker Multi-Stage Builds & Best Practices](https://docs.docker.com/build/building/multi-stage/)
- [Kubernetes StatefulSets & Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [KEDA Apache Kafka Scaler Documentation](https://keda.sh/docs/latest/scalers/apache-kafka/)
- [Strimzi Kafka Operator for Kubernetes](https://strimzi.io/docs/operators/latest/overview.html)
- [Apache Flink Kubernetes Operator — Job Management & Savepoints](https://nightlies.apache.org/flink/flink-kubernetes-operator-docs-main/docs/custom-resource/job-management/)
- [Altinity ClickHouse Operator for Kubernetes](https://docs.altinity.com/clickhouseoperator/)

---

> **Prev:** [Chapter 015: Data Lakehouse Architectures](../015_Data_Lakehouse_Architectures/015_Data_Lakehouse_Architectures_English.md) | **Next:** [Chapter 017: Observability, Prometheus, and Grafana](../017_Observability_Prometheus_and_Grafana/017_Observability_Prometheus_and_Grafana_English.md)
