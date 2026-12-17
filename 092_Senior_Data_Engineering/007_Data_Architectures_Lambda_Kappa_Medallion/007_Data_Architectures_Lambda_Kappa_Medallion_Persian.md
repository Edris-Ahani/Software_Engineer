<div dir="rtl">

# فصل ۰۰۷ — معماری‌های مدرن داده: Lambda، Kappa، Medallion و Data Mesh

> **مسیرنما:** [English](./007_Data_Architectures_Lambda_Kappa_Medallion_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل قادر خواهید بود:
- معماری‌های **Lambda**، **Kappa** و **Medallion** را از نظر پیچیدگی عملیاتی، تاخیر (Latency)، قابلیت بازپخش (Replayability) و سازگاری داده مقایسه کنید.
- استراتژی‌های طبقه‌بندی ذخیره‌سازی **Hot / Warm / Cold** را به گونه‌ای طراحی کنید که بین SLA تحلیلی زیر یک ثانیه و هزینه ذخیره‌سازی ابری تعادل برقرار شود.
- لایه **عملیاتی (OLTP)** را به‌صورت تمیز از لایه **تحلیلی (OLAP)** جدا کنید بدون اینکه وابستگی‌های شکننده ایجاد شود.
- اصول **Data Mesh** و **قراردادهای داده (Data Contracts)** قابل اجرا (شامل اسکیما، SLA و تضمین‌های معنایی) را در تیم‌های مستقل پیاده‌سازی کنید.
- معماری مرجع مناسب را برای تله‌متری لحظه‌ای، سیستم‌های مالی و پلتفرم‌های تحلیلی سازمانی انتخاب کنید.

### پیش‌نیازها
- آشنایی با اجماع توزیع‌شده، تکرار (Replication) و پارتیشن‌بندی از [فصل ۰۰۶](../006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_Persian.md).
- شناخت تفاوت بارهای کاری OLTP و OLAP و مفاهیم پایه معماری رویدادمحور.

---

## ۲. مفاهیم بنیادی و سازوکار داخلی

### ۲.۱ معماری Lambda: تطبیق دو مسیر موازی
معماری **Lambda** برای پاسخ هم‌زمان به دقت کامل تاریخی و به‌روزرسانی‌های کم‌تاخیر طراحی شد و مسیر ورود داده را به دو شاخه موازی تقسیم می‌کند:
1. **لایه Batch (دسته‌ای):** مجموعه داده اصلی و تغییرناپذیر (Append-only Data Lake) را نگه می‌دارد و به‌صورت دوره‌ای (مثلاً ساعتی یا روزانه با Spark یا dbt) نماهای دقیق Batch را بازمحاسبه می‌کند.
2. **لایه Speed (سریع):** رویدادهای اخیر را به‌صورت لحظه‌ای (مثلاً با Flink) پردازش می‌کند تا نماهای کم‌تاخیر (و گاهی تقریبی) را برای پوشش فاصله زمانی پس از آخرین اجرای Batch تولید کند.
3. **لایه Serving (سرویس‌دهی):** هنگام اجرای کوئری، خروجی Batch Views و Speed Views را ادغام می‌کند تا پاسخ یکپارچه به کاربر ارائه دهد.

```text
                        +---> [Batch Layer: Raw Lake -> Spark/dbt] ---> [Batch Views] ---+
                        |                                                                |
[Producers] -> [Log] ---+                                                                +--> [Serving Layer / Query]
                        |                                                                |
                        +---> [Speed Layer: Flink / Stream] ----------> [Speed Views] ---+
```

**معضل دو کدبیس (Dual-Codebase Pain):** نگهداری منطق تجاری یکسان (حذف تکراری‌ها، مدیریت رویدادهای دیررس، تبدیل ارز، سشن‌بندی) در دو موتور اجرایی متفاوت عملاً همیشه منجر به **انحراف معنایی (Semantic Drift)** بین داشبورد لحظه‌ای و گزارش پایان روز می‌شود. خطایابی مغایرت‌ها نیازمند بررسی دو پشته فناوری جداگانه است و هزینه مهندسی را دو برابر می‌کند.

### ۲.۲ معماری Kappa: لاگ جریانی یکپارچه + بازپخش (Replay)
جی کرپس (Jay Kreps) معماری **Kappa** را برای حذف کدبیس جداگانه لایه Batch معرفی کرد. فرض بنیادین این است: **پردازش دسته‌ای (Batch) صرفاً حالت خاصی از پردازش جریانی (Streaming) روی یک مجموعه داده کران‌دار است.**
- یک **لاگ توزیع‌شده تغییرناپذیر و الحاقی** (Apache Kafka یا Redpanda با نگهداری بلندمدت یا Tiered Storage) به‌عنوان منبع حقیقت عمل می‌کند.
- یک **موتور پردازش جریانی واحد** (مانند Apache Flink) تمامی تبدیل‌ها را انجام داده و جداول Serving (مانند ClickHouse، Pinot یا Iceberg) را تولید می‌کند.
- **بازپردازش و Backfill:** هرگاه منطق تجاری تغییر کند یا باگی اصلاح شود، نسخه `v2` از Job جریانی را از آفست `0` (یا از یک زمان مشخص / فایل‌های آرشیوی Parquet از طریق Hybrid Source) اجرا می‌کنید، خروجی را در جدول جدید `table_v2` می‌نویسید، برابری نتایج را راستی‌آزمایی می‌کنید و به‌صورت اتمیک Alias یا جدول Serving را جابه‌جا می‌کنید.

```text
[Producers] --> [Immutable Distributed Log (Tiered Storage / Retention)]
                        |
                        +---> [Stream Job v1 (Live)]   ---> [Serving Table v1] --+
                        |                                                         +--> [Atomic View / Alias Swap]
                        +---> [Stream Job v2 (Replay)] ---> [Serving Table v2] --+
```

**نکته عملیاتی در محیط واقعی:** معماری Kappa خالص برای تله‌متری، مشاهده‌پذیری (Observability)، کشف تقلب و تحلیل عملیاتی فوق‌العاده است. اما بازپخش پتابایت‌ها داده ۵ ساله از طریق موتور Streaming می‌تواند پرهزینه باشد، مگر اینکه با **Tiered Storage** یا **Lakehouse Hybrid Source** (ابتدا خواندن فایل‌های تاریخی Parquet/Iceberg و سپس سوئیچ بی‌وقفه به آفست‌های Kafka) ترکیب شود.

### ۲.۳ معماری Medallion (لایه‌های برنز، نقره، طلا)
معماری **Medallion** یک الگوی لایه‌بندی کیفیت داده است که مستقل از Lambda یا Kappa عمل می‌کند (می‌توانید Medallion را روی Kafka + Flink + ClickHouse یا روی Iceberg + dbt پیاده‌سازی کنید):

| لایه | هدف و ویژگی‌ها | تبدیل‌های متداول | مصرف‌کنندگان |
| :--- | :--- | :--- | :--- |
| **Bronze (خام)** | کپی دقیق، تغییرناپذیر و الحاقی از رویدادهای مبدا به همراه متادیتای ورود (`_ingested_at`, `_source_offset`). بدون تبدیل مخرب. | اعتبارسنجی اولیه، پارتیشن‌بندی بر اساس تاریخ ورود، هدایت پیام‌های خراب به DLQ. | مهندسان داده، ممیزی (Audit)، بازپخش کامل. |
| **Silver (استانداردشده)** | داده‌های پاک‌سازی‌شده، حذف تکراری، دارای نوع داده دقیق، غنی‌سازی‌شده و نرمال‌شده در سطح موجودیت‌های دامنه. | Deduplication، یکسان‌سازی زمان به UTC، مدیریت Null، ماسک‌کردن PII، اتصال به جداول ابعادی. | دانشمندان داده، پایپ‌لاین‌های ML، تحلیل‌های دامنه. |
| **Gold (نهایی و تجاری)** | تجمیع‌های سطح کسب‌وکار، Star Schema، جداول عریض Serving، فیچر استورها و شاخص‌های کلیدی دارای SLA. | Rollupهای ۱ دقیقه‌ای/ساعتی/روزانه، تعریف KPIها، جداول Denormalized، Materialized View در ClickHouse. | داشبوردهای BI، APIهای سمت مشتری، مدیران. |

### ۲.۴ طبقه‌بندی ذخیره‌سازی Hot، Warm و Cold
نگهداری همیشگی تمام رویدادهای تله‌متری خام روی دیسک‌های NVMe در ClickHouse از نظر مالی غیرمنطقی است. پلتفرم‌های واقعی داده را بر اساس **تکرار دسترسی و SLA تاخیر** طبقه‌بندی می‌کنند:

```text
+--------------------+------------------------+--------------------+------------------------+
| Tier               | Storage Engine         | Typical Retention  | Latency / Cost Profile |
+--------------------+------------------------+--------------------+------------------------+
| HOT                | ClickHouse Local NVMe  | 7 - 30 days        | < 100 ms | $$$$        |
| WARM               | ClickHouse S3 Disk /   | 30 - 365 days      | 0.5 - 5 s | $$         |
|                    | Cached Object Store    |                    |                        |
| COLD / ARCHIVE     | Iceberg / Parquet on   | 1 - 7+ years       | Seconds - Mins | $     |
|                    | S3 Glacier / Coldline  |                    |                        |
+--------------------+------------------------+--------------------+------------------------+
```

### ۲.۵ جداسازی صفحه عملیاتی (Operational) از تحلیلی (Analytical)
هرگز اجازه ندهید کوئری‌های تحلیلی سنگین (`GROUP BY` روی میلیون‌ها ردیف) مستقیماً روی دیتابیس‌های OLTP سمت مشتری (PostgreSQL یا SQL Server) اجرا شوند.
- **صفحه عملیاتی (OLTP):** بهینه‌شده برای خواندن/نوشتن نقطه‌ای با تاخیر پایین، تراکنش‌های ACID با همزمانی بالا، ذخیره‌سازی سطری و ایزوله‌سازی سخت‌گیرانه.
- **صفحه تحلیلی (OLAP):** بهینه‌شده برای اسکن با توان عملیاتی بالا، فشرده‌سازی ستونی، تجمیع‌ها و نگهداری تاریخی بلندمدت.
- **پل ارتباطی:** این دو صفحه را به‌صورت ناهمگام از طریق **Change Data Capture (CDC)** (مانند Debezium / Logical Replication) یا الگوی **Transactional Outbox** با انتشار رویدادهای دامنه به Kafka/Redpanda از هم جدا کنید.

### ۲.۶ Data Mesh و قراردادهای داده (Data Contracts)
وقتی سازمان از ۵۰ مهندس فراتر می‌رود، یک تیم داده متمرکز به گلوگاه سازمانی تبدیل می‌شود.
- **Data Mesh** چهار ستون اصلی دارد: (۱) مالکیت غیرمتمرکز دامنه‌محور، (۲) نگاه به داده به‌عنوان محصول (Data as a Product)، (۳) زیرساخت داده سلف‌سرویس و (۴) حکمرانی محاسباتی فدرال.
- **قرارداد داده (Data Contract)** توافق‌نامه‌ای قابل خواندن توسط ماشین (YAML / JSON Schema / Avro / Protobuf) بین **تولیدکنندگان داده** و **مصرف‌کنندگان پایین‌دستی** است که در CI/CD و Schema Registry اعمال می‌شود و شامل موارد زیر است:
  - اسکیمای فیزیکی و قوانین سازگاری تکامل اسکیما (`BACKWARD`).
  - قیود معنایی (مثلاً `amount_cents >= 0` یا انطباق `currency` با استاندارد ISO-4217).
  - SLA عملیاتی (تازگی داده `< 60s`، کامل‌بودن `>= 99.95%`، مدت نگهداری `90d`).
  - مالکیت و سیاست منسوخ‌سازی فیلدها (مثلاً اطلاع‌رسانی ۳۰ روزه پیش از حذف فیلد).

### ۲.۷ ماتریس مقایسه معماری‌ها

| معیار | Lambda | Kappa | Streaming Medallion (Kappa + Lakehouse) |
| :--- | :--- | :--- | :--- |
| **تعداد کدبیس‌های قابل نگهداری** | ۲ (Batch + Speed) | ۱ (Streaming یکپارچه) | ۱ پایپ‌لاین جریانی + SQL اختیاری برای Gold |
| **تاخیر سرتاسری (Latency)** | چند ثانیه (Speed) + چند ساعت (Batch) | زیر ثانیه تا چند ثانیه | زیر ثانیه (Hot) + چند دقیقه (Lakehouse) |
| **بازپردازش و Backfill** | ساده (اجرای مجدد Batch) | نیازمند Replay لاگ / Tiered Storage | ترکیبی: Backfill از Iceberg + زنده از Kafka |
| **تضمین سازگاری** | نهایی (Batch خطای Speed را اصلاح می‌کند) | سازگار در یک پایپ‌لاین واحد | سازگار با قابلیت بازپخش از لایه Bronze |
| **بهترین کاربرد** | سیستم‌های قدیمی Hadoop | تله‌متری لحظه‌ای، کشف تقلب، IoT | پلتفرم‌های مدرن لحظه‌ای + BI سازمانی |

---

## ۳. پیکربندی‌های محیط عملیاتی و مثال‌های کد

### ۳.۱ تعریف اعلانی قرارداد داده (YAML)
یک نمونه قرارداد داده عملیاتی که در پایپ‌لاین CI/CD پیش از استقرار تغییرات تولیدکننده بررسی می‌شود:

```yaml
# contracts/telemetry_device_metrics_v1.yaml
apiVersion: datacontract.io/v1
kind: DataContract
metadata:
  name: telemetry.device_metrics
  version: 1.2.0
  domain: edge-iot
  owner: team-device-platform@company.internal
  slack: "#data-edge-iot"

delivery:
  transport: kafka
  topic: prod.iot.telemetry.raw.v1
  format: avro
  schemaRegistrySubject: prod.iot.telemetry.raw.v1-value
  compatibility: BACKWARD_TRANSITIVE
  partitionKey: device_id

schema:
  fields:
    - name: event_id
      type: string
      format: uuid
      required: true
      unique: true
    - name: device_id
      type: string
      required: true
    - name: event_ts_ms
      type: int64
      required: true
      description: "UTC epoch milliseconds recorded on device"
    - name: cpu_temp_c
      type: double
      required: true
      constraints:
        min: -50.0
        max: 150.0
    - name: firmware_version
      type: string
      required: false
      default: "unknown"

quality:
  freshness:
    maxLatencySeconds: 30
  completeness:
    minRowDeliveryRatio: 0.999
  lateArrival:
    maxAllowedLatenessMinutes: 15
  dlqTopic: prod.iot.telemetry.dlq.v1

lifecycle:
  retentionDays:
    hot: 14
    warm: 180
    cold: 1825
  deprecationNoticeDays: 30
```

### ۳.۲ جابه‌جایی اتمیک Blue-Green برای بازپخش Kappa (ClickHouse SQL)
هنگام بازپخش یک تاپیک Kafka برای بازسازی جدول Gold، هرگز جدول زنده Serving را درجا تغییر ندهید. جدول `v2` را به موازات بسازید و به‌صورت اتمیک تعویض کنید:

```sql
-- 1. Create the replayed target table with updated aggregation logic
CREATE TABLE analytics.device_metrics_1m_v2 AS analytics.device_metrics_1m_v1;

-- 2. Start Flink job v2 reading from replay offset and writing to device_metrics_1m_v2
-- 3. Validate row counts and checksum parity between v1 and v2 over an overlapping window
SELECT
    'v1' AS version,
    count() AS rows,
    round(avg(avg_cpu_temp), 4) AS mean_temp
FROM analytics.device_metrics_1m_v1
WHERE window_start >= now() - INTERVAL 1 HOUR
UNION ALL
SELECT
    'v2' AS version,
    count() AS rows,
    round(avg(avg_cpu_temp), 4) AS mean_temp
FROM analytics.device_metrics_1m_v2
WHERE window_start >= now() - INTERVAL 1 HOUR;

-- 4. Atomically swap tables with zero query downtime
EXCHANGE TABLES analytics.device_metrics_1m_v1 AND analytics.device_metrics_1m_v2;
```

---

## ۴. اشتباهات رایج و دام‌های عملیاتی

1. **انتخاب پیش‌فرض Lambda در پروژه‌های جدید:** انتخاب Lambda زمانی که ترکیب Flink + Kafka/Redpanda + ClickHouse/Iceberg می‌تواند هم پردازش لحظه‌ای و هم Backfill را با یک کدبیس انجام دهد، منجر به باگ‌های دائمی تطبیق داده می‌شود.
2. **تغییر درجا (In-Place Mutation) در لایه Bronze:** حذف فیلدهای «نامعتبر» یا بازنویسی رکوردها در لایه Bronze قابلیت ممیزی را از بین می‌برد و بازیابی از باگ‌های لایه‌های بعدی را غیرممکن می‌کند.
3. **تلقی Data Mesh به‌عنوان صرفاً خرید ابزار:** نصب یک Data Catalog بدون تعیین مالکیت دامنه، SLA و حکمرانی فدرال، صرفاً سریع‌تر یک **مرداب داده (Data Swamp)** می‌سازد.
4. **انحراف بی‌صدای اسکیما بدون قرارداد داده:** اجازه دادن به تیم‌های میکروسرویس برای تغییر نام یک فیلد JSON یا تغییر مقادیر Enum بدون بررسی خودکار CI/CD باعث از کار افتادن پایپ‌لاین‌های پایین‌دستی در نیمه‌شب می‌شود.
5. **اجرای کوئری‌های سنگین BI روی Read Replicaهای OLTP:** حتی Read Replicaها هنگام اسکن کامل جداول چندگانه دچار تاخیر تکرار (Replication Lag)، توقف اعمال WAL و تخلیه کش می‌شوند. اسکن‌های تحلیلی را همیشه به OLAP منتقل کنید.

---

## ۵. تمرین عملی

### سناریو: طراحی پلتفرم تله‌متری لحظه‌ای ناوگان خودروهای برقی
شما معمار ارشد داده یک پلتفرم ناوگان با **۲۰۰٬۰۰۰ خودروی متصل** هستید که هر خودرو در هر ثانیه ۱ رویداد تله‌متری ارسال می‌کند (حدود ۲۰۰ هزار رویداد در ثانیه / ۱۷ میلیارد رویداد در روز). نیازمندی‌های محصول:
- داشبورد لحظه‌ای تشخیص ناهنجاری ناوگان با تاخیر سرتاسری کمتر از `3 seconds`.
- کوئری‌های تعاملی عیب‌یابی ۳۰ روزه هر خودرو در کمتر از `500 ms`.
- نگهداری ۵ ساله برای الزامات قانونی با کمترین هزینه ذخیره‌سازی.
- قابلیت بازمحاسبه شاخص سلامت باتری هر زمان تیم ML فرمول آن را اصلاح کند.

### وظایف و معیارهای پذیرش
1. **انتخاب معماری:** یک سند ADR بنویسید و Lambda را با Streaming Medallion (Kappa + Lakehouse) مقایسه کنید. انتخاب خود را از نظر تاخیر، هزینه Backfill و سادگی عملیاتی توجیه کنید.
2. **نگاشت لایه‌ها:** مجموعه داده‌های دقیق Bronze، Silver و Gold (تاپیک‌های Kafka، Jobهای Flink، جداول ClickHouse و آرشیو S3 Iceberg) را به همراه آستانه‌های نگهداری Hot/Warm/Cold مشخص کنید.
3. **قرارداد داده:** قرارداد YAML بخش ۳.۱ را گسترش دهید تا شامل `battery_soc_pct` (بین `0.0` تا `100.0`)، محدوده معتبر `gps_lat`/`gps_lon` و قانون هدایت مختصات نامعتبر به DLQ باشد.
4. **دستورالعمل بازپخش (Replay Runbook):** مراحل گام‌به‌گام بازپخش بدون قطعی (شامل ریست آفست Consumer Group یا استفاده از Hybrid Source، بررسی تطابق آماری و `EXCHANGE TABLES`) را مستند کنید.
5. **راستی‌آزمایی با آزمایشگاه:** معماری محیط آزمایشگاهی محلی در [راهنمای آزمایشگاه](../lab/README_Persian.md) را بررسی کنید و هر کانتینر (`redpanda`، `flink`، `clickhouse`، `postgres`) را به صفحه معماری متناظر آن (عملیاتی، گذرگاه رویداد، پردازش جریانی، سرویس‌دهی تحلیلی) نگاشت دهید.

---

## ۶. مراجع مستندات رسمی

- Jay Kreps — Questioning the Lambda Architecture: https://www.oreilly.com/radar/questioning-the-lambda-architecture/
- Apache Flink — Hybrid Source (Batch + Streaming Unified Replay): https://nightlies.apache.org/flink/flink-docs-stable/docs/connectors/datastream/hybridsource/
- Data Contract Specification (Open Standard): https://datacontract.com/
- Martin Fowler / Zhamak Dehghani — Data Mesh Principles: https://martinfowler.com/articles/data-mesh-principles.html
- Databricks — Medallion Architecture Overview: https://www.databricks.com/glossary/medallion-architecture

---

> **فصل قبلی:** [فصل ۰۰۶ — سیستم‌های توزیع‌شده برای مهندسان داده](../006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_Persian.md) | **فصل بعدی:** [فصل ۰۰۸ — بررسی عمیق Apache Kafka](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_Persian.md)

</div>
