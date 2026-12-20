# Comprehensive FastAPI Engineering Handbook

[Persian](README_Persian.md) · [Language Selector](README.md) · [Installation & Running Guide](RUNNING_English.md) · [Validation Report](VALIDATION_English.md) · [Previous Topic: Python Handbook](../093_Python/README_English.md)

This self-contained, 16-chapter handbook takes you from **your first ASGI endpoint to production-ready FastAPI systems**. Every chapter lives in its own zero-padded, three-digit directory (`001_` through `016_`) with paired English and Persian documentation and dedicated numbered runnable FastAPI applications (`examples/001_...py`, `002_...py`, `003_...py`), plus a complete multi-file Clean Architecture Capstone Project in Chapter 015.

---

## Prerequisites & How to Study

- **Prerequisites:** Solid familiarity with Python functions, classes, type hints, decorators, and `async`/`await` (covered completely in [093_Python](../093_Python/README_English.md)), plus basic HTTP concepts (methods, status codes, headers, JSON).
- **Dependencies:** Core runnable examples use `fastapi`, `pydantic`, `uvicorn`, `httpx`, `sqlalchemy`, `PyJWT`, `bcrypt`, `websockets`, and `pytest` (listed in [requirements.txt](requirements.txt)). Optional production extras (`pydantic-settings`, `python-multipart`, `email-validator`, `aiosqlite`, `asyncpg`, `redis`) are separated into [requirements-optional.txt](requirements-optional.txt).
- **Every example is dual-mode:** You can run any example directly (`py -3.12 <file>`) to execute its built-in non-blocking `TestClient`/`httpx` verification suite, **or** launch it interactively with Uvicorn (`uvicorn ...:app --reload`) to explore its live `/docs` Swagger UI!

---

## Ordered Learning Path (16 Chapters)

