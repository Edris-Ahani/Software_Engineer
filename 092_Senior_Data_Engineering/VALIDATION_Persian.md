<div dir="rtl">

# گزارش اعتبارسنجی و بررسی‌های انجام‌شده

[English](VALIDATION_English.md) · [فهرست دوره](README_Persian.md) · [راهنمای اجرا](RUNNING_Persian.md)

این گزارش به‌صورت شفاف مشخص می‌کند کدام دستورات روی این سیستم اجرا و تأیید شده‌اند و کدام بررسی‌ها به‌دلیل نیاز به دریافت ایمیج‌های حجیم یا حساب ابری اجرا نشده‌اند.

---

## ۱. محیط آزمایش

- **سیستم‌عامل:** Windows (اجرا با `cmd /c`)
- **Python:** نسخهٔ `Python 3.10.0`
- **Docker:** نسخهٔ `Docker version 28.4.0, build d8eb465`

---

## ۲. دستورات اجراشده و تأییدشده

تمام دستورات زیر از مسیر `092_Senior_Data_Engineering/` (یا `092_Senior_Data_Engineering/lab/` برای Docker Compose) اجرا شدند:

| بررسی | دستور دقیق اجراشده | نتیجه |
| :--- | :--- | :--- |
| مجموعه تست‌های واحد (۷ تست) | `cmd /c python -m unittest discover -s tests -v` | **موفق** — `Ran 7 tests in 0.622s — OK` |
| مثال 001 (ETL و کیفیت داده) | `cmd /c python examples\001_etl_pipeline_and_data_quality.py` | **موفق** — ۱۴ سطر خوانده‌شده، ۱۰ معتبر یکتا، ۱ تکراری، ۳ قرنطینه‌شده، `Reconciled: True` |
| مثال 002 (آزمایشگاه SQL تحلیلی) | `cmd /c python examples\002_analytical_sql_sqlite_lab.py` | **موفق** — حذف تکرار، میانگین متحرک ۳ روزه، ۳ سشن، بررسی SCD2 و استفاده از ایندکس `idx_click_user_ts` |
| مثال 003 (شبیه‌ساز استریم پارتیشن‌بندی‌شده) | `cmd /c python examples\003_partitioned_event_stream_sim.py` | **موفق** — کاهش چولگی با Salting، `Lag after full drain: 0`، ۱۰۰ اعمال‌شده و ۱۰۰ تکراری ردشده |
| مثال 004 (پردازشگر جریانی به سبک Flink) | `cmd /c python examples\004_flink_style_stream_processor.py` | **موفق** — ۴ پنجرهٔ بسته‌شده، ۱ دادهٔ دیررس در Side Output و `Checkpoint recovery verified: True` |
| مثال 005 (OLAP ستونی در برابر ردیفی) | `cmd /c python examples\005_columnar_olap_vs_row_oltp.py` | **موفق** — نسبت فشرده‌سازی ۴۸.۵۷ برابر نسبت به JSON و هرس به ۲ از ۷ گرانول |
| مثال 006 (تکامل اسکیما و فرمت باینری) | `cmd /c python examples\006_schema_evolution_and_binary_encoding.py` | **موفق** — سازگاری v1 به v2، رد شدن v2 به v3 و کاهش ۸۵.۴۷٪ حجم پیام |
| مثال 007 (متریک Prometheus و هشدارها) | `cmd /c python examples\007_prometheus_metrics_and_lag_monitor.py` | **موفق** — خروجی استاندارد پرومتئوس + فعال‌شدن ۳ هشدار مورد انتظار SLO |
| اعتبارسنجی سینتکس Docker Compose | `cmd /c docker compose -f lab\docker-compose.yml config -q` | **موفق** — کد خروج ۰ (`DOCKER_COMPOSE_CONFIG_OK`) |
| ممیزی خودکار مستندات و ساختار مخزن | بررسی خودکار تمام ۵۵ فایل Markdown و ۱۸ فایل کد/پیکربندی | **موفق** — ۰ جفت دوزبانهٔ ناقص، ۰ فایل فارسی بدون `<div dir="rtl">`، ۰ نویسهٔ فارسی در کد/بلوک کد و ۰ لینک نسبی شکسته |

---

## ۳. بررسی‌هایی که به‌صورت محلی اجرا نشدند

موارد زیر نیازمند دانلود چند گیگابایت ایمیج Docker یا دسترسی به حساب ابری هستند و در طول اعتبارسنجی خودکار **اجرا نشدند**:

- **اجرای زندهٔ کانتینرهای `lab/` با `docker compose up -d`:** برای جلوگیری از دانلود خودکار ایمیج‌های سنگین و اجرای سرویس‌های ماندگار در پس‌زمینه، کانتینرهای Redpanda، ClickHouse، PostgreSQL، Flink، Prometheus و Grafana به‌صورت زنده بالا آورده نشدند (و به‌تبع آن اسکریپت‌های `001_produce_telemetry.py` و `002_verify_pipeline.py` به کانتینر زنده متصل نشدند). ساختار فایل `docker-compose.yml` با دستور `docker compose config -q` تأیید شده است.
- **سرویس‌های ابری (AWS / Azure) و کلاستر Kubernetes زنده:** الگوهای معماری و مانیفست‌های YAML در فصل‌های 016 و 018 به‌عنوان مرجع تولیدی ارائه شده‌اند و روی کلاستر زنده مستقر نشده‌اند.

</div>
