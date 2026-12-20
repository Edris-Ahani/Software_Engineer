# Chapter 013: Files, Uploads, Forms, and Templates

[Persian](./013_Files_Uploads_Forms_and_Templates_Persian.md) | [Course Home](../README_English.md) | [Previous: Ch 012 - Testing, Configuration & Observability](../012_Testing_Configuration_and_Observability/012_Testing_Configuration_and_Observability_English.md) | [Next: Ch 014 - Performance, Caching & Production Deployment](../014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Understand how FastAPI handles HTML forms (`Form`) and multipart uploads (`File` vs. `UploadFile`) and why `python-multipart` is required for them.
2. Build memory-safe streaming binary uploads using `Request.stream()` that enforce hard byte limits (`413 Payload Too Large`) without exhausting RAM.
3. Defend against upload vulnerabilities: MIME spoofing (using magic-byte signatures), path traversal (`../`), partial file leaks, and filename collisions.
4. Serve downloadable files safely using `FileResponse` and generate constant-memory CSV exports with `StreamingResponse` and `Content-Disposition: attachment`.
5. Mount `StaticFiles` and render server-side HTML pages with `Jinja2Templates` (including modern HTMX workflows).

---

## 1. HTML Forms and Multipart Uploads (`Form`, `File`, `UploadFile`)

Whenever a browser submits an `<input type="file">` or a standard HTML `<form method="POST">`, the request uses `application/x-www-form-urlencoded` or `multipart/form-data` instead of JSON.

To parse those encodings, FastAPI requires the optional dependency `python-multipart`:

```powershell
cmd /c py -3.12 -m pip install python-multipart
```

> **Note:** In this chapter's runnable local examples (`examples/001_*.py` and `examples/002_*.py`), we intentionally avoid requiring `python-multipart` by using raw ASGI streaming (`request.stream()`), `FileResponse`, and `StreamingResponse`—patterns that are also preferred in high-throughput API gateways and object upload services.

### 1.1 `File(bytes)` vs. `UploadFile`

| Feature | `file: bytes = File(...)` | `file: UploadFile = File(...)` |
| :--- | :--- | :--- |
| **Memory behavior** | Loads entire file into RAM immediately | Uses `SpooledTemporaryFile` (RAM up to ~1 MB, then spills to disk) |
| **Metadata** | Raw bytes only | Provides `.filename`, `.content_type`, `.size`, `.headers` |
| **Async API** | N/A | `await file.read(chunk_size)`, `await file.seek(0)`, `await file.close()` |
| **Best suited for** | Tiny payloads (e.g., < 64 KB avatars/keys) | General multipart file uploads |

```python
# Requires: pip install python-multipart
from typing import Annotated
from fastapi import FastAPI, File, Form, UploadFile

app = FastAPI()


@app.post("/api/v1/documents")
async def upload_document(
    title: Annotated[str, Form(min_length=2, max_length=120)],
    document: Annotated[UploadFile, File(...)],
) -> dict[str, str | int]:
    total = 0
    while chunk := await document.read(64 * 1024):
        total += len(chunk)
    await document.close()
    return {
        "title": title,
        "original_filename": document.filename or "unknown",
        "size_bytes": total,
    }
```

> **Rule:** You cannot combine `Form(...)` fields and a JSON `BaseModel` body parameter in the same endpoint, because HTTP requests have only one `Content-Type` header. If you need structured JSON alongside a file in multipart mode, either pass JSON in a string form field and validate it with `Model.model_validate_json(raw)` or use a two-step upload (metadata POST -> binary PUT/POST or S3 presigned URL).

---

## 2. Production-Safe Streaming Binary Uploads (`Request.stream()`)

Even `UploadFile` buffers incoming multipart data onto your server's temporary directory *before* your route handler executes—meaning an attacker can fill your disk if your reverse proxy does not cap `client_max_body_size`.

For raw binary upload endpoints (`Content-Type: application/octet-stream`), `request.stream()` lets your FastAPI handler read chunks directly from the ASGI receive channel and **abort immediately** the moment a byte quota is exceeded:

```python
total_bytes = 0
async for chunk in request.stream():
    total_bytes += len(chunk)
    if total_bytes > max_upload_bytes:
        raise HTTPException(status_code=413, detail="Payload too large")
```

### 2.1 Four Mandatory Security Controls for Every File Upload

1. **Enforce strict size limits at both proxy and app layers:** Configure Nginx (`client_max_body_size 10m;`) *and* check cumulative bytes inside your streaming loop (`413 Payload Too Large`).
2. **Never trust `Content-Type` or file extensions:** Attackers trivially rename `shell.php` or an ELF binary to `photo.png` with `Content-Type: image/png`. Inspect **magic bytes** (e.g., PNG starts with `\x89PNG\r\n\x1a\n`, PDF with `%PDF-`, JPEG with `\xff\xd8\xff`) or use `python-magic` / Pillow verification.
3. **Never use client-supplied filenames for storage paths:** A filename like `../../etc/cron.d/pwn` can escape your upload folder or overwrite existing files. Always generate a server-side `uuid4().hex` filename with a allowlisted extension, and store the original display name only as database metadata.
4. **Write atomically and clean up on error:** Stream into a temporary `.part_<uuid>` file, and only `temp_path.replace(final_path)` after every check passes. Delete the `.part_` file inside an `except` block so aborted or oversized uploads never leak disk space.

> **Scaling Tip for Large Files (> 50 MB):** In cloud production systems (AWS S3, GCS, Azure Blob), do not proxy multi-gigabyte uploads through Python workers at all. Have FastAPI authenticate the user, validate metadata, and return a short-lived **Presigned Upload URL** so the client uploads directly to object storage.

---

## 3. Safe File Downloads and Constant-Memory CSV Exports

### 3.1 Preventing Path Traversal in `FileResponse`

`FileResponse` streams files efficiently from disk using asynchronous chunks and automatically sets `Content-Length`, `Last-Modified`, and `ETag` headers. However, accepting a `{file_path:path}` parameter carelessly creates a classic **Path Traversal** vulnerability (`GET /files/..%2F..%2F.env`).

Always resolve both the sandbox root and the requested path, then verify containment with `Path.is_relative_to()` (Python 3.9+):

```python
root = base_dir.resolve()
candidate = (root / requested_path).resolve()

if not candidate.is_relative_to(root) or candidate == root:
    raise HTTPException(status_code=403, detail="Path traversal attempt blocked.")
```

### 3.2 Streaming Large Reports (`StreamingResponse`)

Never build a 500,000-row CSV string in memory (`"\n".join(rows)`). Instead, write one row at a time into a reusable `io.StringIO()` buffer, yield the line, truncate the buffer, and wrap the generator in `StreamingResponse`:

- Set `media_type="text/csv; charset=utf-8"`.
- Set `Content-Disposition: attachment; filename="orders_report.csv"` so browsers trigger a download dialog instead of rendering raw text.
- Set `X-Content-Type-Options: nosniff` so browsers do not MIME-sniff downloaded files as executable HTML/JavaScript.

---

## 4. Static Files and Server-Side Templates (`Jinja2Templates`)

Although FastAPI is famous for JSON APIs, Starlette also ships first-class support for static assets and HTML rendering—popular for internal admin dashboards, email previews, and **FastAPI + HTMX** apps.

### 4.1 Mounting Static Assets

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
```

> **Production Note:** In high-traffic deployments, let Nginx, Cloudflare, or a CDN serve `/static` directly rather than routing static CSS/JS/images through Python workers.

### 4.2 Rendering HTML with `Jinja2Templates`

Install Jinja2 (`pip install jinja2`), place templates in a `templates/` folder, and return `TemplateResponse`:

```python
# Requires: pip install jinja2
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

app = FastAPI()
templates = Jinja2Templates(directory="templates")


@app.get("/dashboard", response_class=HTMLResponse)
def render_dashboard(request: Request) -> HTMLResponse:
    # Starlette/FastAPI modern signature: request first, then template name and context
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"title": "Operations Dashboard", "active_jobs": 12},
    )
