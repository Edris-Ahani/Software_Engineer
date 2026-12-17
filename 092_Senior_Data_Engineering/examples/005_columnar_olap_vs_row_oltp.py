"""005 - Columnar OLAP (ClickHouse Concepts) vs Row-Oriented OLTP Benchmark.

Purpose:
    Demonstrate why analytical columnar databases like ClickHouse dramatically
    outperform row-oriented engines on analytical scans:
    1) Columnar projection (reading only needed columns)
    2) Sparse primary index over sorted granules (ClickHouse MergeTree style)
    3) Delta + zlib columnar compression vs raw row JSON size

Working directory:
    092_Senior_Data_Engineering/

Input:
    50,000 synthetic sorted telemetry records generated deterministically.

Expected output:
    Prints storage compression ratio (row JSON vs columnar compressed) and
    granules scanned vs skipped for a targeted service + time range query.

Limitations:
    Educational Python model. Real ClickHouse executes SIMD vectorized C++
    pipelines over disk-backed compressed column files (.bin) and mark files (.mrk2).
"""

from __future__ import annotations

import bisect
import json
import struct
import zlib
from dataclasses import dataclass
from typing import Dict, List, Tuple


GRANULE_SIZE = 8192


@dataclass(frozen=True)
class GranuleMark:
    """Sparse primary index entry recording the first sort key of each granule."""

    granule_index: int
    start_row: int
    first_service: str
    first_ts: int


class MiniMergeTreeTable:
    """Simplified ClickHouse MergeTree table sorted by (service, timestamp)."""

    def __init__(self, rows: List[Tuple[str, int, float, int, str]]) -> None:
        # Sort by primary key: (service, ts)
        sorted_rows = sorted(rows, key=lambda r: (r[0], r[1]))
        self.row_count = len(sorted_rows)

        # Store columns contiguously (columnar layout)
        self.col_service: List[str] = [r[0] for r in sorted_rows]
        self.col_ts: List[int] = [r[1] for r in sorted_rows]
        self.col_latency: List[float] = [r[2] for r in sorted_rows]
        self.col_status: List[int] = [r[3] for r in sorted_rows]
        self.col_payload: List[str] = [r[4] for r in sorted_rows]

        # Build sparse primary index: 1 mark per GRANULE_SIZE rows
        self.sparse_index: List[GranuleMark] = []
        for idx, start_row in enumerate(range(0, self.row_count, GRANULE_SIZE)):
            self.sparse_index.append(
                GranuleMark(
                    granule_index=idx,
                    start_row=start_row,
                    first_service=self.col_service[start_row],
                    first_ts=self.col_ts[start_row],
                )
            )

    def compressed_columnar_bytes(self) -> int:
        """Measure compressed byte size using delta encoding on timestamps + zlib."""
        # Delta-encode timestamps before compression (ClickHouse Delta codec idea)
        deltas = [self.col_ts[0]] + [
            self.col_ts[i] - self.col_ts[i - 1] for i in range(1, self.row_count)
        ]
        ts_bytes = zlib.compress(
            b"".join(struct.pack("<q", d) for d in deltas), level=6
        )
        service_bytes = zlib.compress(
            "\n".join(self.col_service).encode("utf-8"), level=6
        )
        latency_bytes = zlib.compress(
            struct.pack(f"<{self.row_count}f", *self.col_latency), level=6
        )
        status_bytes = zlib.compress(
            struct.pack(f"<{self.row_count}H", *self.col_status), level=6
        )
        payload_bytes = zlib.compress(
            "\n".join(self.col_payload).encode("utf-8"), level=6
        )
        return (
            len(ts_bytes)
            + len(service_bytes)
            + len(latency_bytes)
            + len(status_bytes)
            + len(payload_bytes)
        )

    def query_avg_latency_with_pruning(
        self, target_service: str, min_ts: int, max_ts: int
    ) -> Dict[str, float | int]:
        """Use sparse granule index to skip irrelevant granules and project 3 columns."""
        keys = [(m.first_service, m.first_ts) for m in self.sparse_index]
        start_granule = max(0, bisect.bisect_right(keys, (target_service, min_ts)) - 1)
        end_granule = min(
            len(self.sparse_index) - 1,
            bisect.bisect_right(keys, (target_service, max_ts)),
        )

        granules_scanned = 0
        rows_inspected = 0
        matched_rows = 0
        latency_sum = 0.0

        for g_idx in range(start_granule, end_granule + 1):
            granules_scanned += 1
            start_row = self.sparse_index[g_idx].start_row
            end_row = min(start_row + GRANULE_SIZE, self.row_count)
            # Only touch col_service, col_ts, col_latency (col_payload never read!)
            for r in range(start_row, end_row):
                rows_inspected += 1
                if (
                    self.col_service[r] == target_service
                    and min_ts <= self.col_ts[r] <= max_ts
                ):
                    matched_rows += 1
                    latency_sum += self.col_latency[r]

        avg_latency = round(latency_sum / matched_rows, 2) if matched_rows else 0.0
        return {
            "total_granules": len(self.sparse_index),
            "granules_scanned": granules_scanned,
            "rows_inspected": rows_inspected,
            "matched_rows": matched_rows,
            "avg_latency": avg_latency,
        }


