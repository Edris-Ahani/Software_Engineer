<div dir="rtl">

# فصل ۰۱۴: کیفیت، قابلیت اطمینان و حاکمیت داده

> **ناوبری:** [English Version (نسخه انگلیسی)](./014_Data_Quality_Reliability_and_Governance_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرای آزمایشگاه](../RUNNING_Persian.md)

---

## اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل، شما قادر خواهید بود:
- **شش بُعد کیفیت داده** (کامل‌بودن، دقت، سازگاری، یکتایی، به‌هنگام‌بودن/تازگی و اعتبار) را به‌صورت آزمون‌های خودکار در پایپ‌لاین‌های دسته‌ای و جریانی عملیاتی کنید.
- **قراردادهای داده (Data Contracts)** نسخه‌بندی‌شده شامل اسکیمای ساختاری، قیود معنایی، مالکیت و SLAهای تازگی/کامل‌بودن تدوین کنید.
- **دروازه‌های اعتبارسنجی پیش‌دستانه (Shift-Left Validation Gates)** را با ابزارهایی نظیر Great Expectations، Soda، آزمون‌های dbt یا اعتبارسنج‌های اختصاصی همراه با جریان **قرنطینه / صف پیام‌های مرده (DLQ)** و بازپخش (Replay) پیاده‌سازی نمایید.
- **مدارشکن‌ها (Circuit Breakers)** و الگوی Write-Audit-Publish (WAP) را برای توقف داده‌های مخرب پیش از مسموم کردن داشبوردهای مدیریتی و مخازن ویژگی یادگیری ماشین طراحی کنید.
- **تطبیق داده (Data Reconciliation)** سرتاسری (شمارش سطرها، چک‌سام‌های رمزنگاری‌شده و برابری تجمیع‌ها) را میان سیستم‌های OLTP مبدا و مخازن تحلیلی اجرا کنید.
- **شجره‌نامه داده (Data Lineage)**، **کاتالوگ داده** و **حاکمیت امنیت/PII** شامل ماسک‌گذاری، هش امن، RBAC و حق فراموش‌شدن GDPR در سیستم‌های فقط-افزودنی را پیاده‌سازی کنید.

### پیش‌نیازها
- آشنایی با پایپ‌لاین‌های ETL/ELT، رجیستری اسکیما و الگوهای جداول تحلیلی (فصول ۰۰۴ تا ۰۱۳).
- فایل مرجع محیط کار: [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py).

---

## مفاهیم کلیدی و سازوکارهای درونی

### ۱. شش بُعد کیفیت داده در محیط پروداکشن
خرابی خاموش داده (Silent Data Corruption) بسیار خطرناک‌تر از کرش کردن یک پایپ‌لاین است؛ کرش بلافاصله هشدار تولید می‌کند، اما تکرار خاموش رکوردهای فروش می‌تواند تصمیمات مالی چند هفته را منحرف کند.

| بُعد کیفیت | تعریف | بررسی خودکار در پروداکشن | الگوی رایج خطا |
| :--- | :--- | :--- | :--- |
| **کامل‌بودن (Completeness)** | حضور فیلدهای اجباری و حجم مورد انتظار رکوردها | `null_ratio < 0.001`؛ حجم روزانه در بازه $\pm 3\sigma$ | حذف فیلد توسط سرویس مبدا یا توقف ارسال |
| **دقت (Accuracy)** | تطابق مقادیر با واقعیت بیرونی و منبع مرجع | تطبیق متقابل با دفتر کل درگاه پرداخت | باگ تبدیل ارز یا اشتباه واحد (`cents` در برابر `USD`) |
| **سازگاری (Consistency)** | هم‌خوانی میان جداول و نماهای مشتق‌شده | یکپارچگی کلید خارجی؛ `sum(line_items) == order_total` | نوشتن ناقص یا ناهمگامی جداول بُعد |
| **یکتایی (Uniqueness)** | نبودن رکوردهای تکراری ناخواسته | `COUNT(*) == COUNT(DISTINCT event_id)` در هر پارتیشن | تحویل مجدد At-Least-Once در Kafka بدون حذف تکرار |
| **تازگی (Timeliness / Freshness)** | رسیدن داده در بازه زمانی SLA توافق‌شده | `now() - max(event_time) < 5 minutes` | جهش Consumer Lag یا گیر کردن تسک Airflow |
| **اعتبار (Validity)** | انطباق با قواعد دامنه، نوع داده و فرمت‌ها | Regex، مقادیر مجاز Enum، بازه‌های عددی (`amount >= 0`) | تاخیر منفی یا کد ارز نامعتبر ISO-4217 |

