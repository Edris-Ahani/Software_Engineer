"""
Example 002: FastAPI BackgroundTasks for Post-Response Audit Logs and Notifications.

Demonstrates:
1. Scheduling both synchronous and asynchronous background tasks on a route.
2. Injecting BackgroundTasks into a dependency as well as the endpoint itself.
3. Returning a 202 Accepted response immediately while audit/email work runs
   after the response is prepared.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

app = FastAPI(title="BackgroundTasks Audit and Notification Demo")

# In-memory sinks used to verify background execution deterministically.
AUDIT_LOG: list[dict[str, Any]] = []
SENT_NOTIFICATIONS: list[dict[str, Any]] = []


class OrderCreateRequest(BaseModel):
    """Payload for creating a customer order."""

    customer_name: str = Field(min_length=2, max_length=80)
    recipient_address: str = Field(min_length=5, max_length=120)
    item_sku: str = Field(min_length=3, max_length=32)
    quantity: int = Field(ge=1, le=100)


def write_audit_entry(action: str, actor: str, metadata: dict[str, Any]) -> None:
    """Synchronous background task that records an immutable audit event."""
    AUDIT_LOG.append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "actor": actor,
            "metadata": metadata,
        }
    )


async def dispatch_order_notification(
    recipient_address: str,
    order_id: str,
    item_sku: str,
) -> None:
    """Asynchronous background task simulating an outbound email/webhook dispatch."""
    await asyncio.sleep(0.01)
    SENT_NOTIFICATIONS.append(
        {
            "recipient": recipient_address,
            "order_id": order_id,
            "subject": f"Order {order_id} confirmed for {item_sku}",
        }
    )


def schedule_request_audit(background_tasks: BackgroundTasks) -> str:
    """Dependency that registers a generic audit task shared across routes."""
    trace_id = f"trace-{len(AUDIT_LOG) + 1:04d}"
    background_tasks.add_task(
        write_audit_entry,
        action="http.order_endpoint_invoked",
        actor="api-gateway",
        metadata={"trace_id": trace_id},
    )
    return trace_id


@app.post("/orders", status_code=status.HTTP_202_ACCEPTED)
async def create_order(
    payload: OrderCreateRequest,
    background_tasks: BackgroundTasks,
    trace_id: str = Depends(schedule_request_audit),
) -> dict[str, Any]:
    """Accept an order and schedule post-response audit and email tasks."""
    order_id = f"ORD-{len(SENT_NOTIFICATIONS) + 1001}"

    background_tasks.add_task(
        write_audit_entry,
        action="order.created",
        actor=payload.customer_name,
        metadata={
            "order_id": order_id,
            "item_sku": payload.item_sku,
            "quantity": payload.quantity,
            "trace_id": trace_id,
        },
    )
    background_tasks.add_task(
        dispatch_order_notification,
        recipient_address=payload.recipient_address,
        order_id=order_id,
        item_sku=payload.item_sku,
    )

    return {
        "order_id": order_id,
        "status": "accepted",
        "trace_id": trace_id,
    }


@app.get("/diagnostics/events")
def get_recorded_events() -> dict[str, Any]:
    """Inspect audit logs and notifications recorded by background tasks."""
    return {
        "audit_count": len(AUDIT_LOG),
        "notification_count": len(SENT_NOTIFICATIONS),
        "audit_log": AUDIT_LOG,
        "notifications": SENT_NOTIFICATIONS,
    }


if __name__ == "__main__":
    AUDIT_LOG.clear()
    SENT_NOTIFICATIONS.clear()

    with TestClient(app) as client:
        response = client.post(
            "/orders",
            json={
                "customer_name": "Sara Karimi",
                "recipient_address": "sara@example.com",
                "item_sku": "SKU-LAPTOP-01",
                "quantity": 2,
            },
        )
        assert response.status_code == 202
        body = response.json()
        print("POST /orders ->", body)
        assert body["status"] == "accepted"
        assert body["order_id"] == "ORD-1001"

        # Starlette's TestClient awaits BackgroundTasks before returning the response.
        diag_response = client.get("/diagnostics/events")
        assert diag_response.status_code == 200
        diag = diag_response.json()
        print("GET /diagnostics/events ->", diag)

        assert diag["audit_count"] == 2
        assert diag["audit_log"][0]["action"] == "http.order_endpoint_invoked"
        assert diag["audit_log"][1]["action"] == "order.created"
        assert diag["notification_count"] == 1
        assert diag["notifications"][0]["recipient"] == "sara@example.com"

    print("All BackgroundTasks assertions passed.")
