"""006 - Schema Registry Compatibility Checker & Binary vs JSON Encoding.

Purpose:
    Demonstrate two critical data-contract concepts from Kafka / Redpanda
    ecosystems:
    1) Schema Registry compatibility rules (BACKWARD, FORWARD, FULL) when
       evolving event schemas safely vs introducing breaking changes.
    2) Wire-format payload size comparison between JSON and a compact binary
       framing format (Schema Registry 5-byte header + varint/packed fields).

Working directory:
    092_Senior_Data_Engineering/

Input:
    Event schema versions v1, v2 (backward-compatible), and v3 (breaking),
    plus a sample batch of 1,000 telemetry events.

Expected output:
    Prints compatibility decisions for v1->v2 and v2->v3 and wire payload
    reduction percentage from JSON to binary schema-ID framing.

Limitations:
    Implements a concise Avro/Protobuf-inspired compatibility evaluator and
    varint encoder using Python stdlib only. Use Confluent/Redpanda Schema
    Registry with fastavro or protobuf in production.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class FieldSpec:
    """Typed field specification with optional default value."""

    name: str
    field_type: str
    has_default: bool = False


@dataclass(frozen=True)
class EventSchema:
    """Versioned event schema registered under a subject."""

    subject: str
    version: int
    schema_id: int
    fields: Tuple[FieldSpec, ...]

    def field_map(self) -> Dict[str, FieldSpec]:
        return {field.name: field for field in self.fields}


def check_backward_compatibility(
    previous: EventSchema, candidate: EventSchema
) -> Tuple[bool, List[str]]:
    """New reader (candidate) must be able to read data written by previous writer."""
    errors: List[str] = []
    prev_map = previous.field_map()
    cand_map = candidate.field_map()

    for name, cand_field in cand_map.items():
        if name not in prev_map:
            if not cand_field.has_default:
                errors.append(
                    f"Added required field '{name}' without default breaks BACKWARD"
                )
        else:
            prev_field = prev_map[name]
            if prev_field.field_type != cand_field.field_type:
                errors.append(
                    f"Type changed for '{name}' ({prev_field.field_type} -> "
                    f"{cand_field.field_type}) breaks BACKWARD"
                )
    return (len(errors) == 0), errors


def check_forward_compatibility(
    previous: EventSchema, candidate: EventSchema
) -> Tuple[bool, List[str]]:
    """Old reader (previous) must be able to read data written by candidate writer."""
    errors: List[str] = []
    prev_map = previous.field_map()
    cand_map = candidate.field_map()

    for name, prev_field in prev_map.items():
        if name not in cand_map:
            if not prev_field.has_default:
                errors.append(
                    f"Removed field '{name}' without default in old reader breaks FORWARD"
                )
        else:
            cand_field = cand_map[name]
            if prev_field.field_type != cand_field.field_type:
                errors.append(
                    f"Type changed for '{name}' ({prev_field.field_type} -> "
                    f"{cand_field.field_type}) breaks FORWARD"
                )
    return (len(errors) == 0), errors


def encode_varint(value: int) -> bytes:
    """Encode an unsigned integer using Protobuf-style base-128 varint."""
    if value < 0:
        raise ValueError("varint expects non-negative integer")
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            break
    return bytes(out)


def encode_schema_registry_binary(
    schema_id: int, event_ts: int, service_code: int, latency_ms: float, status_code: int
) -> bytes:
    """Encode event with Confluent/Redpanda 5-byte wire header + compact binary fields."""
    # Magic byte (0x00) + 4-byte big-endian schema ID
    header = struct.pack(">BI", 0, schema_id)
    body = (
        encode_varint(event_ts)
        + encode_varint(service_code)
        + struct.pack("<f", latency_ms)
        + encode_varint(status_code)
    )
    return header + body


def run_demo() -> Dict[str, object]:
    """Evaluate schema evolution scenarios and measure wire payload savings."""
    schema_v1 = EventSchema(
        subject="telemetry.events-value",
        version=1,
        schema_id=101,
        fields=(
            FieldSpec("event_ts", "int64", has_default=False),
            FieldSpec("service", "string", has_default=False),
            FieldSpec("latency_ms", "float32", has_default=False),
            FieldSpec("status_code", "int32", has_default=False),
        ),
    )

    # Safe evolution: adds optional field with default
    schema_v2_safe = EventSchema(
        subject="telemetry.events-value",
        version=2,
        schema_id=102,
        fields=schema_v1.fields + (FieldSpec("region", "string", has_default=True),),
    )

    # Breaking evolution: changes status_code from int32 to string & adds required field
    schema_v3_breaking = EventSchema(
        subject="telemetry.events-value",
        version=3,
        schema_id=103,
        fields=(
            FieldSpec("event_ts", "int64", has_default=False),
            FieldSpec("service", "string", has_default=False),
            FieldSpec("latency_ms", "float32", has_default=False),
            FieldSpec("status_code", "string", has_default=False),
            FieldSpec("trace_id", "string", has_default=False),
        ),
    )

    v2_backward, v2_b_errs = check_backward_compatibility(schema_v1, schema_v2_safe)
    v2_forward, v2_f_errs = check_forward_compatibility(schema_v1, schema_v2_safe)
    v3_backward, v3_b_errs = check_backward_compatibility(
        schema_v2_safe, schema_v3_breaking
    )

    json_total = 0
    binary_total = 0
    for i in range(1000):
        ts = 1_765_960_000 + i
        latency = 45.5 + (i % 50)
        status = 200
        json_payload = json.dumps(
            {
                "event_ts": ts,
                "service": "checkout-api",
                "latency_ms": latency,
                "status_code": status,
                "region": "eu-central-1",
            }
        ).encode("utf-8")
        bin_payload = encode_schema_registry_binary(
            schema_id=102,
            event_ts=ts,
            service_code=2,
            latency_ms=latency,
            status_code=status,
        )
        json_total += len(json_payload)
        binary_total += len(bin_payload)

    savings_pct = round((1.0 - binary_total / json_total) * 100.0, 2)
    return {
        "v1_to_v2_backward": v2_backward,
        "v1_to_v2_forward": v2_forward,
        "v1_to_v2_errors": v2_b_errs + v2_f_errs,
        "v2_to_v3_backward": v3_backward,
        "v2_to_v3_errors": v3_b_errs,
        "json_bytes_1000": json_total,
        "binary_bytes_1000": binary_total,
        "savings_percent": savings_pct,
    }


def main() -> None:
    """Print compatibility checks and binary encoding savings."""
    res = run_demo()
    print("=== 006: Schema Evolution & Binary Wire Encoding ===")
    print(
        f"v1 -> v2 (safe add default) : BACKWARD={res['v1_to_v2_backward']} "
        f"| FORWARD={res['v1_to_v2_forward']}"
    )
    print(f"v2 -> v3 (breaking change)  : BACKWARD={res['v2_to_v3_backward']}")
    for err in res["v2_to_v3_errors"]:  # type: ignore[union-attr]
        print(f"  - violation: {err}")
    print(f"\n1,000 events JSON size      : {res['json_bytes_1000']:,} bytes")
    print(f"1,000 events Binary+Header  : {res['binary_bytes_1000']:,} bytes")
    print(f"Bandwidth & storage savings : {res['savings_percent']}%")


if __name__ == "__main__":
    main()