### ۲. قراردادهای داده (Data Contracts: اسکیما + معنا + SLA)
**قرارداد داده** یک توافق‌نامه قابل اجرای ماشینی بین تولیدکننده داده (تیم مهندسی نرم‌افزار) و مصرف‌کنندگان پایین‌دست (تیم‌های داده و ML) است. برخلاف اسکیمای صرف که تنها نوع داده‌ها را بررسی می‌کند، قرارداد شامل چهار بخش است:
1. **اسکیمای ساختاری:** نام فیلدها، نوع داده دقیق، قابلیت Null و قواعد سازگاری رو به عقب (Avro / Protobuf / JSON Schema).
2. **قیود معنایی:** قوانین کسب‌وکار (`net_amount <= gross_amount`، گذارهای مجاز وضعیت، برچسب‌های محرمانگی PII).
3. **SLAهای عملیاتی:** دسترس‌پذیری (۹۹.۹٪)، تازگی (`p99 < 2 min`)، بازه حجم مورد انتظار و پنجره اطلاع‌رسانی تغییرات ناسازگار (مثلاً ۳۰ روز).
4. **مالکیت و پاسخ‌گویی:** تیم مالک، کانال Slack/PagerDuty و مخزن Git صاحب قرارداد.

### ۳. دروازه‌های اعتبارسنجی، قرنطینه/DLQ و مدارشکن‌ها
پایپ‌لاین‌های پروداکشن **قرنطینه در سطح رکورد** (ادامه پردازش رکوردهای سالم و جداسازی رکوردهای معیوب) را با **مدارشکن در سطح دسته/پنجره** (توقف انتشار در صورت عبور نرخ خطا از آستانه بحرانی) ترکیب می‌کنند:

```text
+-------------------+     +------------------------------+     +----------------------------+
| Upstream Producer | --> | Shift-Left Validation Gate   | --> | Staging / Branch Table     |
| (CI Contract Test)|     | (Schema + Domain + PII Rules)|     | (Unpublished Snapshot)     |
+-------------------+     +--------------+---------------+     +-------------+--------------+
                                         |                                   |
                         Invalid Records |                   Circuit Breaker | (Audit Gate:
                         (Per-Record)    v                   Error Rate < 1% |  Row Parity,
                          +----------------------------+     Freshness OK)   |  No Dupes)
                          | Quarantine / DLQ Store     |                     v
                          | (Payload + Error Metadata  |          +----------+-----------+
                          |  + Schema Version + Offset)|          | Pass?                |
                          +--------------+-------------+          +----+------------+----+
                                         |                             | YES        | NO
                               Fix Bug & | Replay CLI                  v            v
                                         |                    +--------------+  +------------------+
                                         +------------------> | Atomic Swap  |  | Abort & Alert    |
                                                              | Production   |  | (Zero Poisoning) |
                                                              +--------------+  +------------------+
```

**انتخاب چارچوب اعتبارسنجی مناسب:**
- **Great Expectations / Soda Core:** مجموعه قواعد اعلانی غنی، تولید گزارش‌های خودکار و تشخیص ناهنجاری برای انبارهای داده و لیک‌هاوس‌های دسته‌ای.
- **آزمون‌های dbt (`not_null`، `unique`، `relationships`، `dbt-expectations`):** ایده‌آل برای لایه‌های تبدیل SQL (Silver به Gold) با یکپارچگی بومی شجره‌نامه.
- **اعتبارسنج‌های درون‌فرایندی (Pydantic / Pandera / Flink ProcessFunction):** ضروری برای پایپ‌لاین‌های جریانی زیرثانیه‌ای که ابزارهای بیرونی در آن‌ها تاخیر غیرقابل قبول ایجاد می‌کنند.

### ۴. الگوهای تطبیق داده (Data Reconciliation)
حتی با عبور از آزمون‌های اسکیما، افت خاموش رکوردها در گذرهای شبکه رخ می‌دهد. مهندسان ارشد داده جاب‌های خودکار تطبیق را در مرزهای پایپ‌لاین اجرا می‌کنند:
- **سطح ۱ — برابری شمارش:** مقایسه `COUNT(*)` و `COUNT(DISTINCT business_key)` به ازای هر پنجره زمانی میان مبدا OLTP و مقصد تحلیلی.
- **سطح ۲ — برابری تجمیع‌ها:** مقایسه `SUM(amount_cents)`، `MIN(ts)` و `MAX(ts)` به تفکیک تاریخ کسب‌وکار و ارز.
- **سطح ۳ — مقایسه هش سطری:** محاسبه هش قطعی `SHA256` یا `xxHash64` برای هر سطر و تجمیع XOR روی پارتیشن (`bitXor(cityHash64(*))`) برای یافتن کلیدهای دقیق گمشده یا تغییریافته در زمان $O(N)$.

