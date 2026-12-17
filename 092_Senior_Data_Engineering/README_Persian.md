<div dir="rtl">

# هندبوک جامع مهندسی داده در سطح ارشد (Senior Data Engineering)

[English](README_English.md) · [انتخاب زبان](README.md) · [راهنمای نصب و اجرا](RUNNING_Persian.md) · [مثال‌های عملی](examples/README_Persian.md) · [آزمایشگاه داکر](lab/README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این مجموعهٔ مستقل و ۲۲ فصلی، یک مسیر آموزشی کامل، مرحله‌به‌مرحله و عملی برای آماده‌سازی جهت نقش **Senior Data Engineer** است؛ با تمرکز ویژه بر **طراحی پایپ‌لاین‌های ETL/ELT مقیاس‌پذیر، پردازش جریانی بلادرنگ (Apache Kafka / Redpanda و Apache Flink)، دیتابیس‌های تحلیلی پرسرعت (ClickHouse، PostgreSQL و SQL Server)، داده‌های Telemetry و سری‌زمانی در مقیاس بزرگ، کیفیت داده، معماری Data Lakehouse، زیرساخت Docker/Kubernetes/CI-CD، مشاهده‌پذیری با Prometheus/Grafana و مهندسی داده روی ابر (AWS و Azure)**.

---

## پیش‌نیازها و روش مطالعه

- **پیش‌نیازها:** آشنایی پایه با برنامه‌نویسی (هر زبان بک‌اند)، دیتابیس‌های رابطه‌ای، مبانی SQL، گیت و کار با خط فرمان.
- **برنامهٔ پیشنهادی ۱۲ هفته‌ای:**
  1. **هفته‌های ۱ و ۲ (فصل‌های 001 تا 006):** مبانی نقش، آماده‌سازی محیط، Python برای مهندسی داده، SQL تحلیلی پیشرفته، الگوهای ETL/ELT و اصول سیستم‌های توزیع‌شده.
  2. **هفته‌های ۳ تا ۵ (فصل‌های 007 تا 012):** معماری‌های Lambda/Kappa/Medallion، عمیق‌شدن در Apache Kafka، ابزارهای Redpanda + Schema Registry + Avro/Protobuf، پردازش جریانی Apache Flink، معماری ClickHouse و ادغام PostgreSQL/SQL Server.
  3. **هفته‌های ۶ تا ۸ (فصل‌های 013 تا 015):** مهندسی داده‌های Telemetry و Time-Series، کیفیت و حاکمیت داده و معماری Data Lakehouse (Parquet، Iceberg، Delta Lake، Hudi).
  4. **هفته‌های ۹ و ۱۰ (فصل‌های 016 تا 018):** Docker، Kubernetes، KEDA و CI/CD برای پلتفرم‌های داده، مانیتورینگ با Prometheus و Grafana، و معماری ابری AWS و Azure.
  5. **هفته‌های ۱۱ و ۱۲ (فصل‌های 019 تا 022):** بهینه‌سازی کارایی و محاسبات ظرفیت، طراحی سیستم سطح ارشد و سوالات مصاحبه، ۱۲ تمرین واقعی، پاسخ‌های کامل و Runbookهای عیب‌یابی پروداکشن.

---

## ماتریس پوشش کامل شرح شغل (Job Description)

تمام نیازمندی‌ها و مهارت‌های امتیازی شرح شغل هدف به‌صورت دقیق در جدول زیر پوشش داده شده‌اند تا هیچ نکته‌ای از قلم نیفتد:

| نیازمندی شرح شغل / موضوع | فصل‌های اصلی | فایل‌ها و آزمایشگاه عملی |
| :--- | :--- | :--- |
| نمای کلی نقش، پایپ‌لاین‌های مقیاس‌پذیر و پردازش توزیع‌شده | 001، 006، 007 | `examples/001`، `examples/003` |
| تسلط قوی بر Python و SQL | 003، 004 | `examples/001`، `examples/002` |
| پایپ‌لاین‌های ETL/ELT و Data Ingestion مقیاس‌پذیر | 005، 012 | `examples/001`، `lab/postgres/` |
| Apache Kafka و سیستم‌های پیام‌رسان توزیع‌شده | 006، 008 | `examples/003`، `lab/docker-compose.yml` |
| Redpanda، Schema Registry، Avro و Protobuf | 009 | `examples/006`، `lab/docker-compose.yml` |
| Apache Flink و پردازش جریانی بلادرنگ | 010 | `examples/004`، `lab/flink/` |
| ClickHouse و دیتابیس‌های تحلیلی پرسرعت | 011، 019 | `examples/005`، `lab/clickhouse/` |
| PostgreSQL و SQL Server در پلتفرم‌های داده | 004، 012 | `lab/postgres/` |
| داده‌های Telemetry و Time-Series در مقیاس بزرگ | 013 | `examples/data/`، `lab/clickhouse/` |
| کیفیت داده، سازگاری، اطمینان‌پذیری و دسترس‌پذیری | 006، 014 | `examples/001`، `examples/007` |
| معماری Data Lakehouse (Parquet، Iceberg، Delta، Hudi) | 015 | فصل‌های 015، 020، 021 |
| Docker، Kubernetes و CI/CD برای سرویس‌های داده | 016 | `lab/docker-compose.yml` |
| مانیتورینگ و عیب‌یابی با Prometheus و Grafana | 017، 022 | `examples/007`، `lab/monitoring/` |
| مهندسی داده ابری روی AWS و Azure | 018 | فصل 018 |
| بهینه‌سازی کوئری، ذخیره‌سازی، پردازش و ظرفیت‌سنجی | 011، 019 | `examples/005`، فصل 019 |
| استانداردهای معماری، همکاری بین‌تیمی و مصاحبه سطح ارشد | 020، 021، 022 | فصل‌های 020 تا 022 |

---

## مسیر مرتب یادگیری (۲۲ فصل)

| شماره | فصل | محور اصلی |
| :---: | :--- | :--- |
| 001 | [نقش مهندس داده ارشد و مبانی مهندسی داده](001_Role_and_Data_Engineering_Foundations/001_Role_and_Data_Engineering_Foundations_Persian.md) | مسئولیت‌های Senior DE، مقایسهٔ OLTP با OLAP، پردازش Batch و Streaming |
| 002 | [نصب ابزارها و آماده‌سازی محیط کار](002_Environment_and_Tooling_Setup/002_Environment_and_Tooling_Setup_Persian.md) | نصب در Windows، Linux و macOS برای Python، Docker، ابزارهای CLI و K8s |
| 003 | [Python برای مهندسی داده در سطح پروداکشن](003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_Persian.md) | Generatorها، ETL با حافظهٔ ثابت، تایپینگ، `asyncio`، تلاش مجدد، لاگ ساختاریافته و تست |
| 004 | [SQL تحلیلی عمیق](004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_Persian.md) | توابع پنجره‌ای، CTE، حذف تکرار، سشن‌بندی، SCD Type 2 و خواندن `EXPLAIN` |
| 005 | [پایپ‌لاین‌های ETL، ELT و Data Ingestion](005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_Persian.md) | مقایسهٔ ETL و ELT، CDC، Outbox، Watermark، Backfill و Orchestration |
| 006 | [مبانی سیستم‌های توزیع‌شده برای مهندسان داده](006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_Persian.md) | پارتیشن‌بندی، Skew و Salting، رپلیکیشن، CAP/PACELC، تضمین تحویل و Backpressure |
| 007 | [معماری‌های داده: Lambda، Kappa و Medallion](007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_Persian.md) | Lambda در برابر Kappa، لایه‌های Bronze/Silver/Gold، لایه‌بندی سرد/گرم و Data Contracts |
| 008 | [شناخت عمیق Apache Kafka](008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_Persian.md) | بروکرها، پارتیشن، KRaft، ISR، تنظیم Producer/Consumer، EOS و مقایسه با RabbitMQ |
| 009 | [Redpanda، Schema Registry، Avro و Protobuf](009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_Persian.md) | معماری C++ در Redpanda، ابزار `rpk`، قوانین سازگاری اسکیما و سریالایزیشن باینری |
| 010 | [Apache Flink و پردازش جریانی بلادرنگ](010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_Persian.md) | پردازش Stateful، RocksDB، Event Time، Watermark، پنجره‌ها، Checkpoint و Flink SQL |
| 011 | [ClickHouse و دیتابیس‌های تحلیلی](011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_Persian.md) | موتورهای MergeTree، ایندکس تنک گرانول، `ORDER BY`، کدک‌ها، Materialized View و TTL |
| 012 | [PostgreSQL و SQL Server در پلتفرم‌های داده](012_PostgreSQL_and_SQL_Server_in_Data_Platforms/012_PostgreSQL_and_SQL_Server_in_Data_Platforms_Persian.md) | استخراج امن از OLTP، رپلیکیشن منطقی و CDC، پارتیشن‌بندی، BRIN/Columnstore و بارگذاری انبوه |
| 013 | [مهندسی داده‌های Telemetry و Time-Series در مقیاس بزرگ](013_Large_Scale_Telemetry_and_Time_Series_Data/013_Large_Scale_Telemetry_and_Time_Series_Data_Persian.md) | چالش High Cardinality، Downsampling، فشرده‌سازی Delta/Gorilla و انحراف ساعت |
| 014 | [کیفیت داده، اطمینان‌پذیری و حاکمیت داده](014_Data_Quality_Reliability_and_Governance/014_Data_Quality_Reliability_and_Governance_Persian.md) | ۶ بعد کیفیت، قراردادهای داده، دروازهٔ اعتبارسنجی، DLQ/Circuit Breaker و مدیریت PII |
| 015 | [معماری‌های Data Lakehouse](015_Data_Lakehouse_Architectures/015_Data_Lakehouse_Architectures_Persian.md) | Object Storage، ساختار Parquet، Iceberg/Delta/Hudi، Compaction و معماری ترکیبی گرم/سرد |
| 016 | [Docker، Kubernetes و CI/CD برای پلتفرم‌های داده](016_Docker_Kubernetes_and_CICD_for_Data/016_Docker_Kubernetes_and_CICD_for_Data_Persian.md) | خروج امن (`SIGTERM`)، StatefulSet، مقیاس‌دهی KEDA با Lag، اپراتورها و استقرار با Savepoint |
| 017 | [مشاهده‌پذیری و مانیتورینگ با Prometheus و Grafana](017_Observability_Prometheus_and_Grafana/017_Observability_Prometheus_and_Grafana_Persian.md) | سیگنال‌های طلایی، PromQL، متریک‌های Kafka/Flink/ClickHouse، داشبورد و هشداردهی هدفمند |
| 018 | [مهندسی داده ابری روی AWS و Azure](018_Cloud_Data_Engineering_AWS_and_Azure/018_Cloud_Data_Engineering_AWS_and_Azure_Persian.md) | نگاشت سرویس‌های AWS و Azure، امنیت IAM/PrivateLink و بهینه‌سازی هزینه (FinOps) |
| 019 | [بهینه‌سازی کارایی و برنامه‌ریزی ظرفیت](019_Performance_Optimization_and_Capacity_Planning/019_Performance_Optimization_and_Capacity_Planning_Persian.md) | روش‌شناسی یافتن گلوگاه، فرمول‌های محاسبهٔ دیسک/پارتیشن/حافظه و تنظیم لایه‌به‌لایه |
| 020 | [طراحی سیستم سطح ارشد، استانداردها و مصاحبه](020_Senior_System_Design_Standards_and_Interviews/020_Senior_System_Design_Standards_and_Interviews_Persian.md) | ۳ نقشهٔ کامل طراحی سیستم، ADR/RFC، همکاری بین‌تیمی و بیش از ۱۵ سوال مصاحبهٔ ارشد |
| 021 | [تمرین‌ها و مطالعات موردی](021_Exercises_and_Case_Studies/021_Exercises_and_Case_Studies_Persian.md) | ۱۲ تمرین واقعی و سطح‌بندی‌شده همراه با معیارهای پذیرش |
| 022 | [پاسخ‌های نمونه، Runbookهای بحران و واژه‌نامه](022_Solutions_Runbooks_and_Glossary/022_Solutions_Runbooks_and_Glossary_Persian.md) | راه‌حل کامل ۱۲ تمرین، ۴ Runbook عملیاتی پروداکشن و واژه‌نامهٔ جامع دوزبانه |

---

## دستورات سریع اعتبارسنجی

از پوشهٔ `092_Senior_Data_Engineering/`:

```bat
cmd /c python -m unittest discover -s tests -v
cmd /c docker compose -f lab\docker-compose.yml config -q
```

برای جزئیات نصب روی سیستم‌عامل‌های مختلف و اجرای آزمایشگاه، فایل [RUNNING_Persian.md](RUNNING_Persian.md) و برای نتایج واقعی اجراشده روی این سیستم، فایل [VALIDATION_Persian.md](VALIDATION_Persian.md) را ببینید.

</div>
