<div dir="rtl">

# فصل ۰۰۵: خطوط لوله ETL، ELT و دریافت داده

[نسخه انگلیسی](005_ETL_ELT_and_Data_Ingestion_Pipelines_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

در پایان این فصل، قادر خواهید بود:

- توازن معماری **ETL در برابر ELT** را از نظر حاکمیت داده، پوشاندن اطلاعات حساس (PII)، قابلیت بازپخش و اقتصاد محاسباتی ارزیابی کنید.
- الگوی مناسب دریافت داده را انتخاب و پیاده‌سازی نمایید: **Push در برابر Pull**، **بارگذاری کامل (Full Load)**، **Watermark افزایشی**، **CDC مبتنی بر لاگ (Debezium)** و الگوی **Transactional Outbox**.
- **رانش اسکیما (Schema Drift)** را به شکل ایمن مدیریت کنید، بدون آنکه جداول پایین‌دستی به صورت خاموش خراب شوند یا دریافت داده متوقف گردد.
- عملیات **Backfill و بازپردازش تاریخی ایدمپوتنت** را بدون تولید رکوردهای تکراری اجرا کنید.
- **DAGهای ارکستراسیون عملیاتی** (مفاهیم Airflow/Dagster) را همراه با تلاش مجدد، SLA، تسک‌های آگاه به پارتیشن و **صف پیام‌های مرده (DLQ / Quarantine)** طراحی کنید.

**پیش‌نیازها:** تکمیل [فصل ۰۰۳](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_Persian.md) و [فصل ۰۰۴](../004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_Persian.md).

مثال قابل اجرای مرتبط در این مخزن: [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py)

---

## ۲. مقایسه معماری ETL و ELT

```text
ETL (Transform BEFORE Landing):
[OLTP / API] --> [Extract] --> [Transform / Mask PII / Validate] --> [Load Curated Warehouse]

ELT (Land Raw FIRST, Transform IN Warehouse/Lakehouse):
[OLTP / API] --> [Extract] --> [Load Immutable Raw/Bronze] --> [SQL / dbt / Spark Transform] --> [Silver / Gold]
```

| بُعد مقایسه | ETL (استخراج-تبدیل-بارگذاری) | ELT (استخراج-بارگذاری-تبدیل) |
| :--- | :--- | :--- |
| **قابلیت بازپخش داده خام** | دشوار؛ فیلدهای حذف‌شده یا باگ تبدیل نیازمند استخراج مجدد از منبع هستند | بالا؛ داده خام تغییرناپذیر در لایه Bronze (S3/انبار داده) برای بازپخش ارزان می‌ماند |
| **مرز PII و انطباق قانونی** | قوی؛ داده‌های حساس پیش از ورود به فضای تحلیلی هش یا حذف می‌شوند | نیازمند کنترل دسترسی سخت‌گیرانه در Bronze، رمزنگاری ستونی یا الگوی ترکیبی EtLT |
| **مقیاس‌پذیری محاسباتی** | محدود به ناوگان Workerهای بیرونی ETL (Python/Spark/Flink) | بهره‌گیری از موتورهای SQL کشسان انبار داده/لیک‌هاوس (ClickHouse, Snowflake, Spark) |
| **بهترین کاربرد** | غنی‌سازی جریانی، پاک‌سازی سخت‌گیرانه PII (HIPAA/PCI)، نرمال‌سازی لبه | لیک‌هاوس‌های مدرن، تکرار سریع تحلیلی با dbt، آرشیو خام قابل ممیزی |

> **واقعیت محیط عملیاتی (EtLT ترکیبی):** پلتفرم‌های واقعی معمولاً یک تبدیل سبک پیش از بارگذاری (**t** کوچک: اعتبارسنجی اسکیما، توکنایز کردن PII و فشرده‌سازی به Parquet) و سپس تبدیل سنگین درون انبار داده (**T** بزرگ: Joinهای کسب‌وکار، SCD Type 2 و تجمیع متریک‌ها) اجرا می‌کنند.

---

## ۳. مقایسه الگوهای دریافت داده (Ingestion Patterns)

| الگو | سازوکار | ثبت حذف‌ها (Deletes)؟ | فشار روی DB منبع | پیچیدگی عملیاتی |
| :--- | :--- | :--- | :--- | :--- |
| **بارگذاری کامل (Full Load)** | تخلیه کل جدول در هر اجرا | بله (از طریق جایگزینی کامل) | بسیار بالا | پایین (فقط برای جداول بُعد کوچک زیر ۱ میلیون ردیف مناسب است) |
| **Watermark افزایشی (Pull)** | شرط `WHERE updated_at > :last_watermark` | **خیر** (حذف‌های فیزیکی ناپدید می‌شوند!) | متوسط (نیازمند ایندکس روی `updated_at`) | پایین تا متوسط |
| **CDC مبتنی بر لاگ (Debezium)** | خواندن جریان WAL / Binlog / Transaction Log | **بله** (رویداد tombstone با `op = 'd'`) | بسیار پایین (خواندن ترتیبی لاگ) | متوسط تا بالا (مدیریت Replication Slot و نگهداری WAL) |
| **Transactional Outbox (Push/CDC)** | برنامه موجودیت دامنه + ردیف `outbox_events` را در **یک تراکنش ACID** می‌نویسد | رویداد صریح دامنه | پایین | متوسط (نیازمند همکاری تیم بک‌اند) |

### ۳.۱ چرا Transactional Outbox از Dual Write برتر است؟

اگر یک میکروسرویس ابتدا PostgreSQL را به‌روزرسانی کند و سپس جداگانه `kafka.produce()` را صدا بزند، کرش بین این دو مرحله باعث ناهماهنگی دائمی می‌شود. نوشتن همزمان تغییر وضعیت و رویداد خروجی درون جدول `outbox_events` در **همان تراکنش پایگاه‌داده** و سپس خواندن آن با Debezium CDC، انتشار اتمیک رویداد را بدون پیچیدگی Two-Phase Commit (2PC) تضمین می‌کند.

```text
+-------------------------------------------------------+
| Microservice ACID Transaction (PostgreSQL)            |
|  1. INSERT INTO orders (...) VALUES (...);            |
|  2. INSERT INTO outbox_events (id, topic, payload);   |
|  COMMIT;                                              |
+---------------------------+---------------------------+
                            | WAL stream
                            v
                 +---------------------+       +----------------------+
                 | Debezium Connector  | ----> | Kafka / Redpanda     |
                 | (Outbox Router SMT) |       | (prod.orders.events) |
                 +---------------------+       +----------------------+
```

---

## ۴. مدیریت رانش اسکیما، قرنطینه (DLQ) و Backfill ایدمپوتنت

### ۴.۱ مواجهه با رانش اسکیما (Schema Drift)

تیم‌های بالادستی ستون جدید اضافه می‌کنند، نوع عددی را تغییر می‌دهند یا ساختار JSON را دگرگون می‌کنند. هر تغییر اسکیما را در سه سیاست دسته‌بندی کنید:

۱. **تغییر افزایشی و سازگار رو به عقب (مثل ستون اختیاری جدید):** تکامل خودکار جدول مقصد (`mergeSchema`) یا نگهداری فیلدهای اضافی در ستون `JSONB` / `VARIANT` مانند `_extra_payload`.
۲. **تغییر مخرب (مثل حذف ستون یا تبدیل `int` به `string`):** رد پیام در مرز Schema Registry یا هدایت رکوردهای ناسازگار به **Dead Letter Queue (DLQ)** همراه با دلیل خطا، محتوای خام و زمان دریافت—هرگز مقادیر خراب را بی‌صدا به `NULL` تبدیل نکنید.
۳. **هشداردهی نقض قرارداد:** فعال‌سازی هشدار PagerDuty/Slack زمانی که نرخ DLQ از آستانه مجاز (مثلاً `> 0.5%` ردیف‌های دسته) فراتر رود.

### ۴.۲ Backfill و بازپردازش بدون تکرار داده

هرگز خط لوله‌ای نسازید که صرفاً به شکل کورکورانه روی یک بازه تاریخی `INSERT` انجام دهد. خط لوله زمانی ایمن برای Backfill است که هر اجرا روی پنجره منطقی صریح (`logical_date` / `ds`) با یکی از دو الگوی اتمیک زیر عمل کند:

۱. **حذف و بازنویسی پارتیشن (Delete-Write / Dynamic Partition Overwrite):**
   ```sql
   -- Idempotent partition replacement inside a single transaction
   BEGIN;
   DELETE FROM silver_orders_daily
   WHERE order_date = DATE '2026-01-15';

   INSERT INTO silver_orders_daily (order_date, customer_id, net_amount_cents)
   SELECT order_date, customer_id, SUM(amount_cents)
   FROM bronze_orders_deduped
   WHERE order_date = DATE '2026-01-15'
   GROUP BY order_date, customer_id;
   COMMIT;
   ```
۲. **جدول میانی + `MERGE` یا تعویض اتمیک پارتیشن:** پارتیشن جدید را در `stg_orders_2026_01_15` بسازید، دروازه‌های کیفیت داده (شمارش ردیف، بررسی NULL، تطبیق جمع مالی) را اجرا کنید و تنها در صورت قبولی کامل، به شکل اتمیک وارد جدول عملیاتی کنید (الگوی **Write-Audit-Publish / WAP**).

---

## ۵. اصول ارکستراسیون (Airflow / Dagster)

ارکستراتورهای مدرن خطوط لوله را به صورت **گراف‌های جهت‌دار بدون دور (DAG)** از تسک‌های ایدمپوتنت یا دارایی‌های داده مدل می‌کنند.

```python
# Conceptual Airflow-style idempotent DAG structure (parameterized by logical date)
from datetime import datetime, timedelta


def build_dag_spec() -> dict[str, object]:
    """Declarative specification illustrating senior orchestration defaults."""
    return {
        "dag_id": "orders_daily_elt_v2",
        "schedule": "0 2 * * *",
        "catchup": False,
        "max_active_runs": 1,
        "default_args": {
            "owner": "core-data-platform",
            "retries": 3,
            "retry_delay": timedelta(minutes=5),
            "retry_exponential_backoff": True,
            "execution_timeout": timedelta(minutes=45),
            "sla": timedelta(hours=1),
        },
        "tasks": [
            "extract_incremental_to_bronze",  # Uses {{ data_interval_start }} .. {{ data_interval_end }}
            "validate_bronze_schema_and_dlq", # Routes bad rows to quarantine; fails if DLQ > 1%
            "stage_silver_partition",         # Write-Audit-Publish staging
            "audit_silver_quality_gates",     # Row count, uniqueness, financial reconciliation
            "publish_silver_partition",       # Atomic swap / MERGE into production table
        ],
    }
```

**مقایسه سریع Airflow و Dagster:**
- **Apache Airflow:** زمان‌بند تسک‌محور با اکوسیستم گسترده Providerها؛ ایده‌آل برای ارکستراسیون موتورهای بیرونی ناهمگن (Spark, dbt, Snowflake, K8sPodOperator).
- **Dagster:** دارایی‌محور (Software-Defined Assets)؛ ردیابی خودکار Lineage، وضعیت پارتیشن‌ها و تازگی دارایی‌ها با تجربه تست محلی قوی‌تر.

---

## ۶. اشتباهات و دام‌های رایج

۱. **استفاده از `datetime.now()` درون تسک‌های DAG:** تکیه بر ساعت لحظه‌ای سیستم به جای پنجره منطقی زمان‌بند (`data_interval_start` / `data_interval_end`) امکان Backfill تاریخی را از بین می‌برد.
۲. **رها کردن Replication Slotهای PostgreSQL بدون پایش در CDC:** اگر کانکتور Debezium به مدت ۴۸ ساعت متوقف شود و Slot باز بماند، PostgreSQL فایل‌های WAL را نگه می‌دارد تا دیسک دیتابیس اصلی پر شده و سرویس عملیاتی از کار بیفتد! همیشه `max_slot_wal_keep_size` را تنظیم کرده و روی Lag هشدار بگذارید.
۳. **حفره‌های Watermark مبتنی بر Timestamp:** کوئری `WHERE updated_at > :watermark` تراکنش‌های در حال اجرا و Commitنشده‌ای را که زمانشان زودتر ثبت شده از دست می‌دهد. از پنجره همپوشانی رو به عقب (مثلاً `watermark - 5 minutes`) به همراه Deduplication پایین‌دستی یا CDC مبتنی بر لاگ استفاده کنید.
۴. **حذف بی‌صدا و بدون ردپای رکوردهای معیوب:** دور انداختن پیام‌های خراب بدون ثبت در DLQ باعث مغایرت‌های مالی دائمی می‌شود که بعداً قابل ردیابی نیستند.

---

## ۷. تمرین عملی: دریافت ایدمپوتنت با DLQ و بازپخش

مثال ETL و کیفیت داده مخزن را اجرا کنید:

```bash
python examples/001_etl_pipeline_and_data_quality.py
```

در شل‌های خودکار ویندوز:

```powershell
cmd /c python examples/001_etl_pipeline_and_data_quality.py
```

**تکلیف شما:**
۱. نحوه جداسازی رکوردهای معتبر از رکوردهای قرنطینه‌شده را در [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py) بررسی کنید.
۲. یک فایل **چک‌پوینت Watermark شبیه‌سازی‌شده** (`checkpoint.json`) اضافه کنید که بیشترین `event_ts` پردازش‌شده را به همراه پنجره همپوشانی ۵ دقیقه‌ای ذخیره کند.
۳. یک رکورد **رانش اسکیما** (فیلد اضافی غیرمنتظره `promo_code` و یک مقدار غیرعددی برای `amount`) تزریق کنید و اثبات نمایید:
   - فیلدهای افزایشی بدون کرش‌کردن حفظ می‌شوند.
   - رکوردهای معیوب همراه با `error_reason` صریح به DLQ هدایت می‌شوند.
   - اجرای دوگانه همان پنجره تاریخی هیچ رکورد تکراری در خروجی نهایی ایجاد نمی‌کند.

**معیارهای پذیرش:**
- اجرای مجدد یک پنجره Backfill کاملاً ایدمپوتنت باشد (هش خروجی و تعداد ردیف کاملاً برابر).
- صف DLQ صددرصد رکوردهای نامعتبر را همراه با محتوای خام و دلیل خطا ثبت کند.
- اگر نسبت DLQ از آستانه قابل پیکربندی (مثلاً `10%`) فراتر رود، خط لوله با کد خروجی غیرصفر متوقف شود.

---

## ۸. مستندات رسمی و منابع

- [Debezium Documentation — Outbox Event Router & PostgreSQL Connector](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Apache Airflow Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Dagster Software-Defined Assets Guide](https://docs.dagster.io/concepts/assets/software-defined-assets)
- [Write-Audit-Publish (WAP) Pattern — Apache Iceberg / Nessie](https://iceberg.apache.org/docs/latest/branching/)

---

**مسیر مطالعه:** [قبلی: فصل ۰۰۴ — کاوش عمیق SQL تحلیلی](../004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_Persian.md) | [بعدی: فصل ۰۰۶ — سیستم‌های توزیع‌شده برای مهندسان داده](../006_Distributed_Systems_for_Data_Engineers/006_Distributed_Systems_for_Data_Engineers_Persian.md)

</div>