### ۵. شجره‌نامه داده، کاتالوگ‌ها و حاکمیت PII / GDPR
- **شجره‌نامه داده (OpenLineage / Marquez / DataHub / OpenMetadata):** وابستگی‌ها را در **سطح جدول** و **سطح ستون** از تاپیک‌های Kafka تا جاب‌های Flink/dbt و داشبوردهای BI ردیابی می‌کند؛ حیاتی برای تحلیل دامنه اثر (Blast Radius) پیش از تغییر اسکیما و عیب‌یابی سریع حوادث.
- **امنیت و کنترل دسترسی:** اعمال **RBAC** (مبتنی بر نقش) و **ABAC** (مبتنی بر برچسب) از طریق سیاست‌های ماسک‌گذاری (`pii_email`، `pii_ssn`) تا تحلیل‌گران تنها هش ماسک‌شده ببینند و نقش‌های مجاز انطباق به متن اصلی دسترسی داشته باشند.
- **حق فراموش‌شدن GDPR در سیستم‌های فقط-افزودنی:** حذف رکورد یک کاربر در لاگ‌های تغییرناپذیر Kafka و فایل‌های چندترابایتی Parquet/ClickHouse بسیار پرهزینه است. راهکار استاندارد **خردکردن رمزنگاری (Crypto-Shredding)** است:
  1. ستون‌های PII هر کاربر را با یک کلید رمزنگاری اختصاصی همان کاربر (DEK) که در مخزن کلید مجزا (`user_key_vault`) نگهداری می‌شود رمزنگاری کنید.
  2. متن‌های رمزنگاری‌شده را در لاگ‌های append-only و پارتیشن‌های تاریخی Parquet ذخیره کنید.
  3. هنگام دریافت درخواست حذف GDPR، **کلید DEK آن کاربر را به‌طور دائم حذف کنید** (و در کنار آن عملیات حذف/Compaction ناهمگام را روی جداول داغ Lakehouse اجرا نمایید). تمامی بکاپ‌ها و لاگ‌های تاریخی بلافاصله از نظر رمزنگاری غیرقابل خواندن می‌شوند.

---

## مثال‌ها و پیکربندی‌های پروداکشن

### ۱. تعریف قرارداد داده (YAML)
```yaml
# contracts/orders_v2.contract.yaml
contract_id: "orders.checkout_completed"
version: "2.1.0"
owner:
  team: "payments-platform"
  slack: "#payments-data-oncall"
sla:
  freshness_p99_seconds: 120
  availability_percent: 99.9
  max_quarantine_rate_percent: 0.5
schema:
  format: "json_schema"
  compatibility: "BACKWARD"
  fields:
    - name: "event_id"
      type: "string"
      nullable: false
      unique: true
    - name: "customer_email"
      type: "string"
      classification: "PII_DIRECT"
      masking_policy: "sha256_salted"
    - name: "gross_amount_cents"
      type: "integer"
      constraints: { min: 1, max: 100000000 }
    - name: "currency"
      type: "string"
      allowed_values: ["USD", "EUR", "GBP"]
quality_gates:
  circuit_breaker:
    halt_on_quarantine_ratio_above: 0.01
    halt_on_volume_drop_percent_below: 50
```

### ۲. دروازه اعتبارسنجی، قرنطینه DLQ و مدارشکن (پایتون)
این الگوی پروداکشن هم‌راستا با [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py) بوده و اعتبارسنجی سخت‌گیرانه، متادیتای ساختاریافته DLQ، شبه‌ناشناس‌سازی PII و مدارشکن را پیاده‌سازی می‌کند:

