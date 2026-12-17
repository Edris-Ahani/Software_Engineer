<div dir="rtl">

# مثال‌های اجرایی Python (بدون نیاز به وابستگی بیرونی)

[English](./README_English.md) · [فهرست دوره](../README_Persian.md) · [راهنمای اجرا](../RUNNING_Persian.md)

هر هفت مثال این پوشه تنها با **کتابخانهٔ استاندارد Python 3.10+** اجرا می‌شوند تا بتوانید سازوکارهای اصلی مهندسی دادهٔ سطح ارشد را به‌صورت محلی، سریع و بدون نیاز به نصب بستهٔ اضافه یا اجرای کانتینر تمرین کنید. برای اجرای استک واقعی چندسرویسی (Redpanda + Flink + ClickHouse + PostgreSQL + Prometheus + Grafana)، به [آزمایشگاه محلی استریمینگ](../lab/README_Persian.md) مراجعه کنید.

## مسیر کاری (Working Directory)

تمام دستورات را از پوشهٔ `092_Senior_Data_Engineering/` اجرا کنید.

## فهرست مثال‌ها

| فایل | مفهوم آموزشی | ورودی | خروجی مورد انتظار |
| :--- | :--- | :--- | :--- |
| `001_etl_pipeline_and_data_quality.py` | پایپ‌لاین ETL با Generator تنبل، اعتبارسنجی، حذف تکرار، قرنطینهٔ DLQ و تطبیق آمار | `examples/data/sample_telemetry_events.jsonl` | ۱۴ سطر خوانده‌شده، ۱۰ رکورد معتبر یکتا، ۱ تکراری، ۳ قرنطینه‌شده، `Reconciled: True` |
| `002_analytical_sql_sqlite_lab.py` | حذف تکرار با `ROW_NUMBER`، میانگین متحرک ۳ روزه، سشن‌بندی با `LAG`، بعد SCD Type 2 و `EXPLAIN QUERY PLAN` | جداول درون‌حافظه‌ای SQLite | سفارش‌های بدون تکرار، میانگین متحرک، ۳ سشن استخراج‌شده، رکورد تاریخی SCD2 و استفاده از ایندکس |
| `003_partitioned_event_stream_sim.py` | لاگ پارتیشن‌بندی‌شده شبیه Kafka، چولگی کلید داغ در برابر Salting، آفست Consumer Group، Lag و Replay تکرارپذیر | ۱۰۰ رویداد مصنوعی دارای Skew | توزیع پارتیشن قبل و بعد از Salting، `Lag after full drain: 0`، ۱۰۰ اعمال‌شده و ۱۰۰ تکراری ردشده |
| `004_flink_style_stream_processor.py` | پنجره‌های Event-Time Tumbling، Watermark، خروجی جانبی داده‌های دیررس و بازیابی Checkpoint | جریان رویدادهای نامرتب | ۴ پنجرهٔ ۶۰ ثانیه‌ای بسته‌شده، ۱ رویداد دیررس در Side Output، `Checkpoint recovery verified: True` |
| `005_columnar_olap_vs_row_oltp.py` | مفاهیم ClickHouse MergeTree: خواندن ستونی، ایندکس تنک گرانول ۸۱۹۲ ردیفی و فشرده‌سازی Delta+zlib | ۵۰,۰۰۰ ردیف مرتب‌شدهٔ مصنوعی | نسبت فشرده‌سازی (بالای ۱۰ برابر نسبت به JSON) و تعداد گرانول‌های اسکن‌شده در برابر کل |
| `006_schema_evolution_and_binary_encoding.py` | قوانین سازگاری BACKWARD/FORWARD در Schema Registry و مقایسهٔ حجم JSON با فرمت باینری دارای هدر ۵ بایتی | اسکیماهای v1/v2/v3 و ۱,۰۰۰ رویداد | سازگار بودن v1 به v2، رد شدن v2 به v3 با دلیل، کاهش بیش از ۸۰٪ حجم نسبت به JSON |
| `007_prometheus_metrics_and_lag_monitor.py` | خروجی متریک Prometheus (Counter/Gauge/Histogram) و قوانین هشدار Lag، Backpressure و DLQ | اسنپ‌شات شبیه‌سازی‌شدهٔ ۳ پارتیشن | متن استاندارد `/metrics` پرومتئوس + ۳ هشدار فعال (`KafkaConsumerLagHigh`، `FlinkBackpressureSustained`، `DataQualityDLQSpike`) |

## دستورات اجرا

### در ویندوز (`cmd /c`)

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

### در لینوکس / مک

```bash
python3 examples/001_etl_pipeline_and_data_quality.py
python3 -m unittest discover -s tests -v
```

## محدودیت‌های مهم

- این اسکریپت‌ها شبیه‌سازی‌های تک‌پردازشی و آموزشی هستند تا الگوریتم‌های داخلی به‌صورت شفاف و آفلاین قابل تست باشند.
- جایگزین رپلیکیشن شبکه‌ای، تنظیمات واقعی JVM/RocksDB یا بنچمارک دیسک چندنودی نیستند؛ برای تجربهٔ سرویس‌های واقعی از آزمایشگاه Docker Compose در `../lab/` استفاده کنید.

</div>
