"""Example 003: StreamingResponse (chunked CSV) and FileResponse (safe file download).

Demonstrates:
- Streaming large CSV exports incrementally with StreamingResponse so memory stays O(1).
- Serving a generated local report via FileResponse with Content-Disposition attachment.
- Safely resolving paths inside an allowed directory to prevent directory traversal.
"""

import csv
import io
import tempfile
from collections.abc import Iterator
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse, StreamingResponse

app = FastAPI(title="Streaming & File Responses Demo")

REPORTS_DIR = Path(tempfile.gettempdir()) / "fastapi_ch004_reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_REPORT = REPORTS_DIR / "summary.txt"
SAMPLE_REPORT.write_text("FastAPI Quarterly Report\nStatus: Healthy\n", encoding="utf-8")


def generate_sales_csv(rows: int) -> Iterator[str]:
    """Yield CSV lines one chunk at a time without buffering the entire file in RAM."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    writer.writerow(["order_id", "region", "amount_usd"])
    yield buffer.getvalue()
    buffer.seek(0)
    buffer.truncate(0)

    regions = ("US", "EU", "APAC")
    for idx in range(1, rows + 1):
        writer.writerow([f"ORD-{idx:04d}", regions[idx % len(regions)], idx * 10])
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)


@app.get("/exports/sales.csv")
def stream_sales_csv(rows: int = 5) -> StreamingResponse:
    """Stream a dynamically generated CSV dataset using chunked transfer."""
    headers = {"Content-Disposition": 'attachment; filename="sales.csv"'}
    return StreamingResponse(
        generate_sales_csv(rows=rows),
        media_type="text/csv",
        headers=headers,
    )


@app.get("/reports/{filename}")
def download_report(filename: str) -> FileResponse:
    """Serve a report file safely from REPORTS_DIR using FileResponse."""
    base_dir = REPORTS_DIR.resolve()
    target_path = (base_dir / filename).resolve()

    if not target_path.is_relative_to(base_dir) or not target_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    return FileResponse(
        path=target_path,
        media_type="text/plain",
        filename=target_path.name,
    )


def run_self_tests() -> None:
    """Verify chunked CSV streaming, FileResponse download, and missing-file handling."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    csv_resp = client.get("/exports/sales.csv?rows=3")
    assert csv_resp.status_code == 200
    assert csv_resp.headers["content-type"].startswith("text/csv")
    assert 'filename="sales.csv"' in csv_resp.headers["content-disposition"]
    lines = [line for line in csv_resp.text.splitlines() if line]
    assert lines == [
        "order_id,region,amount_usd",
        "ORD-0001,EU,10",
        "ORD-0002,APAC,20",
        "ORD-0003,US,30",
    ]
    print("GET /exports/sales.csv?rows=3 ->", csv_resp.status_code, len(lines), "CSV lines streamed")

    file_resp = client.get("/reports/summary.txt")
    assert file_resp.status_code == 200
    assert "FastAPI Quarterly Report" in file_resp.text
    assert 'filename="summary.txt"' in file_resp.headers["content-disposition"]
    print("GET /reports/summary.txt ->", file_resp.status_code, repr(file_resp.text.strip()))

    missing_resp = client.get("/reports/does_not_exist.txt")
    assert missing_resp.status_code == 404
    print("GET /reports/does_not_exist.txt ->", missing_resp.status_code, missing_resp.json())

    print("All Chapter 004 Example 003 checks passed.")


if __name__ == "__main__":
    run_self_tests()
