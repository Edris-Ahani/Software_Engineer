"""001 - Streaming ETL Pipeline with Data Quality, Deduplication, and Quarantine.

Purpose:
    Demonstrate memory-bounded Python ETL ingestion using generators,
    schema/domain validation, idempotent deduplication, dead-letter quarantine,
    and post-run data quality reconciliation.

Working directory:
    092_Senior_Data_Engineering/

Input:
    examples/data/sample_telemetry_events.jsonl

Expected output:
    Prints per-service latency aggregates, data quality summary (valid,
    duplicates, quarantined records), and reconciliation status.

Limitations:
    Uses an in-memory deduplication set for demonstration. Production pipelines
    should store deduplication state in RocksDB (Flink), Redis with TTL, or an
    idempotent analytical merge target.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterator, List, Tuple


REQUIRED_FIELDS = (
    "event_id",
    "tenant_id",
    "service",
    "metric",
    "value",
    "status_code",
    "event_time",
)


@dataclass(frozen=True)
class TelemetryRecord:
    """Validated and typed telemetry event."""

    event_id: str
    tenant_id: str
    service: str
    metric: str
    value: float
    status_code: int
    event_time: datetime


@dataclass(frozen=True)
class QuarantineRecord:
    """Invalid raw line captured for inspection and replay."""

    line_number: int
    reason: str
    raw_payload: str


@dataclass
class PipelineReport:
    """Reconciliation and quality metrics for a single pipeline execution."""

    total_lines_read: int = 0
    valid_records: int = 0
    duplicate_records: int = 0
    quarantined_records: int = 0
    max_event_time: str = ""
    service_stats: Dict[str, Dict[str, float]] = None  # type: ignore[assignment]
    quarantine_items: List[QuarantineRecord] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.service_stats is None:
            self.service_stats = {}
        if self.quarantine_items is None:
            self.quarantine_items = []

    def is_reconciled(self) -> bool:
        """Verify that every input line is accounted for exactly once."""
        accounted = (
            self.valid_records + self.duplicate_records + self.quarantined_records
        )
        return accounted == self.total_lines_read


def stream_raw_lines(file_path: Path) -> Iterator[Tuple[int, str]]:
    """Yield (line_number, raw_line) lazily to maintain O(1) read memory."""
    with file_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if stripped:
                yield line_number, stripped


def validate_and_parse(
    line_number: int, raw_line: str
) -> Tuple[TelemetryRecord | None, QuarantineRecord | None]:
    """Validate JSON syntax, required fields, types, and domain invariants."""
    try:
        payload = json.loads(raw_line)
    except json.JSONDecodeError as exc:
        return None, QuarantineRecord(
            line_number=line_number,
            reason=f"invalid_json: {exc.msg}",
            raw_payload=raw_line,
        )

    if not isinstance(payload, dict):
        return None, QuarantineRecord(
            line_number=line_number,
            reason="payload_not_object",
            raw_payload=raw_line,
        )

    for field in REQUIRED_FIELDS:
        if field not in payload or payload[field] in (None, ""):
            return None, QuarantineRecord(
                line_number=line_number,
                reason=f"missing_or_empty_field:{field}",
                raw_payload=raw_line,
            )

    try:
        value = float(payload["value"])
        status_code = int(payload["status_code"])
        parsed_time = datetime.fromisoformat(
            str(payload["event_time"]).replace("Z", "+00:00")
        )
    except (TypeError, ValueError) as exc:
        return None, QuarantineRecord(
            line_number=line_number,
            reason=f"type_parse_error:{exc}",
            raw_payload=raw_line,
        )

    if value < 0:
        return None, QuarantineRecord(
            line_number=line_number,
            reason="domain_violation:negative_latency",
            raw_payload=raw_line,
        )

    if not (100 <= status_code <= 599):
        return None, QuarantineRecord(
            line_number=line_number,
            reason="domain_violation:invalid_http_status",
            raw_payload=raw_line,
        )

    record = TelemetryRecord(
        event_id=str(payload["event_id"]),
        tenant_id=str(payload["tenant_id"]),
        service=str(payload["service"]),
        metric=str(payload["metric"]),
        value=value,
        status_code=status_code,
        event_time=parsed_time,
    )
    return record, None


def run_pipeline(input_path: Path) -> PipelineReport:
    """Execute extract -> validate -> deduplicate -> aggregate -> reconcile."""
    report = PipelineReport()
    seen_event_ids: set[str] = set()
    aggregates: Dict[str, Dict[str, float]] = defaultdict(
        lambda: {"count": 0.0, "sum_ms": 0.0, "max_ms": 0.0, "errors_5xx": 0.0}
    )
    max_time: datetime | None = None

    for line_number, raw_line in stream_raw_lines(input_path):
        report.total_lines_read += 1
        record, quarantine = validate_and_parse(line_number, raw_line)

        if quarantine is not None:
            report.quarantined_records += 1
            report.quarantine_items.append(quarantine)
            continue

        assert record is not None
        if record.event_id in seen_event_ids:
            report.duplicate_records += 1
            continue

        seen_event_ids.add(record.event_id)
        report.valid_records += 1

        if max_time is None or record.event_time > max_time:
            max_time = record.event_time

        bucket = aggregates[record.service]
        bucket["count"] += 1.0
        bucket["sum_ms"] += record.value
        bucket["max_ms"] = max(bucket["max_ms"], record.value)
        if record.status_code >= 500:
            bucket["errors_5xx"] += 1.0

    for service, stats in sorted(aggregates.items()):
        count = stats["count"]
        report.service_stats[service] = {
            "count": int(count),
            "avg_ms": round(stats["sum_ms"] / count, 2),
            "max_ms": round(stats["max_ms"], 2),
            "errors_5xx": int(stats["errors_5xx"]),
        }

    report.max_event_time = max_time.isoformat() if max_time else ""
    return report


def main() -> None:
    """Entry point for CLI execution."""
    base_dir = Path(__file__).resolve().parent
    input_file = base_dir / "data" / "sample_telemetry_events.jsonl"
    report = run_pipeline(input_file)

    print("=== 001: Streaming ETL & Data Quality Report ===")
    print(f"Input file           : {input_file.name}")
    print(f"Total lines read     : {report.total_lines_read}")
    print(f"Valid unique records : {report.valid_records}")
    print(f"Duplicate records    : {report.duplicate_records}")
    print(f"Quarantined records  : {report.quarantined_records}")
    print(f"High-water mark      : {report.max_event_time}")
    print(f"Reconciled           : {report.is_reconciled()}")
    print("\nPer-service aggregates:")
    for service, metrics in report.service_stats.items():
        print(
            f"  - {service:14s} | count={metrics['count']:2d} "
            f"| avg_ms={metrics['avg_ms']:6.2f} "
            f"| max_ms={metrics['max_ms']:6.2f} "
            f"| errors_5xx={metrics['errors_5xx']}"
        )

    print("\nQuarantined (DLQ) records:")
    for item in report.quarantine_items:
        print(f"  - line {item.line_number:2d} | reason={item.reason}")


if __name__ == "__main__":
    main()
