# Chapter 017: Observability, Prometheus, and Grafana

> **Navigation:** [Persian Version (نسخه فارسی)](./017_Observability_Prometheus_and_Grafana_Persian.md) | [Course Index](../README_English.md) | [Running the Lab](../RUNNING_English.md)

---

## Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Instrument and monitor the **Four Golden Signals for Data Pipelines**: Throughput, End-to-End Freshness/Latency, Error/DLQ Rate, and Saturation (Consumer Lag & Backpressure).
- Explain **Prometheus internals**—pull/scrape architecture, Service Discovery, Exporters, TSDB chunk storage, and the four core metric types (**Counter**, **Gauge**, **Histogram**, **Summary**)—and write accurate **PromQL** queries using `rate()`, `increase()`, and `histogram_quantile()`.
- Identify and alert on the highest-signal production metrics across **Kafka/Redpanda**, **Apache Flink**, and **ClickHouse**.
- Design high-signal **Grafana dashboards** and **multi-window multi-burn-rate SLO alerts** that eliminate alert fatigue and pair every page with an actionable runbook.
- Execute systematic **troubleshooting playbooks** when consumer lag climbs, Flink checkpoints time out, or ClickHouse hits `Too many parts`.

### Prerequisites
- Familiarity with Kafka, Flink, ClickHouse, and Docker/Kubernetes deployments (Chapters 008–016).
- Reference workspace files: [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py) and [`../lab/monitoring/prometheus.yml`](../lab/monitoring/prometheus.yml).

---

## Core Concepts & Internals

### 1. The Four Golden Signals for Data Pipelines
Classic web SRE golden signals must be adapted to asynchronous, stateful streaming and batch pipelines:

| Golden Signal | Data Platform Meaning | Primary Metric Examples | SLO Example |
| :--- | :--- | :--- | :--- |
| **Throughput** | Volume of records/bytes ingested & emitted per second | `rate(pipeline_records_ingested_total[5m])` | Drop > 40% vs. 7d baseline triggers warning |
| **Freshness / Latency** | End-to-end age (`ingest_time - event_time` or watermark lag) | `histogram_quantile(0.99, ...)` / `flink_watermark_lag_ms` | p99 data freshness `< 120 seconds` |
| **Error / DLQ Rate** | Schema violations, poison pills, sink write failures | `rate(pipeline_dlq_records_total[5m]) / rate(ingested[5m])` | DLQ ratio `< 0.5%` over 15m rolling window |
| **Saturation** | Queue buildup, backpressure, merge backlog, memory pressure | `kafka_consumergroup_lag`, `backPressuredTimeMsPerSecond` | Lag trends to zero within 10m; backpressure `< 20%` |

### 2. Prometheus Architecture & Metric Types
Prometheus operates on a **pull (scrape) model**, periodically fetching `/metrics` HTTP endpoints discovered dynamically (via Kubernetes SD, Consul, or static config) and storing samples in a local TSDB while pushing alert evaluations to **Alertmanager**:

```text
+-------------------+   HTTP GET /metrics   +--------------------+   PromQL   +-------------------+
| Kafka Exporter    | <--------------------+                    | <----------+ Grafana Dashboards|
| Flink PromReport  | <--------------------+  Prometheus Server |            +-------------------+
| ClickHouse /metr. | <--------------------+  (Scrape + TSDB +  |
| Custom Py Service | <--------------------+   Rule Evaluator)  | --alerts-> +-------------------+
+-------------------+                       +--------------------+            | Alertmanager      |
        ^                                                                     | (Dedupe/Route ->  |
        | Service Discovery (K8s Pods / Static Targets)                       |  PagerDuty/Slack) |
                                                                              +-------------------+
```

**Choosing the Right Metric Type:**
- **Counter:** Monotonically increasing cumulative total (resets only on process restart). *Never graph raw counters*—always wrap in `rate()` or `increase()`. Examples: `records_processed_total`, `dlq_events_total`.
- **Gauge:** Point-in-time snapshot that goes up and down. Examples: `kafka_consumer_lag`, `clickhouse_active_parts`, `jvm_heap_used_bytes`.
- **Histogram:** Counts observations into configurable `_bucket{le="..."}` bins plus `_sum` and `_count`. **Aggregatable across pods/replicas** using `sum by (le) (rate(..._bucket[5m]))` + `histogram_quantile()`! Always prefer Histograms (or Native Histograms) over Summaries in distributed pipelines.
- **Summary:** Calculates quantiles client-side on a single process. **Cannot be aggregated across multiple replicas** (averaging p99 across 10 Flink TaskManagers is mathematically invalid).

