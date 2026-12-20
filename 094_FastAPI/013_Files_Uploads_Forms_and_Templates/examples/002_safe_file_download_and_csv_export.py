"""Chapter 013 - Example 002: Safe File Downloads (FileResponse) and Streaming CSV Export.

Demonstrates:
1. Serving downloadable artifacts via `FileResponse` while blocking path
   traversal attempts (`../`, absolute paths, encoded separators) using
   strict `Path.resolve().is_relative_to(base_dir)` checks.
2. Generating arbitrarily large CSV exports on the fly via `StreamingResponse`
   with `Content-Disposition: attachment; filename=...` and constant memory usage.
"""

from __future__ import annotations

import csv
import io
import tempfile
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.testclient import TestClient

SAMPLE_ORDERS = [
    {"order_id": 1001, "customer": "Alice", "total_usd": "149.99", "status": "paid"},
    {"order_id": 1002, "customer": "Bob", "total_usd": "89.50", "status": "shipped"},
    {"order_id": 1003, "customer": "Charlie", "total_usd": "320.00", "status": "paid"},
]


def resolve_safe_path(base_dir: Path, requested_path: str) -> Path:
    """Resolve a user-supplied relative path safely inside `base_dir`."""
    if not requested_path or "\x00" in requested_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )

    root = base_dir.resolve()
    candidate = (root / requested_path).resolve()

    if not candidate.is_relative_to(root) or candidate == root:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Path traversal attempt blocked.",
        )
    if not candidate.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested file was not found.",
        )
    return candidate


def iter_orders_csv() -> Iterator[str]:
    """Yield CSV lines incrementally without buffering the full export in memory."""
    buffer = io.StringIO()
    fieldnames = ["order_id", "customer", "total_usd", "status"]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)

    writer.writeheader()
    yield buffer.getvalue()
    buffer.seek(0)
    buffer.truncate(0)

    for order in SAMPLE_ORDERS:
        writer.writerow(order)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)


def create_download_app(downloads_dir: Path) -> FastAPI:
    """Create a FastAPI app serving safe file downloads and streaming CSV exports."""
    base_dir = downloads_dir.resolve()
    base_dir.mkdir(parents=True, exist_ok=True)

    application = FastAPI(title="Safe Downloads & CSV Export API", version="1.0.0")
    application.state.downloads_dir = base_dir

    @application.get("/api/v1/files/{file_path:path}")
    def download_file(file_path: str) -> FileResponse:
        """Serve an existing file inside the downloads sandbox as an attachment."""
        safe_path = resolve_safe_path(application.state.downloads_dir, file_path)
        return FileResponse(
            path=safe_path,
            filename=safe_path.name,
            media_type="application/octet-stream",
        )

    @application.get("/api/v1/exports/orders.csv")
    def export_orders_csv() -> StreamingResponse:
        """Stream orders as a downloadable CSV report."""
        return StreamingResponse(
            iter_orders_csv(),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="orders_report.csv"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    return application


_DEFAULT_TEMP_DIR = tempfile.TemporaryDirectory(prefix="fastapi_ch013_downloads_")
app = create_download_app(Path(_DEFAULT_TEMP_DIR.name))


def run_self_test() -> None:
    """Verify safe FileResponse download, traversal rejection, and streaming CSV."""
    with tempfile.TemporaryDirectory(prefix="fastapi_ch013_dl_test_") as outer_dir:
        outer = Path(outer_dir)
        secret_file = outer / "secret.txt"
        secret_file.write_text("TOP_SECRET_CREDENTIALS", encoding="utf-8")

        public_root = outer / "public"
        public_root.mkdir()
        (public_root / "reports").mkdir()
        report_file = public_root / "reports" / "q4_summary.txt"
        report_file.write_text("Quarter 4 Revenue: $1.2M\n", encoding="utf-8")

        test_app = create_download_app(public_root)
        with TestClient(test_app) as client:
            # 1. Valid nested download
            ok = client.get("/api/v1/files/reports/q4_summary.txt")
            assert ok.status_code == 200, ok.text
            assert "Quarter 4 Revenue" in ok.text
            assert 'filename="q4_summary.txt"' in ok.headers.get("content-disposition", "")

            # 2. Path traversal via URL-encoded ../ -> blocked with 403
            traversal = client.get("/api/v1/files/..%2Fsecret.txt")
            assert traversal.status_code == 403, f"Expected 403, got {traversal.status_code}"
            assert "TOP_SECRET_CREDENTIALS" not in traversal.text

            # 3. Missing file -> 404
            missing = client.get("/api/v1/files/reports/does_not_exist.txt")
            assert missing.status_code == 404

            # 4. Streaming CSV export
            csv_res = client.get("/api/v1/exports/orders.csv")
            assert csv_res.status_code == 200, csv_res.text
            assert csv_res.headers["content-type"].startswith("text/csv")
            assert 'attachment; filename="orders_report.csv"' == csv_res.headers["content-disposition"]
            rows = list(csv.DictReader(io.StringIO(csv_res.text)))
            assert len(rows) == 3
            assert rows[0]["customer"] == "Alice"
            assert rows[2]["total_usd"] == "320.00"

    _DEFAULT_TEMP_DIR.cleanup()
    print("[PASS] 002_safe_file_download_and_csv_export verified FileResponse, traversal block, and CSV stream.")


if __name__ == "__main__":
    run_self_test()
