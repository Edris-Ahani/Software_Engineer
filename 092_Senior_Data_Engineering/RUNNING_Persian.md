<div dir="rtl">

# راهنمای نصب، اجرا و اعتبارسنجی

[English](RUNNING_English.md) · [فهرست دوره](README_Persian.md) · [مثال‌های عملی](examples/README_Persian.md) · [آزمایشگاه داکر](lab/README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این راهنما مراحل نصب ابزارهای لازم روی Windows، Linux و macOS، اجرای مثال‌های Python بدون وابستگی بیرونی همراه با تست‌های خودکار، و راه‌اندازی آزمایشگاه محلی استریمینگ با Docker Compose را پوشش می‌دهد.

---

## ۱. پیش‌نیازها و مراجع رسمی نصب

### Python 3.10+ (الزامی برای مثال‌های اصلی و تست‌ها)

- **Windows:** از [python.org/downloads/windows](https://www.python.org/downloads/windows/) نصب کنید (گزینهٔ Add python.exe to PATH را فعال کنید) یا دستور `cmd /c winget install Python.Python.3.12` را اجرا کنید.
- **Ubuntu / Debian Linux:** دستور `sudo apt update && sudo apt install -y python3 python3-venv python3-pip` را اجرا کنید.
- **macOS:** با Homebrew دستور `brew install python@3.12` یا از [python.org](https://www.python.org/downloads/macos/) نصب کنید.
- **تأیید نصب:** `cmd /c python --version` (ویندوز) یا `python3 --version` (لینوکس/مک).

### Docker و Docker Compose v2 (اختیاری — فقط برای پوشهٔ `lab/`)

- **Windows و macOS:** [Docker Desktop](https://docs.docker.com/get-docker/) را نصب کنید. در ویندوز بک‌اند WSL 2 را فعال کرده و حداقل ۴ تا ۶ گیگابایت RAM برای اجرای هم‌زمان Redpanda، ClickHouse، Flink، PostgreSQL، Prometheus و Grafana اختصاص دهید.
- **Ubuntu / Debian Linux:** طبق [مستندات رسمی Docker Engine](https://docs.docker.com/engine/install/ubuntu/) به همراه `docker-compose-plugin` نصب کنید.
- **تأیید نصب:** `cmd /c docker --version` و `cmd /c docker compose version`.

### ابزارهای CLI اختیاری (برای تمرین عمیق‌تر)

- **ابزار `rpk` برای Redpanda:** [مستندات نصب `rpk`](https://docs.redpanda.com/current/get-started/rpk-install/) (همچنین داخل کانتینر `sde-redpanda` با `docker exec sde-redpanda rpk ...` آماده است).
- **کلاینت ClickHouse:** [مستندات نصب ClickHouse](https://clickhouse.com/docs/en/install) (همچنین از طریق `docker exec -it sde-clickhouse clickhouse-client` در دسترس است).
- **ابزارهای `kubectl` و `kind` (برای تمرین محلی Kubernetes):** [مستندات kubectl](https://kubernetes.io/docs/tasks/tools/) و [مستندات kind](https://kind.sigs.k8s.io/docs/user/quick-start/).

---

## ۲. اجرای مثال‌های بدون وابستگی و تست‌های واحد

مسیر کاری (Working Directory): `092_Senior_Data_Engineering/`

### ویندوز (`cmd /c`)

```bat
cmd /c python examples\001_etl_pipeline_and_data_quality.py
cmd /c python examples\002_analytical_sql_sqlite_lab.py
cmd /c python examples\003_partitioned_event_stream_sim.py
cmd /c python examples\004_flink_style_stream_processor.py
cmd /c python examples\005_columnar_olap_vs_row_oltp.py
cmd /c python examples\006_schema_evolution_and_binary_encoding.py
cmd /c python examples\007_prometheus_metrics_and_lag_monitor.py
cmd /c python -m unittest discover -s tests -v
```

### لینوکس / مک

```bash
python3 examples/001_etl_pipeline_and_data_quality.py
python3 examples/002_analytical_sql_sqlite_lab.py
python3 examples/003_partitioned_event_stream_sim.py
python3 examples/004_flink_style_stream_processor.py
python3 examples/005_columnar_olap_vs_row_oltp.py
python3 examples/006_schema_evolution_and_binary_encoding.py
python3 examples/007_prometheus_metrics_and_lag_monitor.py
python3 -m unittest discover -s tests -v
```

---

## ۳. اجرای آزمایشگاه محلی استریمینگ با Docker Compose

مسیر کاری: `092_Senior_Data_Engineering/lab/`

```bat
cmd /c docker compose config -q
cmd /c docker compose up -d
cmd /c docker exec sde-redpanda rpk topic create telemetry.raw -p 3 -r 1
cmd /c docker exec sde-redpanda rpk topic create telemetry.agg.1m -p 3 -r 1
```

سپس از پوشهٔ `092_Senior_Data_Engineering/`:

```bat
cmd /c python lab\scripts\001_produce_telemetry.py --count 100
cmd /c python lab\scripts\002_verify_pipeline.py
```

محیط مجازی اختیاری برای کتابخانه‌های کلاینت Kafka (کاملاً جدا از مثال‌های اصلی):

```bat
cmd /c python -m venv .venv_lab
cmd /c .venv_lab\Scripts\pip install -r lab\scripts\requirements.txt
```

برای توقف و پاک‌سازی کامل کانتینرها و Volumeها:

```bat
cmd /c docker compose -f lab\docker-compose.yml down -v
```

---

## ۴. رفع خطاهای رایج راه‌اندازی

- **تداخل پورت روی `3000`، `8123`، `9090` یا `19092`:** سرویس‌های محلی استفاده‌کننده از آن پورت را متوقف کنید یا پورت میزبان را در `lab/docker-compose.yml` تغییر دهید.
- **اجرا نبودن سرویس Docker:** پیش از `docker compose up -d` مطمئن شوید Docker Desktop (در ویندوز/مک) یا `sudo systemctl start docker` (در لینوکس) فعال است.
- **دیده نشدن فوری رکوردها در ClickHouse:** مطمئن شوید Topic با نام `telemetry.raw` پیش از تولید رویداد ساخته شده است و ۳ تا ۵ ثانیه برای چرخهٔ خواندن مصرف‌کننده صبر کنید.

</div>