### 3. Critical Production Metrics by Engine

| Engine | Metric Name / Signal | Healthy Baseline | Failure Meaning & Root Cause |
| :--- | :--- | :--- | :--- |
| **Kafka / Redpanda** | `kafka_consumergroup_lag` | Flat or returning to 0 | Consumer crash, slow downstream sink, or partition skew |
| **Kafka / Redpanda** | `kafka_server_replicamanager_underreplicatedpartitions` | **Strictly `0`** | Broker disk failure, network saturation, or GC pause |
| **Kafka / Redpanda** | Broker Disk Usage & Network Handler Idle % | Disk `< 75%`, Idle `> 30%` | Retention misconfigured or producer burst saturating NIC |
| **Apache Flink** | `flink_taskmanager_job_task_backPressuredTimeMsPerSecond` | `< 200 ms/s` | Downstream sink (ClickHouse/S3) throttling or hot key skew |
| **Apache Flink** | `lastCheckpointDuration` & `numberOfFailedCheckpoints` | `< 50%` of interval; `0` fails | RocksDB disk I/O contention, S3 throttling, or heavy backpressure |
| **Apache Flink** | `numRestarts` & `currentInputWatermark` lag | `0` restarts; lag `< SLA` | OOM loop, unhandled deserialization error, or idle partition blocking watermark |
| **ClickHouse** | `ClickHouseAsyncMetrics_MaxPartCountForPartition` | `< 100` (warn `> 300`) | Tiny unbatched inserts overwhelming background merge threads |
| **ClickHouse** | `ClickHouseMetrics_Merge` & `BackgroundMergesPoolTask` | Stable, well below pool limit | Merge starvation leading to `Too many parts` insert rejections |
| **ClickHouse** | Query duration p95/p99 & `MemoryTracking` | `< 75%` RAM limit | Missing primary key filter, huge `JOIN` / `GROUP BY` spill |

### 4. Multi-Burn-Rate Alerting & Troubleshooting Playbooks
Instead of paging engineers on noisy instantaneous spikes (`lag > 1000`), use **actionable, sustained, multi-window alerts**:
- **Symptom-based paging (Critical / PagerDuty):** Page only when user/business SLO is burning rapidly (e.g., 5-minute AND 1-hour error/freshness burn rate > 14.4x, meaning a 30-day error budget would exhaust in 2 hours).
- **Cause-based tickets (Warning / Slack):** Alert to Slack when leading indicators degrade (ClickHouse partition parts > 250, broker disk > 75%, Flink checkpoint duration creeping up).

**Rapid Triage Playbook — "Consumer Lag Is Climbing Steadily":**
1. **Check Flink/Consumer Backpressure:** Is `backPressuredTimeMsPerSecond` near `1000 ms/s` on the sink operator?
   - *If YES:* Problem is downstream! Inspect ClickHouse `MaxPartCountForPartition`, merge queue, or S3 503 throttling.
   - *If NO:* Problem is inside the consumer/transform stage (CPU saturation, GC pauses, hot partition key skew, or stuck external API lookup).
2. **Check Partition Skew:** Compare lag per partition (`kafka_consumergroup_lag` grouped by `partition`). If 1 partition has 95% of lag while 11 are at 0, you have a **hot partition key** (e.g., `tenant_id="default"` or `null`).
3. **Mitigate & Recover:** Scale consumer replicas up to partition count (via KEDA), fix sink batch sizing, or temporarily shed non-critical enrichment lookups while draining backlog.

---

## Production Examples & Configurations

### 1. Prometheus Scrape Config (`prometheus.yml`)
Aligned with [`../lab/monitoring/prometheus.yml`](../lab/monitoring/prometheus.yml), scraping Kafka/Redpanda, Flink, ClickHouse, and custom Python pipeline exporters:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "/etc/prometheus/alerts/data_platform_rules.yml"

