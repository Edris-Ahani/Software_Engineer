"""
Purpose:
    Demonstrate production-grade structured JSON logging using Python's
    standard `logging` module combined with `contextvars` for request
    correlation IDs.

Concepts demonstrated:
    - Hierarchical loggers (`app`, `app.orders`, `app.payments`) and propagation
    - Custom `logging.Formatter` emitting single-line JSON records
    - Controlling verbosity with log levels (DEBUG, INFO, WARNING, ERROR)
    - Automatically attaching request-scoped `correlation_id` via `contextvars.ContextVar`
    - Capturing stack traces cleanly with `exc_info=True` / `logger.exception`

How to run:
    Windows: cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/002_structured_logging_setup.py
    Linux/macOS: python3 015_Testing_Logging_and_Debugging/examples/002_structured_logging_setup.py
"""

from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

# Context variable propagates cleanly across both threads (per-context) and asyncio tasks.
correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id",
    default="-",
)


class JsonLogFormatter(logging.Formatter):
    """Format log records as compact JSON lines suitable for log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": correlation_id_var.get(),
            "message": record.getMessage(),
        }
        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(extra_fields)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=True)


def configure_app_logging(level: int = logging.INFO) -> logging.Logger:
    """Attach a JSON StreamHandler to the top-level `app` logger without duplicating handlers."""
    app_logger = logging.getLogger("app")
    app_logger.setLevel(level)
    app_logger.handlers.clear()
    app_logger.propagate = False

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    app_logger.addHandler(handler)
    return app_logger


def process_order(order_id: int, amount: float) -> None:
    """Simulate a multi-module workflow emitting correlated structured logs."""
    orders_logger = logging.getLogger("app.orders")
    payments_logger = logging.getLogger("app.payments")

    orders_logger.debug("This debug line is filtered out when level is INFO")
    orders_logger.info(
        "Order validation succeeded",
        extra={"structured_fields": {"order_id": order_id, "amount": amount}},
    )

    if amount > 5000:
        payments_logger.warning(
            "High-value order flagged for manual review",
            extra={"structured_fields": {"order_id": order_id, "threshold": 5000}},
        )

    try:
        if amount <= 0:
            raise ValueError("Order amount must be strictly positive")
        payments_logger.info(
            "Payment captured",
            extra={"structured_fields": {"order_id": order_id, "status": "captured"}},
        )
    except ValueError:
        payments_logger.exception(
            "Payment validation failed",
            extra={"structured_fields": {"order_id": order_id}},
        )


def main() -> None:
    """Configure structured JSON logging and simulate two correlated requests."""
    configure_app_logging(level=logging.INFO)

    print("=== Request 1: Standard High-Value Order ===")
    token_1 = correlation_id_var.set("req-7f3a1c")
    try:
        process_order(order_id=1042, amount=6200.00)
    finally:
        correlation_id_var.reset(token_1)

    print("\n=== Request 2: Invalid Order Triggering Exception Log ===")
    token_2 = correlation_id_var.set("req-9b2d8e")
    try:
        process_order(order_id=1043, amount=-25.00)
    finally:
        correlation_id_var.reset(token_2)

    print("\nStructured logging demonstration completed.")


if __name__ == "__main__":
    main()
