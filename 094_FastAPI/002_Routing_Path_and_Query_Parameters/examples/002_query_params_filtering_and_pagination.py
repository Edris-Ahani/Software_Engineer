"""Example 002: Query parameters, repeated list filters, sorting, and pagination.

Demonstrates:
- Required vs. optional query parameters with defaults.
- Parsing repeated query keys (e.g., ?tag=python&tag=async) into list[str].
- Deterministic sorting and offset/limit pagination metadata.
"""

from typing import Annotated, Literal

from fastapi import FastAPI, Query

app = FastAPI(title="Query Filtering & Pagination Demo")

CATALOG: list[dict[str, object]] = [
    {"id": 1, "name": "FastAPI Mastery", "price": 45, "tags": ["python", "api", "async"]},
    {"id": 2, "name": "PostgreSQL Internals", "price": 55, "tags": ["sql", "database"]},
    {"id": 3, "name": "Async Python Deep Dive", "price": 40, "tags": ["python", "async"]},
    {"id": 4, "name": "Distributed Systems", "price": 60, "tags": ["architecture", "api"]},
    {"id": 5, "name": "Docker in Production", "price": 35, "tags": ["devops", "containers"]},
]


@app.get("/books")
def list_books(
    q: Annotated[str | None, Query(min_length=2, max_length=50)] = None,
    tag: Annotated[list[str] | None, Query(description="Filter by one or more tags")] = None,
    max_price: Annotated[int | None, Query(gt=0)] = None,
    sort_by: Literal["id", "name", "price"] = "id",
    order: Literal["asc", "desc"] = "asc",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> dict[str, object]:
    """Filter, sort, and paginate the in-memory book catalog."""
    filtered = list(CATALOG)

    if q is not None:
        needle = q.lower()
        filtered = [b for b in filtered if needle in str(b["name"]).lower()]

    if tag:
        required_tags = {t.lower() for t in tag}
        filtered = [
            b for b in filtered if required_tags.issubset({str(t).lower() for t in b["tags"]})
        ]

    if max_price is not None:
        filtered = [b for b in filtered if int(b["price"]) <= max_price]

    filtered.sort(key=lambda item: item[sort_by], reverse=(order == "desc"))
    total = len(filtered)
    page_items = filtered[offset : offset + limit]

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": page_items,
    }


@app.get("/books/search")
def required_search(
    keyword: Annotated[str, Query(min_length=2, description="Mandatory search term")],
) -> dict[str, object]:
    """Endpoint demonstrating a required query parameter (no default value)."""
    matches = [b for b in CATALOG if keyword.lower() in str(b["name"]).lower()]
    return {"keyword": keyword, "count": len(matches), "items": matches}


def run_self_tests() -> None:
    """Test optional filters, repeated tags, sorting, pagination, and required params."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    tag_resp = client.get("/books?tag=python&tag=async&sort_by=price&order=asc")
    assert tag_resp.status_code == 200
    data = tag_resp.json()
    assert data["total"] == 2
    assert [item["name"] for item in data["items"]] == [
        "Async Python Deep Dive",
        "FastAPI Mastery",
    ]
    print("GET /books?tag=python&tag=async ->", tag_resp.status_code, data["total"], "matches")

    page_resp = client.get("/books?sort_by=price&order=desc&offset=1&limit=2")
    assert page_resp.status_code == 200
    page = page_resp.json()
    assert page["total"] == 5
    assert [item["price"] for item in page["items"]] == [55, 45]
    print("GET /books (paginated) ->", page_resp.status_code, [i["price"] for i in page["items"]])

    req_ok = client.get("/books/search?keyword=python")
    assert req_ok.status_code == 200
    assert req_ok.json()["count"] == 1
    print("GET /books/search?keyword=python ->", req_ok.status_code, req_ok.json()["count"])

    req_missing = client.get("/books/search")
    assert req_missing.status_code == 422
    print(
        "GET /books/search (missing keyword) ->",
        req_missing.status_code,
        req_missing.json()["detail"][0]["type"],
    )

    print("All Chapter 002 Example 002 checks passed.")


if __name__ == "__main__":
    run_self_tests()
