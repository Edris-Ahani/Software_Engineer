<div dir="rtl">

# آزمایشگاه محلی پلتفرم دادهٔ استریمینگ و تحلیلی (Docker Compose)

[English](./README_English.md) · [فهرست دوره](../README_Persian.md) · [راهنمای اجرا](../RUNNING_Persian.md)

این آزمایشگاه مستقل Docker Compose، هستهٔ اصلی استک تولیدی ذکرشده در شرح شغل Senior Data Engineer را روی سیستم محلی شما اجرا می‌کند:

- **Redpanda** (بروکر سازگار با API کافکا + Schema Registry داخلی + HTTP Pandaproxy + متریک‌های Prometheus)
- **ClickHouse** (دیتابیس تحلیلی ستونی با جداول آمادهٔ `MergeTree`، `AggregatingMergeTree`، `MATERIALIZED VIEW` و موتور ورودی Kafka)
- **PostgreSQL 16** (پیکربندی‌شده با `wal_level=logical` و `REPLICA IDENTITY FULL` برای تمرین CDC و استخراج افزایشی)
- **Apache Flink 1.20** (JobManager + TaskManager با state backend نوع RocksDB و گزارش‌دهندهٔ Prometheus)
- **Prometheus و Grafana** (جمع‌آوری متریک‌های Redpanda و Flink همراه با منبع دادهٔ از پیش تنظیم‌شده در Grafana)

## معماری آزمایشگاه

```text
[001_produce_telemetry.py]
           |
           v  (HTTP Pandaproxy / Kafka API)
   [Redpanda Broker + Schema Registry] ---> [Prometheus] ---> [Grafana :3000]
       |                        |                ^
       v                        v                |
  [Apache Flink :8088]     [ClickHouse :8123] ---+
  (Tumbling Windows)       (MergeTree + 1m Rollup MV)

  [PostgreSQL OLTP :5439] (wal_level=logical for CDC practice)
```

## مراحل اجرا گام‌به‌گام

دستورات زیر را از پوشهٔ `092_Senior_Data_Engineering/lab/` اجرا کنید:

### ۱. اعتبارسنجی و راه‌اندازی سرویس‌ها

در ویندوز (`cmd /c`):

```bat
cmd /c docker compose config -q
cmd /c docker compose up -d
cmd /c docker compose ps
```

در لینوکس / مک:

```bash
docker compose config -q
docker compose up -d
docker compose ps
```

### ۲. ساخت Topicها در Redpanda

```bat
cmd /c docker exec sde-redpanda rpk topic create telemetry.raw -p 3 -r 1
cmd /c docker exec sde-redpanda rpk topic create telemetry.agg.1m -p 3 -r 1
```

### ۳. تولید رویدادهای تله‌متری مصنوعی

از پوشهٔ `092_Senior_Data_Engineering/`:

```bat
cmd /c python lab\scripts\001_produce_telemetry.py --count 100
```

### ۴. بررسی جدول خام و Materialized View یک‌دقیقه‌ای در ClickHouse

```bat
cmd /c python lab\scripts\002_verify_pipeline.py
```

### ۵. مشاهدهٔ رابط‌های کاربری Flink، Prometheus و Grafana

- **Flink Web UI**: `http://localhost:8088` (قالب جاب SQL در فایل `lab/flink/001_telemetry_aggregation.sql`)
- **Prometheus**: `http://localhost:9090/targets`
- **Grafana**: `http://localhost:3000` (نام کاربری: `admin`، رمز عبور: `admin_dev_password`)
- **Schema Registry API**: `http://localhost:18081/subjects`

### ۶. توقف و پاک‌سازی کامل

از پوشهٔ `092_Senior_Data_Engineering/lab/`:

```bat
cmd /c docker compose down -v
```

## نکات و محدودیت‌ها

- این آزمایشگاه با رپلیکیشن تک‌نودی (`-r 1`) و رمزهای توسعه‌ای صرفاً برای یادگیری محلی طراحی شده است؛ هرگز این تنظیمات را در پروداکشن استفاده نکنید.
- اجرای هم‌زمان هر هفت کانتینر به حدود ۴ تا ۶ گیگابایت RAM آزاد در Docker نیاز دارد.
- برای اجرای مستقیم کانکتور Kafka در Flink SQL Client، فایل JAR متناظر `flink-sql-connector-kafka` را طبق [مستندات رسمی کانکتور Kafka در Apache Flink](https://nightlies.apache.org/flink/flink-docs-stable/docs/connectors/table/kafka/) به مسیر `/opt/flink/lib/` اضافه کنید.

</div>