scrape_configs:
  - job_name: "redpanda_or_kafka"
    metrics_path: "/public_metrics"
    static_configs:
      - targets: ["redpanda:9644"]

  - job_name: "flink_cluster"
    static_configs:
      - targets: ["flink-jobmanager:9249", "flink-taskmanager:9249"]

  - job_name: "clickhouse"
    metrics_path: "/metrics"
    static_configs:
      - targets: ["clickhouse:9363"]

  - job_name: "python_lag_and_pipeline_monitor"
    static_configs:
      - targets: ["host.docker.internal:8000"]
```

### 2. Essential PromQL Queries & Actionable Alert Rules
```yaml
# alerts/data_platform_rules.yml
groups:
  - name: data_pipeline_slos
    rules:
      # 1. Alert on sustained consumer lag growth (not brief spikes)
      - alert: KafkaConsumerLagSustainedGrowth
        expr: |
          sum by (consumergroup, topic) (kafka_consumergroup_lag) > 100000
          and deriv(sum by (consumergroup, topic) (kafka_consumergroup_lag)[15m:1m]) > 0
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Consumer lag growing continuously for {{ $labels.consumergroup }}"
          runbook_url: "https://wiki.internal/runbooks/kafka-lag-triage"

      # 2. Alert when DLQ error ratio breaches 1% over 10m
      - alert: HighPipelineDLQRatio
        expr: |
          (
            sum(rate(pipeline_dlq_records_total[10m]))
            / clamp_min(sum(rate(pipeline_records_ingested_total[10m])), 1)
          ) > 0.01
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "DLQ error ratio exceeded 1% (current: {{ $value | humanizePercentage }})"

      # 3. Alert on Flink chronic backpressure (>70% over 10m)
      - alert: FlinkOperatorBackpressured
        expr: |
          avg by (job_name, task_name) (
            flink_taskmanager_job_task_backPressuredTimeMsPerSecond
          ) > 700
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Flink task {{ $labels.task_name }} backpressured > 70%"

      # 4. Alert before ClickHouse hits max_parts_in_total (default 300)
      - alert: ClickHouseTooManyPartsRisk
        expr: ClickHouseAsyncMetrics_MaxPartCountForPartition > 200
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "ClickHouse partition part count at {{ $value }} (risk of insert rejection)"
```

### 3. Instrumenting a Python Pipeline Service with Prometheus Client
This pattern complements [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py), exposing bounded-cardinality Counters, Histograms, and Lag Gauges:

```python
from prometheus_client import Counter, Gauge, Histogram, start_http_server
import time

RECORDS_INGESTED = Counter(
    "pipeline_records_ingested_total",
    "Total records consumed from Kafka",
    ["topic", "service"],
)
DLQ_RECORDS = Counter(
    "pipeline_dlq_records_total",
    "Total invalid records routed to DLQ",
    ["topic", "error_code"],
)
END_TO_END_LATENCY = Histogram(
    "pipeline_end_to_end_freshness_seconds",
    "Seconds elapsed between event_time and sink commit",
    ["service"],
    buckets=(0.1, 0.5, 1.0, 5.0, 15.0, 30.0, 60.0, 120.0, 300.0),
)
CONSUMER_LAG = Gauge(
    "pipeline_kafka_consumer_lag",
    "Current consumer group offset lag per topic partition",
    ["topic", "partition", "consumer_group"],
)


def start_metrics_endpoint(port: int = 8000) -> None:
    """Expose /metrics HTTP endpoint for Prometheus scraping."""
    start_http_server(port)


def observe_batch_commit(topic: str, service: str, count: int, freshness_sec: float) -> None:
    RECORDS_INGESTED.labels(topic=topic, service=service).inc(count)
    END_TO_END_LATENCY.labels(service=service).observe(freshness_sec)
