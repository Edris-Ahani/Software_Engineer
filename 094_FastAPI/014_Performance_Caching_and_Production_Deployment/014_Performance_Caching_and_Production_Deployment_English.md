# Chapter 014: Performance, Caching, and Production Deployment

[Persian](./014_Performance_Caching_and_Production_Deployment_Persian.md) | [Course Home](../README_English.md) | [Previous: Ch 013 - Files, Uploads, Forms & Templates](../013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_English.md) | [Next: Ch 015 - Capstone Project: Task Management API](../015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Eliminate the top FastAPI performance bottlenecks: event-loop blocking, N+1 queries, slow offset scans, and redundant response payloads.
2. Implement HTTP conditional caching using `Cache-Control`, `ETag`, and `If-None-Match` (`304 Not Modified`), as well as keyset (cursor) pagination.
3. Build a low-overhead pure ASGI Token-Bucket rate-limiting middleware emitting standard `X-RateLimit-*` and `Retry-After` headers (`429 Too Many Requests`).
4. Size Uvicorn and Gunicorn worker counts correctly, configure `--proxy-headers`, write a secure multi-stage non-root `Dockerfile`, and front FastAPI with Nginx in production.

---

## 1. FastAPI Performance Fundamentals

FastAPI (built on Starlette + Pydantic v2 in Rust) is already among the fastest Python web frameworks. When a FastAPI service feels slow in production, the bottleneck is almost always in one of five areas:

1. **Blocking the asyncio event loop:** Calling synchronous I/O (`requests.get()`, `time.sleep()`, blocking DB drivers) inside an `async def` route stalls *every* concurrent request on that worker. Either use native async libraries (`httpx.AsyncClient`, async DB drivers) or define the route as a plain `def` so FastAPI runs it in the AnyIO worker threadpool.
2. **Database N+1 queries and missing indexes:** Always use SQLAlchemy `selectinload()` / `joinedload()` for collections and index columns used in `WHERE` and `ORDER BY`.
3. **Deep `OFFSET` pagination:** `SELECT ... OFFSET 100000 LIMIT 20` forces the database to scan and discard 100,000 rows (`O(N)`).
4. **Redundant payload serialization & transfer:** Re-sending unchanged 200 KB JSON responses over and over instead of returning `304 Not Modified` or compressing with `GZipMiddleware` / Nginx gzip/brotli.
5. **Slow JSON encoding on massive responses:** Installing `orjson` and setting `default_response_class=ORJSONResponse` accelerates large JSON serialization significantly.

---

## 2. HTTP Caching (`ETag`, `If-None-Match`, `Cache-Control`)

Before introducing Redis, leverage standard HTTP caching built into browsers, mobile SDKs, and CDNs (Cloudflare, CloudFront, Fastly):

- **`Cache-Control: public, max-age=60, stale-while-revalidate=30`** allows shared caches and browsers to reuse responses without hitting your API for 60 seconds.
- **`ETag` + `If-None-Match`:** The server computes a short hash (fingerprint) of the response body (e.g., `"9f3a1c..."`) and sends it in `ETag`. On the next request, the client sends `If-None-Match: "9f3a1c..."`. If the resource has not changed, the server immediately returns **`304 Not Modified`** with an **empty body**, saving bandwidth and client parsing time.
- **Strong vs. Weak ETags:** A strong ETag (`"abc"`) asserts byte-for-byte equivalence; a weak ETag (`W/"abc"`) asserts semantic equivalence (often added by gzip proxies). Per RFC 9110, `If-None-Match` uses weak comparison, so strip any `W/` prefix when comparing.

For expensive cross-user database aggregations, combine HTTP caching with a **Redis Cache-Aside** pattern (check Redis -> on miss query DB -> write to Redis with TTL + jitter to avoid cache stampedes).

---

## 3. Cursor (Keyset) Pagination vs. Offset Pagination

| Strategy | SQL Pattern | Complexity at Page 5,000 | Drift on Live Inserts? |
| :--- | :--- | :--- | :--- |
| **Offset (`?page=5000&limit=20`)** | `ORDER BY id LIMIT 20 OFFSET 99980` | `O(N)` — scans and discards 99,980 rows | **Yes** — rows duplicate or disappear if new records arrive |
| **Cursor / Keyset (`?cursor=eyJ...&limit=20`)** | `WHERE id > :last_id ORDER BY id LIMIT 21` | `O(log N)` — direct B-tree index seek | **No** — stable anchor point |

Notice the `LIMIT 21` (`limit + 1`) trick: fetching one extra row tells you whether `has_more` is `True` without running a slow `SELECT COUNT(*)` query! Encode the cursor as an opaque URL-safe base64 JSON payload so clients treat it as a black box and you can evolve internal sort keys later.

---

## 4. Rate Limiting with Pure ASGI Middleware

Rate limiting protects your API from abuse, credential stuffing, and noisy neighbors.

### 4.1 Algorithm Comparison

- **Fixed Window:** Counts requests per minute bucket. Simple, but allows 2x burst spikes at window boundaries (e.g., 59th second + 61st second).
- **Token Bucket (Implemented in Example 002):** Each client owns a bucket of capacity $C$ that refills continuously at rate $R$ tokens/second. Allows controlled short bursts up to $C$ while enforcing a smooth long-term average rate $R$.
- **Sliding Window Log / Counter:** Most precise across boundaries; commonly implemented in Redis with Lua scripts (`INCR`/`EXPIRE` or `ZREMRANGEBYSCORE`) so limits are shared consistently across all Uvicorn workers and Kubernetes pods.

### 4.2 Standard Rate-Limit Response Headers

When a request is allowed or throttled (`429 Too Many Requests`), emit clear headers so well-behaved clients back off gracefully:

- `X-RateLimit-Limit`: Maximum burst or window quota
- `X-RateLimit-Remaining`: Tokens left right now
- `X-RateLimit-Reset`: Seconds until the bucket refills
- `Retry-After`: Minimum seconds the client should wait before retrying (mandatory on `429`)

> **Why Pure ASGI Middleware?** Starlette's `BaseHTTPMiddleware` creates extra task groups and can buffer streaming responses. Writing a pure ASGI class (`async def __call__(self, scope, receive, send)`) intercepts `http.response.start` with minimal allocation overhead and zero interference with SSE or WebSockets.

---

## 5. Production Deployment Architecture

### 5.1 Uvicorn Workers vs. Gunicorn + UvicornWorker

Never run `--reload` in production. Choose one of two standard process models:

1. **Container / Kubernetes (Recommended):** Run **1 Uvicorn process per container** (or `uvicorn app.main:app --workers 2` on larger pods) and scale horizontally with Kubernetes Deployment replicas + HPA. Containers already provide process supervision, health checks, and clean restarts.
   ```bash
   uvicorn app.main:app \
     --host 0.0.0.0 \
     --port 8000 \
     --workers 4 \
     --proxy-headers \
     --forwarded-allow-ips="10.0.0.0/8,172.16.0.0/12" \
     --timeout-keep-alive 30
   ```
2. **Single VM / Bare Metal:** Use Gunicorn as the process manager with `UvicornWorker`:
   ```bash
   gunicorn app.main:app \
     --worker-class uvicorn.workers.UvicornWorker \
     --workers 5 \
     --bind 0.0.0.0:8000 \
     --graceful-timeout 30 \
     --keep-alive 5
   ```

**Worker Sizing Rule of Thumb:**
- Starting baseline on a dedicated VM: `workers = (2 * CPU_CORES) + 1` (for mixed async/threadpool I/O workloads), then benchmark under realistic load (Locust/k6) while watching RAM and database connection pool exhaustion (`workers * pool_size <= DB max_connections`).
- **Always pass `--proxy-headers` and restrict `--forwarded-allow-ips`** to your trusted load balancer / Nginx CIDR—never leave `--forwarded-allow-ips="*"` exposed to the public internet, or attackers can spoof `X-Forwarded-For` to bypass IP rate limits!

### 5.2 Production Multi-Stage Non-Root `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1

# --- Stage 1: Build virtual environment with compiled wheels ---
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# --- Stage 2: Minimal non-root runtime image ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Create dedicated unprivileged user
RUN groupadd --system appgroup && useradd --system --gid appgroup --home /app appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appgroup ./app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=10.0.0.0/8,172.16.0.0/12"]
```

### 5.3 Production Nginx Reverse Proxy Configuration

Put Nginx (or Envoy/ALB/Cloudflare) in front of Uvicorn for TLS termination, HTTP/2, static file caching, slow-client buffering, and hard upload caps:

```nginx
upstream fastapi_backend {
    server 127.0.0.1:8000;
    keepalive 32;
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    ssl_certificate     /etc/letsencrypt/live/api.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.example.com/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    # Reject oversized bodies before they reach Python workers
    client_max_body_size 10m;

    # Security headers
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;

    location / {
        proxy_pass http://fastapi_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }

    # Dedicated location for Server-Sent Events / WebSockets (disable buffering)
    location /api/v1/stream/ {
        proxy_pass http://fastapi_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 3600s;
    }
}
```

---

## 6. Runnable Examples

Execute both examples from the repository root (`c:\Users\Edris\MyProjects\Software_Engineer`).

### Example 001: HTTP `ETag` Conditional Caching and Keyset (Cursor) Pagination

- **File:** [`examples/001_etag_caching_and_cursor_pagination.py`](./examples/001_etag_caching_and_cursor_pagination.py)
- **Purpose:** Computes deterministic `ETag` headers, handles `If-None-Match` (both strong and weak tags) with `304 Not Modified`, sets `Cache-Control`, and walks all 25 items across 3 pages using opaque base64url cursors without `COUNT(*)` or duplicates.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\014_Performance_Caching_and_Production_Deployment\examples\001_etag_caching_and_cursor_pagination.py
  ```
- **Expected Output:**
  ```text
  [PASS] 001_etag_caching_and_cursor_pagination verified 200/304 ETag and 3-page cursor walk.
  ```
- **Limitations:** Uses an in-memory catalog list; in SQL databases, apply `WHERE id > :last_id ORDER BY id ASC LIMIT :limit_plus_one` backed by a primary-key or composite index.

### Example 002: Pure ASGI Token-Bucket Rate Limiter Middleware

- **File:** [`examples/002_in_memory_rate_limiter_middleware.py`](./examples/002_in_memory_rate_limiter_middleware.py)
- **Purpose:** Implements a zero-dependency pure ASGI middleware enforcing per-client token-bucket limits (`X-API-Key` or IP), emitting `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, and `429 Too Many Requests` + `Retry-After`, while exempting `/health/live`. Uses an injectable monotonic clock for deterministic testing.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\014_Performance_Caching_and_Production_Deployment\examples\002_in_memory_rate_limiter_middleware.py
  ```
- **Expected Output:**
  ```text
  [PASS] 002_in_memory_rate_limiter_middleware verified burst, 429, Retry-After, and refill.
  ```
- **Limitations:** State lives in a single-process dictionary and grows unbounded if millions of unique IPs hit the server. In multi-worker production clusters, move bucket state to Redis with TTL expiration and an atomic Lua script.

---

## 7. Common Mistakes and Pitfalls

1. **Running Uvicorn with `--reload` in production:** Reload watchers waste CPU, break graceful shutdowns, and prevent proper multi-worker scaling.
2. **Oversizing SQLAlchemy connection pools across multiple workers:** 8 workers x (`pool_size=20` + `max_overflow=20`) = 320 connections per container! Multiply by 5 containers and PostgreSQL rejects connections immediately. Size pools per worker or use PgBouncer.
3. **Setting `--forwarded-allow-ips="*"` on a public server:** Allows any attacker to forge `X-Forwarded-For: 1.2.3.4` on every request and completely bypass IP-based rate limiters.
4. **Running containers as `root`:** If an attacker exploits a dependency vulnerability, root inside the container dramatically increases blast radius. Always create and switch to an unprivileged `USER`.
5. **Forgetting `proxy_buffering off;` on SSE routes in Nginx:** Nginx buffers small SSE chunks until its buffer fills (4–8 KB), making real-time events appear frozen for minutes.
6. **Using in-memory rate limits or caches across multiple Gunicorn workers without realizing each worker has its own memory:** With 4 workers, a limit of 10 req/min effectively becomes ~40 req/min unless backed by Redis.

---

## 8. Practice Exercises

1. **Composite Cursor Pagination:** Update Example 001 to sort articles by `(created_at DESC, id DESC)` and encode both fields into the opaque cursor so ties on `created_at` never skip records.
2. **ETag Cache Invalidation on `PATCH`:** Add a `PATCH /api/v1/articles/{article_id}` route to Example 001 that increments `version`, and write an assertion confirming that the old `ETag` now returns `200 OK` with a new `ETag` instead of `304`.
3. **LRU Eviction for In-Memory Rate Limiter:** Enhance `TokenBucketRateLimitMiddleware` in Example 002 with a `max_clients` cap (e.g., 10,000) that evicts stale buckets to prevent memory exhaustion under DDoS attacks with spoofed IPs.
4. **Load-Test Formula Audit:** Suppose your PostgreSQL database allows `max_connections = 200` (with 20 reserved for admin/migrations) and you deploy 3 Kubernetes pods running 2 Uvicorn workers each. Calculate the maximum safe `pool_size + max_overflow` per SQLAlchemy engine.

---

[Next Chapter: 015 - Capstone Project: Task Management API ->](../015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_English.md)
