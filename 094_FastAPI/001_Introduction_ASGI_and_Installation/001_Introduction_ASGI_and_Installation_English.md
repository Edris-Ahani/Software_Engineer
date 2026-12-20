# Chapter 001: Introduction, ASGI Architecture, and Installation

[Persian](./001_Introduction_ASGI_and_Installation_Persian.md) | [Course Index](../README_English.md) | [Next: Chapter 002 — Routing, Path, and Query Parameters →](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_English.md)

---

## 1. What Is FastAPI and Why Does It Matter?

**FastAPI** is a modern, high-performance Python web framework for building HTTP APIs, microservices, and real-time backends based on standard **Python type hints**. Unlike older Python frameworks that require separate validation libraries, manual OpenAPI specs, and third-party serializers, FastAPI unifies them into a single declarative design built on two battle-tested pillars:

1. **[Starlette](https://www.starlette.io/)**: Handles the ASGI web layer—routing, middleware, WebSockets, background tasks, streaming responses, and lifespan events.
2. **[Pydantic v2](https://docs.pydantic.dev/latest/)**: Handles data parsing, validation, serialization, and JSON Schema generation using a compiled Rust core (`pydantic-core`).

### Core Architectural Strengths

- **Single Source of Truth**: Declaring types once drives request validation, type conversion, serialization, IDE autocompletion, static analysis (`mypy`/`pyright`), and OpenAPI 3.1 documentation simultaneously.
- **Native Async + Safe Sync Execution**: Supports both `async def` endpoints running on the event loop and standard `def` endpoints automatically offloaded to an AnyIO worker threadpool so blocking I/O does not freeze the server.
- **Built-In Dependency Injection**: A composable, graph-resolved dependency system that replaces ad-hoc global state and makes testing trivial.
- **Automatic Interactive Documentation**: Every application exposes `/openapi.json`, Swagger UI at `/docs`, and ReDoc at `/redoc` without writing YAML manually.

---

## 2. WSGI vs. ASGI: Understanding the Runtime Foundation

To engineer reliable FastAPI services, you must understand the protocol sitting between the network server and your Python code.

| Aspect | WSGI (PEP 3333) | ASGI (Asynchronous Server Gateway Interface) |
| :--- | :--- | :--- |
| **Execution Model** | Synchronous callable `(environ, start_response)` | Async coroutine `async def app(scope, receive, send)` |
| **Concurrency** | Thread/process per request | Non-blocking event loop (`asyncio` / `uvloop`) + threadpool for sync work |
| **Protocols** | HTTP/1.x request-response only | HTTP/1.1, HTTP/2, WebSockets, Lifespan (`startup`/`shutdown`), SSE |
| **Servers** | Gunicorn (sync workers), Waitress, uWSGI | **Uvicorn**, Hypercorn, Daphne, Granian |
| **Frameworks** | Flask (classic), Django (classic) | **FastAPI**, Starlette, Litestar, Django ASGI |

### How ASGI Works Under the Hood

An ASGI 3.0 application is simply an asynchronous callable with three arguments:

1. **`scope: dict[str, Any]`**: Connection metadata (e.g., `type="http"`, `method="GET"`, `path="/ping"`, headers as raw byte tuples).
2. **`receive: Callable[[], Awaitable[dict]]`**: An async function returning incoming events such as `http.request` body chunks or `http.disconnect`.
3. **`send: Callable[[dict], Awaitable[None]]`**: An async function used to transmit response events: first `http.response.start` (status code and byte headers), then one or more `http.response.body` chunks.

When you write a FastAPI route, `app = FastAPI()` is itself an ASGI callable. Uvicorn accepts TCP connections, parses HTTP bytes into ASGI events, invokes `await app(scope, receive, send)`, and Starlette + FastAPI handle routing, Pydantic validation, dependency resolution, JSON encoding, and structured HTTP errors.

### Request Lifecycle in FastAPI

```text
Client HTTP Request
   -> Uvicorn (ASGI Server: TCP + HTTP parsing -> scope/receive/send)
      -> Starlette Middleware Stack (CORS, GZip, TrustedHost, Custom)
         -> FastAPI Router (Matches path + HTTP method)
            -> Dependency Injection Solver (Resolves sub-dependencies)
               -> Pydantic v2 Validation (Path, Query, Header, Cookie, Body)
                  -> Endpoint Execution (async def on loop OR def in threadpool)
                     -> Response Serialization & Filtering (response_model)
   <- Client HTTP Response (JSON / Stream / File / Error)
```

---

## 3. Official Installation Guide (Windows, Linux, macOS)

Check the official documentation for the latest versions and platform notes:
- **FastAPI Docs**: https://fastapi.tiangolo.com/
- **Pydantic v2 Docs**: https://docs.pydantic.dev/latest/
- **Uvicorn Docs**: https://www.uvicorn.org/
- **uv Package Manager Docs**: https://docs.astral.sh/uv/

FastAPI provides the `"fastapi[standard]"` extra, which installs `fastapi`, `uvicorn[standard]`, `fastapi-cli`, `httpx`, `jinja2`, `python-multipart`, `email-validator`, and `pydantic` together.

### Option A: Recommended — Using `uv` (Fast, Reproducible)

#### Windows (PowerShell / Command Prompt)

```powershell
# Install uv (official installer)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Initialize a project and add FastAPI with standard extras
cmd /c uv init my-fastapi-app
cmd /c "cd my-fastapi-app && uv add \"fastapi[standard]\""
cmd /c "cd my-fastapi-app && uv run fastapi dev main.py"
```

#### Linux & macOS

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Initialize a project and add FastAPI with standard extras
uv init my-fastapi-app
cd my-fastapi-app
uv add "fastapi[standard]"
uv run fastapi dev main.py
```

### Option B: Standard `venv` + `pip`

#### Windows (Command Prompt via `cmd /c`)

```bat
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\pip install --upgrade pip
cmd /c .venv\Scripts\pip install "fastapi[standard]"
cmd /c .venv\Scripts\uvicorn main:app --reload
```

#### Linux & macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install "fastapi[standard]"
uvicorn main:app --reload
```

### Understanding Optional Ecosystem Packages

Depending on your API requirements, you may also install targeted extras:
- `python-multipart`: Required only when parsing HTML forms (`Form(...)`) or file uploads (`UploadFile`).
- `email-validator`: Required only when using Pydantic's `EmailStr` type.
- `pydantic-settings`: Recommended for typed `.env` and environment-variable configuration (`BaseSettings`).
- `pytest` + `httpx`: Required for automated testing with `TestClient` and `AsyncClient`.

> **Environment Note for This Course**: Every runnable `.py` example in Chapters 001–006 works out of the box with core `fastapi`, `pydantic`, `starlette`, `uvicorn`, and `httpx`—no extra optional packages are required to execute the self-tests.

---

## 4. Development vs. Production Server Commands

| Mode | Command | Behavior |
| :--- | :--- | :--- |
| **Development (`fastapi-cli`)** | `fastapi dev main.py` | Auto-reload enabled, binds `127.0.0.1:8000` |
| **Development (`uvicorn`)** | `uvicorn main:app --reload --host 127.0.0.1 --port 8000` | Explicit module:object path, reload on save |
| **Production (`fastapi-cli`)** | `fastapi run main.py --workers 4` | No reload, binds `0.0.0.0:8000`, multi-worker |
| **Production (`uvicorn`)** | `uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4` | Direct ASGI server behind Nginx/Envoy/ALB |

Never enable `--reload` in production: the file watcher consumes CPU and is incompatible with `--workers > 1`.

---

## 5. OpenAPI 3.1 and Interactive Documentation

FastAPI introspects every route decorator, parameter annotation, `response_model`, status code, and docstring to compile an **OpenAPI 3.1** JSON document on first request (cached in `app.openapi_schema`).

- `GET /openapi.json`: Raw machine-readable schema (used by frontend TypeScript generators like `openapi-typescript`, Postman, and API gateways).
- `GET /docs`: Interactive Swagger UI to test endpoints directly in the browser.
- `GET /redoc`: Clean, read-only three-panel reference documentation.

In sensitive production deployments where public API discovery is undesirable, you can disable interactive docs via `FastAPI(docs_url=None, redoc_url=None, openapi_url=None)` or restrict them behind authentication/VPN.

---

## 6. Real-World Use Cases

- **High-Throughput Microservices & BFFs (Backend-for-Frontend)**: Aggregating concurrent downstream HTTP/gRPC calls with `asyncio.gather`.
- **ML / AI Model Serving & LLM Gateways**: Streaming tokens via Server-Sent Events (SSE) and validating strict JSON inference contracts.
- **Internal Platform APIs**: Auto-generating typed SDKs for web and mobile teams straight from `/openapi.json`.
- **Real-Time Dashboards & Collaboration**: Native WebSockets alongside REST endpoints in the same ASGI application.

---

## 7. Runnable Examples

### Example 001: Hello FastAPI & OpenAPI Verification
- **File**: [examples/001_hello_fastapi_and_openapi.py](./examples/001_hello_fastapi_and_openapi.py)
- **Purpose**: Creates a typed FastAPI service with `/` and `/health`, verifies JSON payloads, inspects `/openapi.json` paths and metadata, and checks Swagger UI availability at `/docs`.
- **Working Directory**: Repository root or `094_FastAPI/001_Introduction_ASGI_and_Installation`
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\001_Introduction_ASGI_and_Installation\examples\001_hello_fastapi_and_openapi.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/001_Introduction_ASGI_and_Installation/examples/001_hello_fastapi_and_openapi.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_hello_fastapi_and_openapi:app --app-dir 094_FastAPI\001_Introduction_ASGI_and_Installation\examples --reload
  ```
- **Expected Output**:
  ```text
  GET / -> 200 {'service': 'fastapi-foundations', 'message': 'Welcome to FastAPI'}
  GET /health -> 200 {'status': 'ok'}
  GET /openapi.json -> 200 openapi: 3.1.0 paths: ['/', '/health']
  GET /docs -> 200 Swagger UI HTML loaded
  All Chapter 001 Example 001 checks passed.
  ```
- **Limitations**: Uses in-memory `TestClient`; does not open a live TCP socket unless started with `uvicorn`.

### Example 002: Raw ASGI Callable vs. FastAPI
- **File**: [examples/002_asgi_raw_vs_fastapi.py](./examples/002_asgi_raw_vs_fastapi.py)
- **Purpose**: Implements a minimal raw ASGI 3.0 HTTP coroutine (`scope, receive, send`) tested via `httpx.AsyncClient(transport=ASGITransport(...))` and compares it side by side with an equivalent FastAPI application.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\001_Introduction_ASGI_and_Installation\examples\002_asgi_raw_vs_fastapi.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/001_Introduction_ASGI_and_Installation/examples/002_asgi_raw_vs_fastapi.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_asgi_raw_vs_fastapi:app --app-dir 094_FastAPI\001_Introduction_ASGI_and_Installation\examples --reload
  ```
- **Expected Output**:
  ```text
  Raw ASGI GET /ping -> 200 {'engine': 'raw-asgi', 'pong': True, 'path': '/ping'}
  Raw ASGI GET /unknown -> 404 {'detail': 'Not Found'}
  FastAPI  GET /ping -> 200 {'engine': 'fastapi', 'pong': True, 'path': '/ping'}
  FastAPI  GET /unknown -> 404 {'detail': 'Not Found'}
  All Chapter 001 Example 002 checks passed.
  ```
- **Limitations**: The raw ASGI coroutine only handles `http` scope events and ignores `lifespan` and `websocket` scopes for clarity.

---

## 8. Common Mistakes & Pitfalls

1. **Blocking the Event Loop Inside `async def`**: Calling synchronous I/O like `time.sleep()`, `requests.get()`, or a blocking SQL driver inside `async def` freezes *all* concurrent requests on that worker. Either use async libraries (`httpx.AsyncClient`, `asyncio.sleep`) or declare the endpoint with plain `def` so Starlette runs it in the threadpool.
2. **Naming Your File `fastapi.py`**: Creating a local script named `fastapi.py` shadows the installed `fastapi` package and causes `ImportError: cannot import name 'FastAPI'`.
3. **Forgetting to Expose a Module-Level `app`**: Running `uvicorn main:app` fails if `FastAPI()` is only instantiated inside `if __name__ == "__main__":`. Always keep `app = FastAPI(...)` (or an explicit `--factory` function) at module scope.
4. **Assuming Swagger UI Works Offline Without Assets**: By default `/docs` loads Swagger UI CSS/JS from a public CDN; air-gapped networks need self-hosted static Swagger assets.

---

## 9. Practice Exercises

1. **Extend Metadata and Health Probes**: Copy Example 001 and add a `/ready` endpoint that returns `{"ready": True, "version": app.version}` alongside custom OpenAPI `contact` and `license_info` metadata. Verify the metadata appears in `/openapi.json` using `TestClient`.
2. **Add a Route to Raw ASGI**: Extend `raw_asgi_app` in Example 002 to handle `GET /headers` and echo back the `user-agent` header decoded from `scope["headers"]`. Notice how much manual byte decoding FastAPI eliminates.
3. **Disable Public Docs Conditionally**: Create a helper function `create_app(env: str) -> FastAPI` that disables `/docs`, `/redoc`, and `/openapi.json` when `env == "production"` and returns `404` for `/docs` in a `TestClient` assertion.

---

[Next: Chapter 002 — Routing, Path, and Query Parameters →](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_English.md)
