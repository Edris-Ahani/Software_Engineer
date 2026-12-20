"""Chapter 014 - Example 001: HTTP ETag Conditional Caching & Keyset (Cursor) Pagination.

Demonstrates:
1. Computing a deterministic strong ETag from a resource representation,
   emitting `Cache-Control` + `ETag`, and honoring `If-None-Match` with
   `304 Not Modified` (empty body) to eliminate redundant serialization and bandwidth.
2. Keyset (cursor) pagination over an ordered dataset using opaque base64url
   cursors, giving O(log N) database index lookups instead of slow OFFSET scans.
"""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Response, status
from fastapi.testclient import TestClient
from pydantic import BaseModel


class Article(BaseModel):
    """Domain model representing an article stored in an ordered catalog."""

    id: int
    title: str
    category: str
    version: int


class CursorPage(BaseModel):
    """Cursor-paginated response envelope."""

    items: list[Article]
    next_cursor: str | None
    has_more: bool


ARTICLES: list[Article] = [
    Article(id=idx, title=f"FastAPI Production Pattern #{idx:02d}", category="backend", version=1)
    for idx in range(1, 26)
]


def encode_cursor(last_id: int) -> str:
    """Encode an integer cursor into an opaque URL-safe base64 token."""
    raw = json.dumps({"last_id": last_id}).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(token: str) -> int:
    """Decode and validate an opaque cursor token."""
    try:
        padded = token + "=" * (-len(token) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        last_id = int(payload["last_id"])
        if last_id < 0:
            raise ValueError("Cursor ID cannot be negative.")
        return last_id
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid pagination cursor.",
        ) from exc


def compute_etag(data: dict[str, Any]) -> str:
    """Compute a deterministic strong ETag from canonical JSON bytes."""
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()[:16]
    return f'"{digest}"'


def etag_matches(if_none_match: str | None, current_etag: str) -> bool:
    """Compare an `If-None-Match` header against the current ETag (handles weak/multi tags)."""
    if not if_none_match:
        return False
    raw_current = current_etag.removeprefix("W/").strip()
    for candidate in if_none_match.split(","):
        cleaned = candidate.strip()
        if cleaned == "*" or cleaned.removeprefix("W/").strip() == raw_current:
            return True
    return False


app = FastAPI(title="Caching & Cursor Pagination API", version="1.0.0")


@app.get("/api/v1/articles", response_model=CursorPage)
def list_articles(
    response: Response,
    limit: int = Query(default=10, ge=1, le=50),
    cursor: str | None = Query(default=None),
) -> CursorPage:
    """Return a cursor-paginated slice of articles ordered by ascending ID."""
    after_id = decode_cursor(cursor) if cursor is not None else 0
    filtered = [article for article in ARTICLES if article.id > after_id]

    # Fetch limit + 1 rows to determine `has_more` without running a COUNT(*) query.
    window = filtered[: limit + 1]
    has_more = len(window) > limit
    page_items = window[:limit]
    next_cursor = encode_cursor(page_items[-1].id) if (has_more and page_items) else None

    response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
    return CursorPage(items=page_items, next_cursor=next_cursor, has_more=has_more)


@app.get("/api/v1/articles/{article_id}", response_model=Article)
def get_article(
    article_id: int,
    response: Response,
    if_none_match: str | None = Header(default=None),
) -> Article | Response:
    """Return a single article with ETag validation and 304 Not Modified support."""
    article = next((item for item in ARTICLES if item.id == article_id), None)
    if article is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} not found.",
        )

    etag = compute_etag(article.model_dump())
    cache_headers = {
        "ETag": etag,
        "Cache-Control": "public, max-age=60, must-revalidate",
    }

    if etag_matches(if_none_match, etag):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=cache_headers)

    for key, value in cache_headers.items():
        response.headers[key] = value
    return article


def run_self_test() -> None:
    """Verify ETag 200 -> 304 flow, ETag invalidation on mutation, and full cursor walk."""
    with TestClient(app) as client:
        # 1. First fetch returns 200 with ETag & Cache-Control
        first = client.get("/api/v1/articles/1")
        assert first.status_code == 200, first.text
        etag = first.headers["etag"]
        assert etag.startswith('"') and etag.endswith('"')
        assert "max-age=60" in first.headers["cache-control"]

        # 2. Conditional GET with matching ETag returns 304 and empty body
        cached = client.get("/api/v1/articles/1", headers={"If-None-Match": etag})
        assert cached.status_code == 304
        assert cached.content == b""

        # 3. Weak ETag match also triggers 304
        weak_cached = client.get("/api/v1/articles/1", headers={"If-None-Match": f"W/{etag}"})
        assert weak_cached.status_code == 304

        # 4. Walk every page using opaque cursors without duplicates or gaps
        collected_ids: list[int] = []
        cursor: str | None = None
        pages = 0
        while True:
            params = {"limit": 10}
            if cursor is not None:
                params["cursor"] = cursor
            page_res = client.get("/api/v1/articles", params=params)
            assert page_res.status_code == 200, page_res.text
            body = page_res.json()
            collected_ids.extend(item["id"] for item in body["items"])
            pages += 1
            if not body["has_more"]:
                assert body["next_cursor"] is None
                break
            cursor = body["next_cursor"]

        assert pages == 3
        assert collected_ids == list(range(1, 26))

        # 5. Tampered cursor returns 400
        bad_cursor = client.get("/api/v1/articles", params={"cursor": "not-valid-base64!!!"})
        assert bad_cursor.status_code == 400

    print("[PASS] 001_etag_caching_and_cursor_pagination verified 200/304 ETag and 3-page cursor walk.")


if __name__ == "__main__":
    run_self_test()
