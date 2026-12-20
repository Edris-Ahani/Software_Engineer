"""Example 003: Modern Annotated constraints and Pydantic Query Parameter Models.

Demonstrates:
- Reusable Annotated type aliases for Query parameters with aliases and regex patterns.
- FastAPI 0.115+ Pydantic Query Parameter Models via Annotated[FilterParams, Query()].
- Enforcing extra="forbid" on query models to reject unknown query parameters.
"""

from typing import Annotated, Literal

from fastapi import FastAPI, Query
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Annotated Constraints & Query Models Demo")

# Reusable constrained query parameter alias
SkuQuery = Annotated[
    str,
    Query(
        alias="sku-code",
        pattern=r"^[A-Z]{3}-\d{4}$",
        description="Product SKU formatted as AAA-0000.",
    ),
]


class ProductFilterParams(BaseModel):
    """Structured query parameter contract rejecting unknown query keys."""

    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, gt=0, le=100)
    offset: int = Field(default=0, ge=0)
    order_by: Literal["created_at", "updated_at", "price"] = "created_at"
    tags: list[str] = Field(default_factory=list)


@app.get("/inventory/lookup")
def lookup_by_sku(sku: SkuQuery) -> dict[str, str]:
    """Validate a hyphenated query alias against a strict regex pattern."""
    return {"sku": sku, "warehouse": "EU-CENTRAL-1"}


@app.get("/products")
def list_products(
    filters: Annotated[ProductFilterParams, Query()],
) -> dict[str, object]:
    """Receive all query parameters bundled inside a validated Pydantic model."""
    return {
        "applied_filters": filters.model_dump(),
        "items": [],
    }


def run_self_tests() -> None:
    """Verify Annotated regex aliases, Query models, and extra='forbid'."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    sku_ok = client.get("/inventory/lookup?sku-code=LAP-2025")
    assert sku_ok.status_code == 200
    assert sku_ok.json() == {"sku": "LAP-2025", "warehouse": "EU-CENTRAL-1"}
    print("GET /inventory/lookup?sku-code=LAP-2025 ->", sku_ok.status_code, sku_ok.json())

    sku_bad = client.get("/inventory/lookup?sku-code=invalid")
    assert sku_bad.status_code == 422
    print(
        "GET /inventory/lookup?sku-code=invalid ->",
        sku_bad.status_code,
        sku_bad.json()["detail"][0]["type"],
    )

    prod_ok = client.get("/products?limit=5&offset=10&order_by=price&tags=sale&tags=new")
    assert prod_ok.status_code == 200
    assert prod_ok.json()["applied_filters"] == {
        "limit": 5,
        "offset": 10,
        "order_by": "price",
        "tags": ["sale", "new"],
    }
    print("GET /products (valid model) ->", prod_ok.status_code, prod_ok.json()["applied_filters"])

    prod_extra = client.get("/products?limit=5&unknown_param=1")
    assert prod_extra.status_code == 422
    print(
        "GET /products?unknown_param=1 ->",
        prod_extra.status_code,
        prod_extra.json()["detail"][0]["type"],
    )

    print("All Chapter 002 Example 003 checks passed.")


if __name__ == "__main__":
    run_self_tests()