| # | Chapter | Key Topics | Runnable Examples (`examples/` or `project/`) |
| :---: | :--- | :--- | :--- |
| 001 | [Introduction, ASGI, and Installation](001_Introduction_ASGI_and_Installation/001_Introduction_ASGI_and_Installation_English.md) | Starlette + Pydantic v2, WSGI vs ASGI, `uv`/`pip` setup, Uvicorn, OpenAPI `/docs` | `001_hello_fastapi_and_openapi.py`, `002_asgi_raw_vs_fastapi.py` |
| 002 | [Routing, Path, and Query Parameters](002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_English.md) | Route ordering, `Enum` path params, `Path`, `Query`, `Annotated`, query parameter models | `001_path_params_enums_and_ordering.py`, `002_query_params_filtering_and_pagination.py`, `003_annotated_constraints_and_models.py` |
| 003 | [Request Body and Pydantic v2](003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_English.md) | `BaseModel`, `ConfigDict`, validators, `@computed_field`, `exclude_unset` PATCH, discriminated unions | `001_pydantic_models_and_nested_bodies.py`, `002_custom_validators_and_computed_fields.py`, `003_partial_updates_and_discriminated_unions.py` |
| 004 | [Responses, Status Codes, and Headers](004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_English.md) | `response_model` secret filtering, `201`/`204`, `Header`, `Cookie`, `StreamingResponse`, `FileResponse` | `001_response_models_and_status_codes.py`, `002_headers_cookies_and_custom_responses.py`, `003_streaming_and_file_responses.py` |
| 005 | [Error Handling and Validation Customization](005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_English.md) | `HTTPException`, custom domain exceptions, RFC 7807 `application/problem+json`, OpenAPI error docs | `001_http_exceptions_and_error_contracts.py`, `002_custom_domain_exception_handlers.py`, `003_rfc7807_validation_error_override.py` |
| 006 | [Dependency Injection Deep Dive](006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_English.md) | `Depends`, callable classes, DAG sub-dependencies, `use_cache`, `yield` cleanup, `dependency_overrides` | `001_function_and_class_dependencies.py`, `002_sub_dependencies_and_caching.py`, `003_yield_dependencies_and_overrides.py` |
| 007 | [Async, Background Tasks, and Lifespan](007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_English.md) | `async def` vs `def` threadpool, non-blocking I/O, `BackgroundTasks`, `@asynccontextmanager` `lifespan` | `001_sync_vs_async_and_threadpool.py`, `002_background_tasks_audit_and_emails.py`, `003_lifespan_state_and_resource_cleanup.py` |
| 008 | [Databases, SQLAlchemy 2.0, and Migrations](008_Databases_SQLAlchemy_2_and_Migrations/008_Databases_SQLAlchemy_2_and_Migrations_English.md) | SQLAlchemy 2.0 `Mapped`, Repository/UoW, transactions, N+1 prevention (`selectinload`), Alembic | `001_sqlalchemy2_models_and_crud_api.py`, `002_repository_pattern_and_transactions.py`, `003_relationships_and_n_plus_1_prevention.py` |
| 009 | [Authentication, Authorization, and Security](009_Authentication_Authorization_and_Security/009_Authentication_Authorization_and_Security_English.md) | `bcrypt`, `PyJWT` access/refresh tokens, `HTTPBearer`, `APIKeyHeader`, OAuth2, RBAC, CORS, OWASP | `001_api_key_and_bearer_auth.py`, `002_jwt_auth_and_bcrypt_hashing.py`, `003_rbac_permissions_and_cors.py` |
| 010 | [Middleware, APIRouter, and Clean Architecture](010_Middleware_APIRouter_and_Clean_Architecture/010_Middleware_APIRouter_and_Clean_Architecture_English.md) | `APIRouter` versioning, pure ASGI middleware vs `BaseHTTPMiddleware`, `X-Request-ID`, layered design | `001_api_routers_and_versioning.py`, `002_pure_asgi_middleware_and_request_id.py`, `003_layered_clean_architecture_app.py` |
| 011 | [WebSockets, SSE, and Streaming](011_WebSockets_SSE_and_Streaming/011_WebSockets_SSE_and_Streaming_English.md) | WebSocket rooms & `ConnectionManager`, Server-Sent Events (`text/event-stream`), NDJSON streaming | `001_websocket_echo_and_rooms.py`, `002_sse_server_sent_events.py`, `003_ndjson_streaming_response.py` |
| 012 | [Testing, Configuration, and Observability](012_Testing_Configuration_and_Observability/012_Testing_Configuration_and_Observability_English.md) | `TestClient`, async `httpx.AsyncClient` + `ASGITransport`, 12-Factor config, `/health/*`, Prometheus | `001_testclient_and_dependency_overrides.py`, `002_async_httpx_testing.py`, `003_settings_health_probes_and_metrics.py` |
| 013 | [Files, Uploads, Forms, and Templates](013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_English.md) | Streaming uploads with size limits & magic-byte checks, path-traversal defense, `UploadFile`/Forms, CSV | `001_streaming_binary_upload_with_limits.py`, `002_safe_file_download_and_csv_export.py` |
| 014 | [Performance, Caching, and Production Deployment](014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_English.md) | `ETag`/`304`, cursor pagination, ASGI rate limiting, Uvicorn workers, multi-stage Docker, Nginx | `001_etag_caching_and_cursor_pagination.py`, `002_in_memory_rate_limiter_middleware.py` |
| 015 | [Capstone Project: Task Management API](015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_English.md) | Full Clean-Architecture multi-file FastAPI + SQLAlchemy 2.0 + JWT + RBAC + RFC 7807 + pytest suite | `project/` ([README](015_Capstone_Project_Task_Management_API/project/README_English.md)) |
| 016 | [Exercises, Solutions, and Troubleshooting](016_Exercises_Solutions_and_Troubleshooting/016_Exercises_Solutions_and_Troubleshooting_English.md) | 12 progressive FastAPI exercises, full model solutions, and production troubleshooting matrix | `001_exercise_solutions_api.py` |

---

## Quick Run & Verification Commands

Run all commands from inside `094_FastAPI/`:

### Windows (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_ASGI_and_Installation\examples\001_hello_fastapi_and_openapi.py
cmd /c py -3.12 -m unittest discover -s tests -v
cmd /c py -3.12 -m pytest 015_Capstone_Project_Task_Management_API\project\tests -v
```

### Linux / macOS

```bash
python3 001_Introduction_ASGI_and_Installation/examples/001_hello_fastapi_and_openapi.py
python3 -m unittest discover -s tests -v
python3 -m pytest 015_Capstone_Project_Task_Management_API/project/tests -v
```

See [RUNNING_English.md](RUNNING_English.md) for installation instructions (`uv`, `pip`, `fastapi[standard]`) and running interactive Swagger UI servers, and [VALIDATION_English.md](VALIDATION_English.md) for the verified execution log.
