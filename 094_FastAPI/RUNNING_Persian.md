<div dir="rtl">

# راهنمای نصب و اجرا (`094_FastAPI`)

[نسخه انگلیسی](RUNNING_English.md) · [فهرست هندبوک](README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این راهنما نحوه نصب رسمی FastAPI روی ویندوز، لینوکس و مک، تفکیک وابستگی‌های اصلی و اختیاری، اجرای تمام مثال‌های خودآزما، اجرای سرور تعاملی Swagger UI و اجرای تست‌های پروژه جامع را توضیح می‌دهد.

---

## ۱. نصب رسمی FastAPI

منابع و مستندات رسمی:

- **مستندات رسمی FastAPI:** [https://fastapi.tiangolo.com/](https://fastapi.tiangolo.com/)
- **مستندات Pydantic v2:** [https://docs.pydantic.dev/latest/](https://docs.pydantic.dev/latest/)
- **سرور ASGI Uvicorn:** [https://www.uvicorn.org/](https://www.uvicorn.org/)
- **مستندات SQLAlchemy 2.0:** [https://docs.sqlalchemy.org/en/20/](https://docs.sqlalchemy.org/en/20/)
- **مدیر پروژه `uv`:** [https://docs.astral.sh/uv/](https://docs.astral.sh/uv/)

### روش مدرن پیشنهادی با `uv`

مستندات رسمی FastAPI استفاده از `uv` همراه با بسته `[standard]` را توصیه می‌کند:

```bash
uv init my-fastapi-app --bare
cd my-fastapi-app
uv add "fastapi[standard]"
uv run fastapi dev
```

### روش سنتی با `venv` و `pip`

#### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\activate.bat
cmd /c pip install "fastapi[standard]"
cmd /c pip install -r requirements.txt
```

#### لینوکس و مک (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "fastapi[standard]"
pip install -r requirements.txt
```

### تفکیک وابستگی‌های اصلی و اختیاری

- **[requirements.txt](requirements.txt):** وابستگی‌های اصلی که در تمام مثال‌های اجرایی و پروژه جامع استفاده شده‌اند (`fastapi`، `pydantic`، `uvicorn`، `httpx`، `sqlalchemy`، `PyJWT`، `bcrypt`، `websockets`، `pytest`، `python-dotenv`).
- **[requirements-optional.txt](requirements-optional.txt):** پکیج‌های اختیاری که در متن درس‌ها آموزش داده شده‌اند (`pydantic-settings`، `python-multipart` برای `Form`/`UploadFile`، `email-validator` برای `EmailStr`، `aiosqlite`/`asyncpg` برای دیتابیس ناهمگام، `alembic`، `orjson`، `jinja2`).

---

## ۲. اجرای مثال‌های هر فصل (حالت خودآزمای غیرمسدودکننده)

هر فایل مثال دارای یک بخش خودآزمایی با `TestClient` یا `httpx` در `if __name__ == "__main__":` است. دستورات زیر را از داخل پوشه `094_FastAPI/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_ASGI_and_Installation\examples\001_hello_fastapi_and_openapi.py
cmd /c py -3.12 008_Databases_SQLAlchemy_2_and_Migrations\examples\001_sqlalchemy2_models_and_crud_api.py
cmd /c py -3.12 009_Authentication_Authorization_and_Security\examples\002_jwt_auth_and_bcrypt_hashing.py
cmd /c py -3.12 011_WebSockets_SSE_and_Streaming\examples\001_websocket_echo_and_rooms.py
```

### لینوکس و مک (Linux / macOS)

```bash
python3 001_Introduction_ASGI_and_Installation/examples/001_hello_fastapi_and_openapi.py
python3 008_Databases_SQLAlchemy_2_and_Migrations/examples/001_sqlalchemy2_models_and_crud_api.py
python3 009_Authentication_Authorization_and_Security/examples/002_jwt_auth_and_bcrypt_hashing.py
python3 011_WebSockets_SSE_and_Streaming/examples/001_websocket_echo_and_rooms.py
```

---

## ۳. اجرای تعاملی هر مثال برای مشاهده Swagger UI

برای مشاهده `/docs` یا `/redoc` در مرورگر، سرور Uvicorn را در ترمینال خود اجرا کنید (با `Ctrl+C` متوقف می‌شود):

```bash
# Example from Chapter 001 (run inside 094_FastAPI/)
uvicorn 001_Introduction_ASGI_and_Installation.examples.001_hello_fastapi_and_openapi:app --reload

# Capstone Project (run inside 094_FastAPI/015_Capstone_Project_Task_Management_API/project/)
uvicorn app.main:app --reload --port 8000
```

سپس آدرس `http://127.0.0.1:8000/docs` (Swagger UI) یا `http://127.0.0.1:8000/redoc` (ReDoc) را باز کنید.

---

## ۴. اجرای کامل مجموعه تست‌های خودکار

از داخل پوشه `094_FastAPI/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
cmd /c py -3.12 -m pytest 015_Capstone_Project_Task_Management_API\project\tests -v
```

### لینوکس و مک (Linux / macOS)

```bash
python3 -m unittest discover -s tests -v
python3 -m pytest 015_Capstone_Project_Task_Management_API/project/tests -v
```

</div>
