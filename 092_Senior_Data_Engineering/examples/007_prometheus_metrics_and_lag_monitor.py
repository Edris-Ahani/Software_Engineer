"""007 - Prometheus Metrics Exposition & Streaming Lag/Backpressure Monitor.

Purpose:
    Demonstrate production observability for streaming pipelines:
    1) Exporting valid Prometheus text exposition format (Counter, Gauge,
       Histogram buckets) without external libraries.
    2) Evaluating actionable SLO alerting rules for Kafka consumer lag,
       Flink backpressure ratio, and DLQ error rate.

Working directory:
    092_Senior_Data_Engineering/

Input:
    Simulated telemetry snapshot of a streaming ingestion pipeline across
    three partitions.

Expected output:
    Prints Prometheus text exposition payload and fired alerts with severity.

Limitations:
    Exports metrics to stdout rather than binding an HTTP socket so execution
    is non-blocking and deterministic. In production, expose `/metrics` via
    `prometheus_client` and scrape with Prometheus + Grafana.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class AlertEvent:
    """Actionable alert emitted when a pipeline SLO threshold is breached."""

    name: str
    severity: str
    summary: str


@dataclass(frozen=True)
class PipelineMetricsSnapshot:
    """Point-in-time operational signals for a streaming pipeline."""

    pipeline_name: str
    records_ingested_total: int
    dlq_records_total: int
    partition_lags: Dict[int, int]
    flink_backpressure_ratio: float
    processing_latencies_ms: List[float]


def render_prometheus_exposition(snapshot: PipelineMetricsSnapshot) -> str:
    """Render metrics in standard Prometheus text exposition format (0.0.4)."""
    lines: List[str] = [
        "# HELP pipeline_records_ingested_total Total records ingested by pipeline.",
        "# TYPE pipeline_records_ingested_total counter",
        (
            f'pipeline_records_ingested_total{{pipeline="{snapshot.pipeline_name}"}} '
            f"{snapshot.records_ingested_total}"
        ),
        "# HELP pipeline_dlq_records_total Total records routed to dead-letter queue.",
        "# TYPE pipeline_dlq_records_total counter",
        (
            f'pipeline_dlq_records_total{{pipeline="{snapshot.pipeline_name}"}} '
            f"{snapshot.dlq_records_total}"
        ),
        "# HELP kafka_consumer_partition_lag Current offset lag per partition.",
        "# TYPE kafka_consumer_partition_lag gauge",
    ]

    for partition_id, lag in sorted(snapshot.partition_lags.items()):
        lines.append(
            f'kafka_consumer_partition_lag{{pipeline="{snapshot.pipeline_name}",'
            f'partition="{partition_id}"}} {lag}'
        )

    lines.extend(
        [
            "# HELP flink_task_backpressure_ratio Fraction of time task is backpressured (0-1).",
            "# TYPE flink_task_backpressure_ratio gauge",
            (
                f'flink_task_backpressure_ratio{{pipeline="{snapshot.pipeline_name}"}} '
                f"{snapshot.flink_backpressure_ratio:.2f}"
            ),
            "# HELP pipeline_batch_latency_ms Processing latency histogram in ms.",
            "# TYPE pipeline_batch_latency_ms histogram",
        ]
    )

    buckets = [50.0, 100.0, 250.0, 500.0, 1000.0]
    for upper in buckets:
        count = sum(1 for val in snapshot.processing_latencies_ms if val <= upper)
        lines.append(
            f'pipeline_batch_latency_ms_bucket{{pipeline="{snapshot.pipeline_name}",'
            f'le="{upper:g}"}} {count}'
        )
    lines.append(
        f'pipeline_batch_latency_ms_bucket{{pipeline="{snapshot.pipeline_name}",'
        f'le="+Inf"}} {len(snapshot.processing_latencies_ms)}'
    )
    lines.append(
        f'pipeline_batch_latency_ms_sum{{pipeline="{snapshot.pipeline_name}"}} '
        f"{sum(snapshot.processing_latencies_ms):.2f}"
    )
    lines.append(
        f'pipeline_batch_latency_ms_count{{pipeline="{snapshot.pipeline_name}"}} '
        f"{len(snapshot.processing_latencies_ms)}"
    )

    return "\n".join(lines) + "\n"


def evaluate_alerts(snapshot: PipelineMetricsSnapshot) -> List[AlertEvent]:
    """Evaluate production SLO thresholds and return actionable alerts."""
    alerts: List[AlertEvent] = []
    total_lag = sum(snapshot.partition_lags.values())
    max_partition_lag = max(snapshot.partition_lags.values(), default=0)

    if total_lag > 10_000:
        alerts.append(
            AlertEvent(
                name="KafkaConsumerLagHigh",
                severity="critical",
                summary=(
                    f"Total lag {total_lag} exceeds 10,000 "
                    f"(max single partition lag={max_partition_lag})"
                ),
            )
        )

    if snapshot.flink_backpressure_ratio >= 0.50:
        alerts.append(
            AlertEvent(
                name="FlinkBackpressureSustained",
                severity="warning",
                summary=(
                    f"Backpressure ratio {snapshot.flink_backpressure_ratio:.2f} >= 0.50; "
                    "check ClickHouse sink throughput or partition skew"
                ),
            )
        )

    if snapshot.records_ingested_total > 0:
        dlq_ratio = snapshot.dlq_records_total / snapshot.records_ingested_total
        if dlq_ratio > 0.01:
            alerts.append(
                AlertEvent(
                    name="DataQualityDLQSpike",
                    severity="warning",
                    summary=f"DLQ ratio {dlq_ratio:.2%} exceeds 1.00% threshold",
                )
            )

    return alerts


def run_monitor_demo() -> Dict[str, object]:
    """Generate metrics exposition output and evaluate SLO alert rules."""
    snapshot = PipelineMetricsSnapshot(
        pipeline_name="telemetry_realtime_v1",
        records_ingested_total=120_000,
        dlq_records_total=1_800,
        partition_lags={0: 420, 1: 14_500, 2: 390},
        flink_backpressure_ratio=0.68,
        processing_latencies_ms=[35.0, 62.5, 88.0, 145.0, 310.0, 720.0],
    )
    exposition = render_prometheus_exposition(snapshot)
    alerts = evaluate_alerts(snapshot)
    return {"exposition": exposition, "alerts": alerts}


def main() -> None:
    """Print Prometheus exposition text and triggered alerts."""
    result = run_monitor_demo()
    print("=== 007: Prometheus Exposition & Streaming Alerts ===")
    print(result["exposition"])
    print("Triggered Alerts:")
    for alert in result["alerts"]:  # type: ignore[union-attr]
        print(f"  [{alert.severity.upper()}] {alert.name}: {alert.summary}")


if __name__ == "__main__":
    main()
