"""001 - Produce Synthetic Telemetry Events to Redpanda/Kafka via HTTP Pandaproxy.

Purpose:
    Publish realistic JSON telemetry events into the `telemetry.raw` topic in
    the local Docker Compose lab using Redpanda's HTTP Pandaproxy REST endpoint
    (zero extra client compilation required on Windows/Linux/macOS; uses Python
    stdlib urllib).

Working directory:
    092_Senior_Data_Engineering/

Input:
    CLI arguments (--count, --endpoint, --topic).

Expected output:
    Prints number of telemetry events produced and partition/offset metadata.

Limitations:
    HTTP Pandaproxy is convenient for local lab testing. Production producers
    should use native Kafka protocol clients (e.g., confluent-kafka / librdkafka)
    with Avro/Protobuf serialization and Schema Registry validation.
"""

from __future__ import annotations

import argparse
import json
import random
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Dict, List


TENANTS = ("tenant-alpha", "tenant-beta", "tenant-gamma")
SERVICES = ("checkout-api", "search-api", "payments-api", "inventory-api")


def build_event_batch(count: int, seed: int = 42) -> List[Dict[str, object]]:
    """Generate deterministic synthetic telemetry payloads."""
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    records: List[Dict[str, object]] = []
    for idx in range(count):
        tenant = rng.choice(TENANTS)
        service = rng.choice(SERVICES)
        status = 503 if rng.random() < 0.05 else 200
        latency = round(rng.uniform(35.0, 450.0), 2)
        payload = {
            "event_id": f"lab-evt-{int(now.timestamp())}-{idx:05d}",
            "tenant_id": tenant,
            "service": service,
            "metric": "latency_ms",
            "value": latency,
            "status_code": status,
            "event_time": now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        }
        records.append({"key": f"{tenant}:{service}", "value": payload})
    return records


def publish_to_pandaproxy(
    endpoint: str, topic: str, records: List[Dict[str, object]]
) -> Dict[str, object]:
    """Send records to Redpanda Pandaproxy REST API."""
    url = f"{endpoint.rstrip('/')}/topics/{topic}"
    body = json.dumps({"records": records}).encode("utf-8")
    req = urllib.request.Request(
        url=url,
        data=body,
        headers={
            "Content-Type": "application/vnd.kafka.json.v2+json",
            "Accept": "application/vnd.kafka.v2+json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    """Parse CLI flags and publish telemetry events to the local lab."""
    parser = argparse.ArgumentParser(
        description="Produce telemetry events to local Redpanda lab."
    )
    parser.add_argument("--count", type=int, default=50, help="Number of events")
    parser.add_argument(
        "--endpoint",
        default="http://localhost:18082",
        help="Redpanda Pandaproxy HTTP endpoint",
    )
    parser.add_argument("--topic", default="telemetry.raw", help="Target Kafka topic")
    args = parser.parse_args()

    records = build_event_batch(args.count)
    try:
        result = publish_to_pandaproxy(args.endpoint, args.topic, records)
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Could not reach Redpanda at {args.endpoint}. "
            f"Start the lab first (`docker compose up -d`). Details: {exc}"
        )

    offsets = result.get("offsets", [])
    print(f"Published {len(offsets)} events to topic '{args.topic}'.")
    if offsets:
        print(f"First offset: {offsets[0]} | Last offset: {offsets[-1]}")


if __name__ == "__main__":
    main()