def run_benchmark(num_rows: int = 50_000) -> Dict[str, object]:
    """Generate synthetic dataset and compare row storage vs columnar MergeTree."""
    services = ["auth-api", "billing-api", "checkout-api", "inventory-api", "search-api"]
    base_ts = 1_765_960_000
    rows: List[Tuple[str, int, float, int, str]] = []

    for i in range(num_rows):
        service = services[i % len(services)]
        ts = base_ts + (i // len(services)) * 5
        latency = 40.0 + float((i * 17) % 160)
        status = 500 if (i % 97 == 0) else 200
        payload = f"trace_id=tr-{i:07d};region=eu-central-1;host=node-{i % 12:02d}"
        rows.append((service, ts, latency, status, payload))

    # Row-oriented JSON size (typical raw document / OLTP JSONB payload baseline)
    row_json_bytes = sum(
        len(
            json.dumps(
                {
                    "service": r[0],
                    "ts": r[1],
                    "latency_ms": r[2],
                    "status": r[3],
                    "payload": r[4],
                }
            ).encode("utf-8")
        )
        for r in rows
    )

    table = MiniMergeTreeTable(rows)
    columnar_bytes = table.compressed_columnar_bytes()
    compression_ratio = round(row_json_bytes / columnar_bytes, 2)

    query_stats = table.query_avg_latency_with_pruning(
        target_service="checkout-api",
        min_ts=base_ts + 10_000,
        max_ts=base_ts + 20_000,
    )

    return {
        "num_rows": num_rows,
        "row_json_bytes": row_json_bytes,
        "columnar_compressed_bytes": columnar_bytes,
        "compression_ratio": compression_ratio,
        "query_stats": query_stats,
    }


def main() -> None:
    """Run columnar vs row benchmark and print summary."""
    result = run_benchmark()
    q = result["query_stats"]
    assert isinstance(q, dict)

    print("=== 005: Columnar OLAP (MergeTree) vs Row Storage ===")
    print(f"Total rows                : {result['num_rows']}")
    print(f"Row JSON size (bytes)     : {result['row_json_bytes']:,}")
    print(f"Columnar+Delta+zlib bytes : {result['columnar_compressed_bytes']:,}")
    print(f"Compression ratio         : {result['compression_ratio']}x")
    print(
        f"Sparse index pruning      : scanned {q['granules_scanned']} / "
        f"{q['total_granules']} granules ({q['rows_inspected']} / "
        f"{result['num_rows']} rows inspected)"
    )
    print(
        f"Query result (checkout)   : matched={q['matched_rows']} rows | "
        f"avg_latency={q['avg_latency']} ms"
    )


if __name__ == "__main__":
    main()