```python
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any

VALID_CURRENCIES = {"USD", "EUR", "GBP"}
MAX_QUARANTINE_RATIO = 0.01


@dataclass(frozen=True)
class ValidationResult:
    valid_records: list[dict[str, Any]]
    dlq_records: list[dict[str, Any]]
    quarantine_ratio: float


def hash_pii(value: str, salt: str) -> str:
    """Return deterministic salted SHA-256 hash for PII pseudonymization."""
    return hashlib.sha256(f"{salt}:{value.strip().lower()}".encode("utf-8")).hexdigest()


def validate_and_partition_batch(
    raw_batch: list[dict[str, Any]],
    pii_salt: str,
    contract_version: str = "2.1.0",
) -> ValidationResult:
    """Validate batch records, route failures to DLQ, and trigger circuit breaker."""
    valid_records: list[dict[str, Any]] = []
    dlq_records: list[dict[str, Any]] = []
    seen_event_ids: set[str] = set()

    for idx, record in enumerate(raw_batch):
        errors: list[str] = []
        event_id = record.get("event_id")
        amount = record.get("gross_amount_cents")
        currency = record.get("currency")
        email = record.get("customer_email")

        if not isinstance(event_id, str) or not event_id:
            errors.append("MISSING_EVENT_ID")
        elif event_id in seen_event_ids:
            errors.append("DUPLICATE_EVENT_ID")

        if not isinstance(amount, int) or amount <= 0:
            errors.append("INVALID_GROSS_AMOUNT")

        if currency not in VALID_CURRENCIES:
            errors.append(f"UNSUPPORTED_CURRENCY:{currency}")

        if not isinstance(email, str) or "@" not in email:
            errors.append("INVALID_EMAIL")

        if errors:
            dlq_records.append(
                {
                    "failed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "contract_version": contract_version,
                    "batch_index": idx,
                    "error_codes": errors,
                    "raw_payload": json.dumps(record, sort_keys=True),
                }
            )
            continue

        seen_event_ids.add(event_id)
        sanitized = dict(record)
        sanitized["customer_email_hash"] = hash_pii(email, pii_salt)
        sanitized.pop("customer_email", None)
        valid_records.append(sanitized)

    total = max(len(raw_batch), 1)
    quarantine_ratio = len(dlq_records) / total

    # Circuit breaker: stop promotion before bad upstream release poisons Gold tables
    if quarantine_ratio > MAX_QUARANTINE_RATIO:
        raise RuntimeError(
            f"Circuit breaker tripped: quarantine_ratio={quarantine_ratio:.4f} "
            f"exceeds threshold {MAX_QUARANTINE_RATIO:.4f}"
        )

    return ValidationResult(valid_records, dlq_records, quarantine_ratio)
```

### ۳. کوئری خودکار تطبیق داده میان مبدا و مقصد (SQL)
```sql
-- Daily aggregate & hash parity check between OLTP mirror and Gold warehouse table
WITH source_agg AS (
    SELECT
        DATE(created_at) AS business_date,
        currency,
        COUNT(*) AS row_count,
        SUM(gross_amount_cents) AS total_amount_cents
    FROM oltp_replica.orders
    WHERE created_at >= CURRENT_DATE - INTERVAL '1 day'
      AND created_at < CURRENT_DATE
    GROUP BY 1, 2
),
target_agg AS (
    SELECT
        DATE(created_at) AS business_date,
        currency,
        COUNT(*) AS row_count,
        SUM(gross_amount_cents) AS total_amount_cents
    FROM gold.fct_orders
    WHERE created_at >= CURRENT_DATE - INTERVAL '1 day'
      AND created_at < CURRENT_DATE
    GROUP BY 1, 2
)
SELECT
    COALESCE(s.business_date, t.business_date) AS business_date,
    COALESCE(s.currency, t.currency) AS currency,
    COALESCE(s.row_count, 0) - COALESCE(t.row_count, 0) AS row_diff,
    COALESCE(s.total_amount_cents, 0) - COALESCE(t.total_amount_cents, 0) AS amount_diff
FROM source_agg s
FULL OUTER JOIN target_agg t
    ON s.business_date = t.business_date AND s.currency = t.currency
WHERE COALESCE(s.row_count, 0) <> COALESCE(t.row_count, 0)
   OR COALESCE(s.total_amount_cents, 0) <> COALESCE(t.total_amount_cents, 0);
```

---

## اشتباهات رایج و تله‌های عملیاتی