```

---

## Common Mistakes & Pitfalls

1. **Using `irate()` for Alerting Rules:** `irate()` computes the instantaneous rate over only the last 2 scrape samples, making alerts hyper-sensitive to 15-second jitter. Always use `rate([5m])` or `rate([10m])` in alert expressions.
2. **Putting High-Cardinality Values in Prometheus Labels:** Labeling `DLQ_RECORDS` with `event_id`, `user_id`, or raw exception stack strings creates millions of TSDB series and crashes Prometheus with OOM. Restrict labels to small, closed enums (`error_code`, `service`, `topic`).
3. **Alerting on Static Lag Thresholds Alone:** A topic receiving 500,000 events/sec naturally shows 100,000 lag for 200 milliseconds—totally healthy! Always alert on **time-based lag** (`lag / consumption_rate`) or **positive lag derivative (`deriv(...) > 0`) sustained over time**.
4. **Averaging Quantiles Across Instances:** Computing `avg(summary_latency_p99)` across multiple pods is meaningless. Expose **Histograms** and compute `histogram_quantile(0.99, sum by (le) (rate(pipeline_end_to_end_freshness_seconds_bucket[5m])))`.
5. **Monitoring Only Infrastructure (CPU/RAM) Without Data Freshness:** A deadlocked consumer uses 0% CPU and 20% RAM—all infra dashboards look green while executive dashboards display 12-hour-stale numbers. Always alert on **business freshness** and **zero-throughput anomalies**.
6. **Dashboards Without Hierarchy or Runbooks:** Dumping 40 unsorted charts onto one Grafana screen slows incident response. Structure dashboards top-down: **SLO Summary -> Golden Signals -> Engine Internals -> Drill-Down Logs/Traces**.

---

## Hands-on Exercise

### Objective
Run and extend the observability lab using [`../lab/monitoring/prometheus.yml`](../lab/monitoring/prometheus.yml) and [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py), then simulate a failure to verify alert firing.

### Tasks
1. Launch Prometheus, Grafana, and the telemetry stack via [`../RUNNING_English.md`](../RUNNING_English.md) and verify all scrape targets show `UP` at `http://localhost:9090/targets`.
2. Run [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py) and inspect raw Prometheus exposition format at `http://localhost:8000/metrics`.
3. Write three PromQL queries in the Prometheus UI and build a corresponding Grafana dashboard with 4 panels:
   - Ingestion throughput (`sum(rate(pipeline_records_ingested_total[5m]))`).
   - p95 and p99 end-to-end freshness (`histogram_quantile(0.99, sum by (le) (rate(..._bucket[5m])))`).
   - DLQ error percentage over 5 minutes.
   - Consumer lag per partition + ClickHouse `ClickHouseAsyncMetrics_MaxPartCountForPartition`.
4. Add the alert rules from this chapter to Prometheus, then simulate a sink slowdown (pause the consumer or inject 5% malformed events) and watch the alert transition from `Inactive -> Pending -> Firing`.

### Acceptance Criteria
- Prometheus `/targets` shows 100% `UP` targets with scrape durations `< 500ms`.
- Grafana dashboard renders live throughput, p99 freshness, DLQ ratio, and consumer lag without missing series.
- Simulated failure reliably triggers `HighPipelineDLQRatio` or `KafkaConsumerLagSustainedGrowth` into `Firing` state and auto-resolves once normal processing resumes.

---

## Official Documentation References
- [Prometheus Querying Basics & PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus Histograms & Summaries Best Practices](https://prometheus.io/docs/practices/histograms/)
- [Google SRE Workbook — Alerting on SLOs (Multi-Burn-Rate)](https://sre.google/workbook/alerting-on-slos/)
- [Apache Flink Metrics & Prometheus Reporter](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/metrics/)
- [ClickHouse Built-in Prometheus Endpoint](https://clickhouse.com/docs/en/operations/server-configuration-parameters/settings#prometheus)
- [Grafana Dashboard Best Practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)

---

> **Prev:** [Chapter 016: Docker, Kubernetes, and CI/CD for Data](../016_Docker_Kubernetes_and_CICD_for_Data/016_Docker_Kubernetes_and_CICD_for_Data_English.md) | **Next:** [Chapter 018: Cloud Data Engineering (AWS and Azure)](../018_Cloud_Data_Engineering_AWS_and_Azure/018_Cloud_Data_Engineering_AWS_and_Azure_English.md)
