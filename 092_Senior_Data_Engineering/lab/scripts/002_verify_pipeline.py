"""002 - Query ClickHouse Rollups to Verify End-to-End Streaming Ingestion.

Purpose:
    Verify that telemetry events published to Redpanda flowed into ClickHouse
    `analytics.telemetry_events` and populated the incremental materialized view
    `analytics.telemetry_1m_rollup` using ClickHouse's HTTP interface (stdlib).

Working directory:
    092_Senior_Data_Engineering/

Input:
    Running ClickHouse instance at http://localhost:8123.

Expected output:
    Prints raw row count and merged 1-minute rollup aggregates per service.

Limitations:
    Requires the Docker Compose lab to be running and `telemetry.raw` topic
    created and populated.
"""

from __future__ import annotations

import argparse
import base64
import urllib.error
import urllib.parse
import urllib.request


ROLLUP_QUERY = """
SELECT
    tenant_id,
    service,
    bucket_1m,
    countMerge(event_count) AS events,
    round(avgMerge(avg_latency), 2) AS avg_ms,
    round(quantileMerge(0.95)(p95_latency), 2) AS p95_ms,
    sumMerge(errors_5xx) AS errors_5xx
FROM analytics.telemetry_1m_rollup
GROUP BY tenant_id, service, bucket_1m
ORDER BY bucket_1m DESC, tenant_id, service
LIMIT 20
FORMAT PrettyCompact
""".strip()


def run_clickhouse_query(
    endpoint: str, user: str, password: str, query: str
) -> str:
    """Execute a read-only SQL query over ClickHouse HTTP interface."""
    encoded_query = urllib.parse.urlencode({"query": query})
    url = f"{endpoint.rstrip('/')}/?{encoded_query}"
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        url=url,
        headers={"Authorization": f"Basic {token}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return response.read().decode("utf-8")


def main() -> None:
    """Query ClickHouse raw count and 1-minute rollups."""
    parser = argparse.ArgumentParser(description="Verify ClickHouse lab ingestion.")
    parser.add_argument("--endpoint", default="http://localhost:8123")
    parser.add_argument("--user", default="analyst")
    parser.add_argument("--password", default="analyst_dev_password")
    args = parser.parse_args()

    try:
        raw_count = run_clickhouse_query(
            args.endpoint,
            args.user,
            args.password,
            "SELECT count() FROM analytics.telemetry_events",
        ).strip()
        rollup_table = run_clickhouse_query(
            args.endpoint, args.user, args.password, ROLLUP_QUERY
        )
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Could not reach ClickHouse at {args.endpoint}. "
            f"Start the lab first (`docker compose up -d`). Details: {exc}"
        )

    print(f"Raw telemetry rows in ClickHouse: {raw_count}\n")
    print("1-Minute Rollups (AggregatingMergeTree + Materialized View):")
    print(rollup_table)


if __name__ == "__main__":
    main()