1. **قبرستان‌های DLQ (صف‌های فقط-نوشتنی):** فرستادن رکوردهای معیوب به DLQ بدون پایش نرخ رشد آن، ثبت نسخه اسکیما/دلیل خطا و ساخت ابزار **بازپخش خودکار (Replay CLI)** صرفاً از دست رفتن داده را پنهان می‌کند.
2. **هش کردن بدون نمک (Unsalted) داده‌های PII:** شماره تلفن و ایمیل‌های رایج با جداول Rainbow به‌سادگی برگردانده می‌شوند. همیشه از `HMAC-SHA256` با کلیدهای چرخشی تحت KMS یا خزانه Tokenization استفاده کنید.
3. **خستگی هشدار (Alert Fatigue) به دلیل آستانه‌های ایستا:** تنظیم هشدار برای هر رکورد خراب یا شرط ثابت `row_count > 10000` باعث هشدارهای کاذب آخر هفته و بی‌توجهی مهندسان می‌شود. از خطوط پایه فصلی و سطح‌بندی هشدار (Warning در برابر توقف Circuit Breaker) استفاده کنید.
4. **اعتبارسنجی صرفاً در لایه Gold:** کشف داده‌های خراب پس از چند ساعت اجرای Spark/dbt منابع پردازشی را هدر داده و لایه Silver را آلوده می‌کند. همیشه اعتبارسنجی را به سمت چپ (CI تولیدکننده و ورود لایه Bronze) منتقل کنید.
5. **نبود استراتژی بازپخش تکرارپذیر (Idempotent Replay):** بازپخش رکوردهای اصلاح‌شده DLQ بدون کلید حذف تکرار (`event_id`) یا عملیات `MERGE` باعث دو برابر شدن متریک‌های پایین‌دست می‌شود.
6. **غفلت از انحراف معنایی (Semantic Drift):** تغییر واحد `amount` از دلار به سنت از تمامی آزمون‌های نوع داده JSON Schema (`integer`) عبور می‌کند، اما درآمد را ۱۰۰ برابر نشان می‌دهد. آزمون اسکیما را با کنترل بازه‌های آماری ترکیب کنید.

---

## تمرین عملی

### هدف
توسعه پایپ‌لاین کیفیت داده در [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py) با افزودن جریان بازپخش DLQ، مدارشکن و بررسی تطبیق داده.

### مراحل انجام
1. فایل [`../examples/001_etl_pipeline_and_data_quality.py`](../examples/001_etl_pipeline_and_data_quality.py) را اجرا کرده و خروجی رکوردهای معتبر و قرنطینه‌شده را بررسی کنید.
2. یک **اعتبارسنج قرارداد داده** اضافه کنید که یکتایی `event_id` در دسته، غیرخالی بودن، فهرست مجاز ارز، غیرمنفی بودن مبلغ و ماسک‌گذاری PII با `HMAC-SHA256` را اعمال کند.
3. یک **مدارشکن (Circuit Breaker)** پیاده‌سازی کنید که در صورت عبور نسبت رکوردهای نامعتبر از `5%`، انتشار به فایل/جدول مقصد را متوقف کرده و نسخه سالم قبلی را دست‌نخورده نگه دارد (الگوی Write-Audit-Publish).
4. یک **اسکریپت بازپخش DLQ** بنویسید که رکوردهای قرنطینه را خوانده، تبدیل اصلاحی اعمال کند (مثلاً نرمال‌سازی `"usd"` به `"USD"`)، دوباره اعتبارسنجی کرده و به‌صورت تکرارپذیر بدون ایجاد رکورد تکراری در مقصد ادغام نماید.
5. یک **بررسی تطبیق (Reconciliation)** پیاده‌سازی کنید که تساوی `source_count == valid_count + dlq_count` و برابری دقیق مجموع مبالغ را تایید کند.

### معیارهای پذیرش
- با تزریق ۱۰٪ رکورد معیوب، مدارشکن فعال شده و هیچ رکورد مخربی در خروجی منتشرشده نوشته نشود.
- هیچ فیلد PII به‌صورت متن ساده در خروجی منتشرشده یا لاگ‌های برنامه دیده نشود.
- اجرای دوباره‌ی اسکریپت بازپخش DLQ دقیقاً همان تعداد سطر را تولید کند (۱۰۰٪ Idempotent).
- گزارش تطبیق پس از بازپخش با کد خروج `0` و `row_diff == 0` پایان یابد.

---

## منابع و مستندات رسمی
- [Open Data Contract Standard (ODCS / Bitol)](https://bitol-io.github.io/open-data-contract-standard/)
- [Great Expectations Documentation](https://docs.greatexpectations.io/)
- [Soda Core & SodaCL Checks](https://docs.soda.io/soda-cl/soda-cl-overview.html)
- [dbt Data Tests & Contracts](https://docs.getdbt.com/docs/build/data-tests)
- [OpenLineage Specification](https://openlineage.io/docs/)
- [DataHub Metadata & Governance Platform](https://datahubproject.io/docs/)

---

> **فصل قبلی:** [فصل ۰۱۳: داده‌های تله‌متری و سری‌های زمانی در مقیاس بزرگ](../013_Large_Scale_Telemetry_and_Time_Series_Data/013_Large_Scale_Telemetry_and_Time_Series_Data_Persian.md) | **فصل بعدی:** [فصل ۰۱۵: معماری‌های Data Lakehouse](../015_Data_Lakehouse_Architectures/015_Data_Lakehouse_Architectures_Persian.md)

</div>
