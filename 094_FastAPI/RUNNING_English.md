# Installation and Execution Guide (`094_FastAPI`)

[Persian](RUNNING_Persian.md) · [Handbook Index](README_English.md) · [Validation Report](VALIDATION_English.md)

This guide covers official FastAPI installation on Windows, Linux, and macOS, dependency separation, running every self-verified example, starting interactive Swagger UI servers, and running the Capstone Project tests.

---

## 1. Official FastAPI Installation

Official documentation sources:

- **FastAPI Documentation:** [https://fastapi.tiangolo.com/](https://fastapi.tiangolo.com/)
- **Pydantic v2 Documentation:** [https://docs.pydantic.dev/latest/](https://docs.pydantic.dev/latest/)
- **Uvicorn ASGI Server:** [https://www.uvicorn.org/](https://www.uvicorn.org/)
- **SQLAlchemy 2.0:** [https://docs.sqlalchemy.org/en/20/](https://docs.sqlalchemy.org/en/20/)
- **`uv` Project Manager:** [https://docs.astral.sh/uv/](https://docs.astral.sh/uv/)

### Recommended Modern Setup with `uv`

The official FastAPI documentation recommends `uv` alongside the `[standard]` extra bundle:

```bash
uv init my-fastapi-app --bare
cd my-fastapi-app
uv add "fastapi[standard]"
uv run fastapi dev
```

### Traditional Setup with `venv` and `pip`

#### Windows (`cmd /c`)

```bat
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\activate.bat
cmd /c pip install "fastapi[standard]"
cmd /c pip install -r requirements.txt
```

#### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "fastapi[standard]"
pip install -r requirements.txt
```

### Core vs Optional Dependencies

- **[requirements.txt](requirements.txt):** Core dependencies used by every runnable example and the Capstone Project (`fastapi`, `pydantic`, `uvicorn`, `httpx`, `sqlalchemy`, `PyJWT`, `bcrypt`, `websockets`, `pytest`, `python-dotenv`).
- **[requirements-optional.txt](requirements-optional.txt):** Optional packages covered in the tutorials (`pydantic-settings`, `python-multipart` for `Form`/`UploadFile`, `email-validator` for `EmailStr`, `aiosqlite`/`asyncpg` for async DB engines, `alembic`, `orjson`, `jinja2`).

---

## 2. Running Individual Examples (Non-Blocking Self-Test Mode)

Every chapter example includes a built-in `TestClient` / `httpx` verification runner in `if __name__ == "__main__":`. Run from `094_FastAPI/`:

### Windows (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_ASGI_and_Installation\examples\001_hello_fastapi_and_openapi.py
cmd /c py -3.12 008_Databases_SQLAlchemy_2_and_Migrations\examples\001_sqlalchemy2_models_and_crud_api.py
cmd /c py -3.12 009_Authentication_Authorization_and_Security\examples\002_jwt_auth_and_bcrypt_hashing.py
cmd /c py -3.12 011_WebSockets_SSE_and_Streaming\examples\001_websocket_echo_and_rooms.py
```

### Linux / macOS

```bash
python3 001_Introduction_ASGI_and_Installation/examples/001_hello_fastapi_and_openapi.py
python3 008_Databases_SQLAlchemy_2_and_Migrations/examples/001_sqlalchemy2_models_and_crud_api.py
python3 009_Authentication_Authorization_and_Security/examples/002_jwt_auth_and_bcrypt_hashing.py
python3 011_WebSockets_SSE_and_Streaming/examples/001_websocket_echo_and_rooms.py
```

---

## 3. Running Any Example Interactively with Swagger UI

To inspect `/docs` or `/redoc` in your browser, start Uvicorn manually in your own terminal (press `Ctrl+C` to stop):

```bash
# Example from Chapter 001 (run inside 094_FastAPI/)
uvicorn 001_Introduction_ASGI_and_Installation.examples.001_hello_fastapi_and_openapi:app --reload

# Capstone Project (run inside 094_FastAPI/015_Capstone_Project_Task_Management_API/project/)
uvicorn app.main:app --reload --port 8000
```

Then open `http://127.0.0.1:8000/docs` (Swagger UI) or `http://127.0.0.1:8000/redoc` (ReDoc).

---

## 4. Running Full Automated Verification Suites

From `094_FastAPI/`:

### Windows (`cmd /c`)

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
cmd /c py -3.12 -m pytest 015_Capstone_Project_Task_Management_API\project\tests -v
```

### Linux / macOS

```bash
python3 -m unittest discover -s tests -v
python3 -m pytest 015_Capstone_Project_Task_Management_API/project/tests -v
```