```

Jinja2 automatically HTML-escapes variables (`{{ user_input }}`) to protect against Cross-Site Scripting (XSS). Never apply the `| safe` filter to untrusted user input.

---

## 5. Runnable Examples

Run both examples from the repository root (`c:\Users\Edris\MyProjects\Software_Engineer`). Each script uses `tempfile.TemporaryDirectory` and cleans up after itself automatically.

### Example 001: Secure Streaming Binary Upload with Limits & Magic-Byte Validation

- **File:** [`examples/001_streaming_binary_upload_with_limits.py`](./examples/001_streaming_binary_upload_with_limits.py)
- **Purpose:** Streams uploads via `request.stream()`, enforces `max_upload_bytes` (`413`), inspects PNG magic bytes and UTF-8 validity (`415` on spoofed ELF binaries), neutralizes hostile `../../etc/passwd.png` filename headers via UUID names, and cleans up `.part_` temporary files on error.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\013_Files_Uploads_Forms_and_Templates\examples\001_streaming_binary_upload_with_limits.py
  ```
- **Expected Output:**
  ```text
  [PASS] 001_streaming_binary_upload_with_limits verified 201, 415, 413, and path safety.
  ```
- **Limitations:** Uses raw binary streaming rather than `multipart/form-data` so it executes with zero extra dependencies beyond FastAPI/Starlette.

