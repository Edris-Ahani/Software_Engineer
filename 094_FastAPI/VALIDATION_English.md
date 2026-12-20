# Validation and Verification Report (`094_FastAPI`)

[Persian](VALIDATION_Persian.md) · [Handbook Index](README_English.md) · [Execution Guide](RUNNING_English.md)

This report records the exact commands executed on this machine, their verified outcomes, and checks intentionally skipped locally.

---

## 1. Environment Verified

- **OS:** Windows (`cmd /c` execution)
- **Python Runtime:** `Python 3.12.4` (`py -3.12`)
- **Verified Installed Packages:** `fastapi 0.115.12`, `pydantic 2.11.3`, `starlette 0.46.2`, `uvicorn 0.34.1`, `httpx 0.28.1`, `SQLAlchemy 2.0.40`, `PyJWT 2.10.1`, `bcrypt 4.3.0`, `websockets 15.0.1`, `anyio 4.9.0`, `pytest 8.3.5`

---

## 2. Commands Executed and Verified

All commands below were executed from `094_FastAPI/`:

| Check | Exact Command Executed | Result |
| :--- | :--- | :--- |
| Full Chapter Example Suite (16 chapters, 40 runnable FastAPI examples) | `cmd /c py -3.12 -m unittest discover -s tests -v` | **PASS** — `Ran 2 tests in 101.016s — OK` (all 40 subtests exited with code `0` and verified live HTTP/WebSocket/SSE/DB assertions) |
| Capstone Project End-to-End API Tests (Chapter 015) | `cmd /c py -3.12 -m pytest 015_Capstone_Project_Task_Management_API\project\tests -v` | **PASS** — `5 passed in 12.23s` (health probes, JWT/bcrypt auth, project/task CRUD & pagination, cross-user 403/404 isolation, RFC 7807 validation errors) |
| Documentation & Repository Hygiene Audit | Automated audit of all 42 Markdown files (including validation reports), 58 Python files, and 2 requirements files | **PASS** — `0` missing bilingual pairs, `0` missing `<div dir="rtl">` wrappers on Persian files, `0` Persian characters in `.py`/`.txt` files or fenced code blocks, `0` broken relative links |

---

## 3. Checks Not Executed Locally

- **Persistent `uvicorn ... --reload` server sessions:** Not started during automated validation to comply with non-blocking execution rules. All ASGI apps, routing, middlewares, lifespans, streaming responses, and WebSockets were verified directly through `TestClient` and `httpx.AsyncClient(transport=ASGITransport(app=app))`.
- **Optional third-party packages (`requirements-optional.txt`):** `pydantic-settings`, `python-multipart`, `email-validator`, `aiosqlite`, `asyncpg`, `redis`, and `jinja2` were not installed on this verification machine; they are documented in the lessons and separated cleanly from the runnable core examples.
- **Docker container builds and live PostgreSQL/Nginx deployments:** Production Dockerfiles, Alembic migration workflows, and Nginx proxy configs in Chapters 008 and 014 are provided as production reference patterns and were not deployed to a remote cluster.
