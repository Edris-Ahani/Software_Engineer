"""Demonstrate CSV, JSON (with custom codecs), and INI configuration pipelines.

Purpose:
    Show practical structured data serialization using Python's standard
    library: `csv.DictWriter`/`DictReader`, `json` with custom handling for
    `datetime` and `Decimal`, and `configparser` for INI settings.

Concepts demonstrated:
    - Writing and reading CSV with `newline=""` and `csv.DictReader`
    - Custom JSON serialization (`default` callback) and deserialization (`object_hook`)
    - Preserving exact monetary precision with `Decimal` and ISO-8601 `datetime`
    - Reading typed configuration values with `configparser.ConfigParser`

How to run:
    Windows: cmd /c py -3.12 008_Files_Serialization_and_Paths/examples/002_csv_and_json_pipelines.py
    Linux/macOS: python3 008_Files_Serialization_and_Paths/examples/002_csv_and_json_pipelines.py
"""

from __future__ import annotations

import configparser
import csv
import json
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any


def json_default_serializer(obj: Any) -> dict[str, str]:
    """Encode Decimal and datetime objects into tagged JSON dictionaries."""
    if isinstance(obj, Decimal):
        return {"__type__": "Decimal", "value": str(obj)}
    if isinstance(obj, datetime):
        return {"__type__": "datetime", "value": obj.isoformat()}
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def json_object_hook(data: dict[str, Any]) -> Any:
    """Decode tagged JSON dictionaries back into Decimal and datetime objects."""
    marker = data.get("__type__")
    if marker == "Decimal":
        return Decimal(data["value"])
    if marker == "datetime":
        return datetime.fromisoformat(data["value"])
    return data


def run_csv_pipeline(workspace: Path) -> list[dict[str, Any]]:
    """Write order rows to CSV, read them back, and convert types cleanly."""
    print("=== 1. CSV DictWriter & DictReader Pipeline ===")
    csv_path = workspace / "orders.csv"
    raw_rows = [
        {"order_id": "ORD-101", "customer": "Alice", "amount": "49.95", "status": "paid"},
        {"order_id": "ORD-102", "customer": "Bob", "amount": "120.50", "status": "paid"},
        {"order_id": "ORD-103", "customer": "Carol", "amount": "15.00", "status": "refunded"},
    ]

    with csv_path.open("w", encoding="utf-8", newline="") as file_obj:
        writer = csv.DictWriter(
            file_obj, fieldnames=["order_id", "customer", "amount", "status"]
        )
        writer.writeheader()
        writer.writerows(raw_rows)

    paid_orders: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as file_obj:
        reader = csv.DictReader(file_obj)
        for row in reader:
            if row["status"] == "paid":
                paid_orders.append(
                    {
                        "order_id": row["order_id"],
                        "customer": row["customer"],
                        "amount": Decimal(row["amount"]),
                        "exported_at": datetime(2026, 3, 1, 12, 30, tzinfo=timezone.utc),
                    }
                )

    total = sum((item["amount"] for item in paid_orders), Decimal("0.00"))
    print(f"Paid orders count : {len(paid_orders)}")
    print(f"Paid total (exact): ${total}")
    print()
    return paid_orders


def run_json_pipeline(workspace: Path, records: list[dict[str, Any]]) -> None:
    """Round-trip structured records with Decimal and datetime through JSON."""
    print("=== 2. JSON Custom Serialization & Deserialization ===")
    json_path = workspace / "paid_orders.json"
    serialized = json.dumps(records, default=json_default_serializer, indent=2)
    json_path.write_text(serialized, encoding="utf-8")

    restored = json.loads(
        json_path.read_text(encoding="utf-8"),
        object_hook=json_object_hook,
    )
    first = restored[0]
    print(f"Restored count           : {len(restored)}")
    print(f"First amount value/type  : {first['amount']} ({type(first['amount']).__name__})")
    print(
        f"First timestamp/type     : {first['exported_at'].isoformat()} "
        f"({type(first['exported_at']).__name__})"
    )
    print()


def run_ini_pipeline(workspace: Path) -> None:
    """Write and parse an INI configuration file with typed getters."""
    print("=== 3. INI Configuration via configparser ===")
    ini_path = workspace / "app.ini"
    ini_path.write_text(
        "[service]\n"
        "host = 127.0.0.1\n"
        "port = 8080\n"
        "debug = false\n"
        "timeout_seconds = 3.5\n",
        encoding="utf-8",
    )

    config = configparser.ConfigParser()
    config.read(ini_path, encoding="utf-8")

    section = config["service"]
    print(f"Host    : {section['host']}")
    print(f"Port    : {section.getint('port')} (int)")
    print(f"Debug   : {section.getboolean('debug')} (bool)")
    print(f"Timeout : {section.getfloat('timeout_seconds')} (float)")


def main() -> None:
    """Execute CSV, JSON, and INI serialization pipelines in a temp workspace."""
    with tempfile.TemporaryDirectory(prefix="py_serial_demo_") as tmp_str:
        workspace = Path(tmp_str)
        paid_orders = run_csv_pipeline(workspace)
        run_json_pipeline(workspace, paid_orders)
        run_ini_pipeline(workspace)


if __name__ == "__main__":
    main()
