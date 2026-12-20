"""Chapter 013 - Example 001: Secure Streaming Binary Upload with Size & Magic-Byte Guards.

Demonstrates production-safe file uploads without buffering the entire payload
into RAM up front:
- Streams chunks directly from `request.stream()`
- Enforces `MAX_UPLOAD_BYTES` immediately and aborts with HTTP 413
- Validates real file signatures (magic bytes for PNG or valid UTF-8 plain text)
- Ignores client-supplied directory components and stores files under UUID names
  inside an isolated upload directory to prevent path traversal attacks.
"""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request, status
from fastapi.testclient import TestClient
from pydantic import BaseModel

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DEFAULT_MAX_UPLOAD_BYTES = 16 * 1024  # 16 KiB limit for demonstration


class UploadReceipt(BaseModel):
    """Metadata returned after a validated upload is safely persisted."""

    stored_filename: str
    detected_type: str
    size_bytes: int
    sha256: str


def detect_allowed_file_type(header_bytes: bytes) -> str:
    """Inspect magic bytes / encoding instead of trusting client Content-Type."""
    if header_bytes.startswith(PNG_SIGNATURE):
        return "image/png"
    if b"\x00" not in header_bytes:
        try:
            header_bytes.decode("utf-8")
            return "text/plain"
        except UnicodeDecodeError:
            pass
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Unsupported file signature. Only PNG images and UTF-8 text files are allowed.",
    )


def create_upload_app(
    storage_dir: Path,
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
) -> FastAPI:
    """Create a FastAPI application configured with an isolated upload root."""
    storage_root = storage_dir.resolve()
    storage_root.mkdir(parents=True, exist_ok=True)

    application = FastAPI(title="Secure Streaming Upload API", version="1.0.0")
    application.state.storage_root = storage_root
    application.state.max_upload_bytes = max_upload_bytes

    @application.post(
        "/api/v1/uploads/raw",
        response_model=UploadReceipt,
        status_code=status.HTTP_201_CREATED,
    )
    async def upload_binary_stream(
        request: Request,
        x_original_filename: str = Header(default="upload.bin"),
    ) -> UploadReceipt:
        """Stream an incoming file safely to disk with strict size and type checks."""
        _ = x_original_filename  # Never trust client filename for storage paths.
        limit = request.app.state.max_upload_bytes
        root: Path = request.app.state.storage_root

        temp_target = root / f".part_{uuid4().hex}"
        hasher = hashlib.sha256()
        total_bytes = 0
        header_sample = bytearray()

        try:
            with temp_target.open("wb") as file_handle:
                async for chunk in request.stream():
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > limit:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=f"Upload exceeds maximum allowed size of {limit} bytes.",
                        )
                    if len(header_sample) < 64:
                        needed = 64 - len(header_sample)
                        header_sample.extend(chunk[:needed])
                    hasher.update(chunk)
                    file_handle.write(chunk)

            if total_bytes == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded payload is empty.",
                )

            detected_type = detect_allowed_file_type(bytes(header_sample))
            extension = ".png" if detected_type == "image/png" else ".txt"
            safe_filename = f"{uuid4().hex}{extension}"
            final_path = (root / safe_filename).resolve()

            # Defense-in-depth verification that destination stays inside root.
            if not final_path.is_relative_to(root):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Resolved storage path escapes upload root.",
                )

            temp_target.replace(final_path)
            return UploadReceipt(
                stored_filename=safe_filename,
                detected_type=detected_type,
                size_bytes=total_bytes,
                sha256=hasher.hexdigest(),
            )
        except Exception:
            if temp_target.exists():
                temp_target.unlink()
            raise

    return application


_DEFAULT_TEMP_DIR = tempfile.TemporaryDirectory(prefix="fastapi_ch013_uploads_")
app = create_upload_app(Path(_DEFAULT_TEMP_DIR.name))


def run_self_test() -> None:
    """Verify valid PNG/text uploads, path-traversal neutralization, 415, and 413 limits."""
    with tempfile.TemporaryDirectory(prefix="fastapi_ch013_test_") as tmp_dir:
        storage_root = Path(tmp_dir)
        test_app = create_upload_app(storage_dir=storage_root, max_upload_bytes=1024)

        with TestClient(test_app) as client:
            # 1. Valid PNG magic bytes with hostile traversal filename header
            png_payload = PNG_SIGNATURE + b"\x00\x00\x00\rIHDRfake-png-body"
            res_png = client.post(
                "/api/v1/uploads/raw",
                content=png_payload,
                headers={
                    "Content-Type": "application/octet-stream",
                    "X-Original-Filename": "../../etc/passwd.png",
                },
            )
            assert res_png.status_code == 201, res_png.text
            body_png = res_png.json()
            assert body_png["detected_type"] == "image/png"
            assert body_png["stored_filename"].endswith(".png")
            assert ".." not in body_png["stored_filename"]
            assert (storage_root / body_png["stored_filename"]).is_file()

            # 2. Valid UTF-8 text file
            res_txt = client.post(
                "/api/v1/uploads/raw",
                content=b"release_notes=ready\nversion=2.0\n",
                headers={"Content-Type": "text/plain"},
            )
            assert res_txt.status_code == 201, res_txt.text
            assert res_txt.json()["detected_type"] == "text/plain"

            # 3. Disallowed binary executable signature -> 415
            res_bad_type = client.post(
                "/api/v1/uploads/raw",
                content=b"\x7fELF\x02\x01\x01\x00binary-executable",
                headers={"Content-Type": "image/png"},  # Spoofed header ignored
            )
            assert res_bad_type.status_code == 415, res_bad_type.text

            # 4. Oversized payload -> 413 and no partial files left behind
            res_too_large = client.post(
                "/api/v1/uploads/raw",
                content=b"A" * 2048,
                headers={"Content-Type": "text/plain"},
            )
            assert res_too_large.status_code == 413, res_too_large.text

            leftover_parts = list(storage_root.glob(".part_*"))
            assert leftover_parts == [], f"Partial upload files leaked: {leftover_parts}"

    _DEFAULT_TEMP_DIR.cleanup()
    print("[PASS] 001_streaming_binary_upload_with_limits verified 201, 415, 413, and path safety.")


if __name__ == "__main__":
    run_self_test()
