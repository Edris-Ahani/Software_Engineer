"""
Example 001: Modular APIRouters, API Versioning (/api/v1 vs /api/v2), and Shared Dependencies.

Demonstrates:
1. Composing modular `APIRouter` instances with prefixes, OpenAPI tags, and
   router-level dependencies applied automatically to every route inside the router.
2. Evolving an API cleanly across `/api/v1/items` (legacy schema + deprecation header)
   and `/api/v2/items` (enriched schema with currency and pagination metadata).
3. Verifying OpenAPI route registration and versioned behavior via `TestClient`.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Response, status
from fastapi.testclient import TestClient
from pydantic import BaseModel

CATALOG_DATA: list[dict[str, Any]] = [
    {"id": 1, "name": "USB-C Hub", "price_cents": 4500, "currency": "USD", "in_stock": True},
    {"id": 2, "name": "4K Monitor", "price_cents": 39900, "currency": "USD", "in_stock": False},
]


def verify_client_header(
    x_client_app: str | None = Header(default=None),
) -> str:
    """Shared router-level dependency enforcing an explicit client identifier."""
    if not x_client_app:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required X-Client-App header",
        )
    return x_client_app


def mark_v1_deprecated(response: Response) -> None:
    """Router-level dependency signaling clients that v1 is deprecated."""
    response.headers["Deprecation"] = "true"
    response.headers["Sunset"] = "2027-01-01"


# --- API v1 Router ---
class ItemV1(BaseModel):
    id: int
    name: str
    price_dollars: float


router_v1 = APIRouter(
    prefix="/items",
    tags=["Items v1 (Deprecated)"],
    dependencies=[Depends(verify_client_header), Depends(mark_v1_deprecated)],
)


@router_v1.get("", response_model=list[ItemV1])
def list_items_v1() -> list[ItemV1]:
    """Legacy v1 representation returning float dollars."""
    return [
        ItemV1(id=item["id"], name=item["name"], price_dollars=item["price_cents"] / 100.0)
        for item in CATALOG_DATA
    ]


# --- API v2 Router ---
class MoneyV2(BaseModel):
    amount_cents: int
    currency: str


class ItemV2(BaseModel):
    id: int
    name: str
    price: MoneyV2
    in_stock: bool


class ItemListV2Response(BaseModel):
    api_version: str
    client: str
    total: int
    items: list[ItemV2]


router_v2 = APIRouter(
    prefix="/items",
    tags=["Items v2"],
    dependencies=[Depends(verify_client_header)],
)


@router_v2.get("", response_model=ItemListV2Response)
def list_items_v2(
    only_in_stock: bool = False,
    client_app: str = Depends(verify_client_header),
) -> ItemListV2Response:
    """Modern v2 representation returning structured money objects and metadata."""
    filtered = [item for item in CATALOG_DATA if not only_in_stock or item["in_stock"]]
    items = [
        ItemV2(
            id=item["id"],
            name=item["name"],
            price=MoneyV2(amount_cents=item["price_cents"], currency=item["currency"]),
            in_stock=item["in_stock"],
        )
        for item in filtered
    ]
    return ItemListV2Response(
        api_version="2.0",
        client=client_app,
        total=len(items),
        items=items,
    )


# Mount versioned routers under parent `/api/v1` and `/api/v2` prefixes.
app = FastAPI(title="Modular APIRouters and Versioning Demo")
app.include_router(router_v1, prefix="/api/v1")
app.include_router(router_v2, prefix="/api/v2")


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Missing shared router dependency header fails on both v1 and v2
        assert client.get("/api/v1/items").status_code == 400
        assert client.get("/api/v2/items").status_code == 400

        headers = {"X-Client-App": "web-dashboard"}

        # 2. v1 returns legacy schema + Deprecation/Sunset headers
        r_v1 = client.get("/api/v1/items", headers=headers)
        assert r_v1.status_code == 200
        assert r_v1.headers.get("deprecation") == "true"
        assert r_v1.headers.get("sunset") == "2027-01-01"
        print("GET /api/v1/items ->", r_v1.json())
        assert r_v1.json()[0]["price_dollars"] == 45.0

        # 3. v2 returns structured MoneyV2 + filtering without deprecation header
        r_v2 = client.get("/api/v2/items", params={"only_in_stock": True}, headers=headers)
        assert r_v2.status_code == 200
        assert "deprecation" not in r_v2.headers
        v2_data = r_v2.json()
        print("GET /api/v2/items ->", v2_data)
        assert v2_data["api_version"] == "2.0"
        assert v2_data["client"] == "web-dashboard"
        assert v2_data["total"] == 1
        assert v2_data["items"][0]["price"]["amount_cents"] == 4500

    print("All modular APIRouter and versioning assertions passed.")