### Example 002: Safe `FileResponse` Download and Streaming CSV Export

- **File:** [`examples/002_safe_file_download_and_csv_export.py`](./examples/002_safe_file_download_and_csv_export.py)
- **Purpose:** Serves files from an isolated directory via `FileResponse`, blocks URL-encoded path traversal (`..%2Fsecret.txt` -> `403`), returns `404` for missing files, and streams a downloadable CSV via `StreamingResponse` with `Content-Disposition: attachment`.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\013_Files_Uploads_Forms_and_Templates\examples\002_safe_file_download_and_csv_export.py
  ```
- **Expected Output:**
  ```text
  [PASS] 002_safe_file_download_and_csv_export verified FileResponse, traversal block, and CSV stream.
  ```
- **Limitations:** Exports an in-memory list of sample orders; in production, stream rows from a server-side database cursor (`yield_per(1000)` in SQLAlchemy).

---

## 6. Common Mistakes and Pitfalls

1. **Reading `await file.read()` with no size argument on untrusted uploads:** A single 2 GB upload immediately triggers an Out-Of-Memory (OOM) kill on your container. Always read in bounded chunks (e.g., `64 KiB`) and track cumulative bytes.
2. **Trusting `file.content_type` or `Path(file.filename).suffix`:** Both are attacker-controlled HTTP metadata. Always inspect actual file bytes.
3. **Using `str.startswith()` for path traversal checks:** Checking `str(candidate).startswith(str(root))` is buggy! If `root` is `/var/uploads`, then `/var/uploads_secret/key.txt` passes `startswith`! Always use `Path.resolve().is_relative_to(root)`.
4. **Forgetting to sanitize CSV cells against CSV Formula Injection:** If a user sets their name to `=CMD|' /C calc'!A0` and an admin opens the exported CSV in Excel, Excel may execute a formula. Prefix untrusted cells starting with `=`, `+`, `-`, or `@` with a single quote (`'`) when exporting for spreadsheet users.
5. **Serving user-uploaded HTML/SVG inline on your main API domain:** An uploaded `.svg` containing `<script>` executes in your domain's origin (Stored XSS) if served inline! Serve user uploads from a separate sandbox domain or force `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.

---

## 7. Practice Exercises

1. **Add JPEG & PDF Signatures:** Extend `detect_allowed_file_type` in Example 001 to accept JPEG (`\xff\xd8\xff`) and PDF (`%PDF-`) magic bytes with corresponding `.jpg` and `.pdf` extensions.
2. **SHA-256 Deduplication:** Modify Example 001 to check whether a file with the same `sha256` digest was already uploaded; if so, delete the temporary file and return `200 OK` with the existing `stored_filename`.
3. **CSV Formula Sanitizer:** Add a `sanitize_csv_cell(value: str) -> str` helper to Example 002 that neutralizes leading `=`, `+`, `-`, `@`, `\t`, and `\r` characters, and add an assertion testing it in `run_self_test()`.
4. **Multipart Metadata + File Endpoint (Conceptual / Optional `python-multipart`):** Design an endpoint accepting `metadata_json: Annotated[str, Form()]` and `attachment: UploadFile`, parsing `metadata_json` into a strict Pydantic model and returning `422` on invalid JSON.

---

[Next Chapter: 014 - Performance, Caching, and Production Deployment ->](../014_Performance_Caching_and_Production_Deployment/014_Performance_Caching_and_Production_Deployment_English.md)
