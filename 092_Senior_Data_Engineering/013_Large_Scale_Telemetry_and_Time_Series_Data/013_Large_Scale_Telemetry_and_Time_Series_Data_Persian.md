<div dir="rtl">

# فصل ۰۱۳: داده‌های تله‌متری و سری‌های زمانی در مقیاس بزرگ

> **ناوبری:** [English Version (نسخه انگلیسی)](./013_Large_Scale_Telemetry_and_Time_Series_Data_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرای آزمایشگاه](../RUNNING_Persian.md)

---

## اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل، شما قادر خواهید بود:
- انواع بارهای کاری تله‌متری پرحجم (متریک‌ها، لاگ‌های ساختاریافته، ردیابی توزیع‌شده، کلیک‌استریم‌ها و حسگرهای اینترنت اشیا) را دسته‌بندی کرده و اسکیمای ذخیره‌سازی متناسب با الگوهای **فقط-افزودنی (Append-only)** طراحی کنید.
- مشکل **انفجار کاردینالیتی بالا (High-Cardinality Label Explosion)** را پیش از منجر شدن به خطاهای OOM، تورم ایندکس معکوس و افت شدید سرعت کوئری شناسایی و برطرف کنید.
- پایپ‌لاین‌های **نمونه‌برداری کاهشی چنددقتی (Multi-Resolution Downsampling)** در سطوح `1s -> 1m -> 1h -> 1d` را همراه با سیاست‌های نگهداری لایه‌ای و `TTL` خودکار معماری کنید.
- کدک‌های تخصصی فشرده‌سازی سری‌های زمانی (`Delta`، `DoubleDelta`، `Gorilla`، `T64`، `ZSTD`) را به‌درستی انتخاب و تنظیم کنید تا بدون افت سرعت اسکن، ۱۰ تا ۴۰ برابر صرفه‌جویی در فضا به دست آورید.
- رویدادهای **خارج از ترتیب (Out-of-Order)**، **دیررس (Late-Arriving)** و **اختلاف ساعت کلاینت‌ها (Clock Skew)** را به‌صورت قطعی در لایه‌های دریافت و تحلیل مدیریت کنید.
- موتورهای **ClickHouse**، **TimescaleDB**، **InfluxDB** و **Prometheus** را بر اساس تحمل کاردینالیتی، هم‌زمانی کوئری، افق نگهداری و هزینه عملیاتی ارزیابی و انتخاب کنید.

### پیش‌نیازها
- آشنایی با ذخیره‌سازی ستونی و مبانی MergeTree (فصل ۰۱۱) و ایندکس‌گذاری/پارتیشن‌بندی رابطه‌ای (فصل ۰۱۲).
- درک تفاوت زمان رویداد (`event_time`) و زمان پردازش (`processing_time`) در سیستم‌های جریانی.
- فایل‌های مرجع محیط کار: [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl) و [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql).

---

## مفاهیم کلیدی و سازوکارهای درونی

### ۱. شکل‌های داده تله‌متری و بارهای کاری Append-Only
پلتفرم‌های تله‌متری جریان‌های پیوسته و تغییرناپذیر (Immutable) از مشاهدات دارای برچسب زمانی را دریافت می‌کنند. برخلاف سیستم‌های OLTP که بر به‌روزرسانی‌های نقطه‌ای تصادفی متمرکز هستند، تله‌متری بیش از **۹۹٪ فقط-افزودنی** است، به شدت به بازه‌های زمانی اخیر متمایل است و از طریق اسکن بازه‌ای، تجمیع گروهی و محاسبه صدک‌ها (Percentiles) کوئری می‌شود.

| نوع داده | ساختار معمول رکورد | الگوی اصلی کوئری | ریسک کاردینالیتی | چالش ذخیره‌سازی |
| :--- | :--- | :--- | :--- | :--- |
| **متریک‌ها (Metrics)** | `(timestamp, metric_name, labels{}, float64)` | تجمیع در بازه‌های زمانی (`avg`, `p99`, `rate`) | **بسیار بالا** (برچسب‌های نامحدود) | مصرف حافظه RAM توسط ایندکس سری‌ها |
| **لاگ‌های ساختاریافته (Logs)** | رویدادهای JSON (`ts`, `service`, `level`, `msg`, `trace_id`) | جست‌وجوی متنی و کلیدواژه + گروه‌بندی خطاها | **بسیار شدید** (`request_id`, `user_id`) | حجم خام بسیار بالای بایت‌ها |
| **ردیابی توزیع‌شده (Traces)** | اسپن‌ها (`trace_id`, `span_id`, `parent_id`, `duration_us`) | جست‌وجوی نقطه‌ای با `trace_id` + نقشه حرارتی تاخیر | **بسیار شدید** (شناسه یکتا برای هر درخواست) | بازسازی درخت اسپن‌ها و Join آن‌ها |
| **کلیک‌استریم / رویداد محصول** | تعاملات کاربر (`event_ts`, `session_id`, `page`, `props`) | تحلیل قیف (Funnel)، نرخ بازگشت، DAU/MAU | **بالا** (`session_id`, `device_id`) | تغییر اسکیما و ورود دسته‌ای دیرهنگام موبایل |
| **حسگرهای IoT و صنعتی** | تله‌متری با فرکانس بالا (`device_id`, `ts`, `temp`, `rpm`) | تشخیص ناهنجاری، رول‌آپ و پایش تجهیزات | **متوسط تا بالا** (میلیون‌ها دستگاه) | رویدادهای خارج از ترتیب پس از همگام‌سازی آفلاین |

### ۲. مشکل کاردینالیتی بالا (انفجار برچسب‌ها)
در پایگاه‌داده‌های سری زمانی مبتنی بر ایندکس معکوس (مانند Prometheus یا موتورهای قدیمی‌تر TSM)، هر ترکیب یکتای `(metric_name, label_key=label_value)` یک **سری زمانی مستقل** در حافظه ایجاد می‌کند:

$$\text{Total Active Series} = \prod_{i=1}^{k} \text{Cardinality}(\text{label}_i)$$

اگر یک متریک دارای `100 service x 50 endpoint x 10 status_code x 1,000,000 user_id` باشد، ناگهان **۵۰ میلیارد سری** تولید می‌شود که بلافاصله منجر به **سرریز حافظه ایندکس**، بازیابی بسیار کند WAL و طوفان‌های Compaction می‌گردد.

**راهکارهای معماری:**
1. **بهداشت سخت‌گیرانه برچسب‌ها:** هرگز شناسه‌های نامحدود (`user_id`، `order_id`، `trace_id`، `ip_address`) را در برچسب‌های Prometheus قرار ندهید؛ این داده‌ها را به لاگ‌ها، تریس‌ها یا جداول ستونی عریض (مانند ClickHouse) هدایت کنید.
2. **مرتب‌سازی ستونی به جای ایندکس معکوس:** موتورهایی مانند ClickHouse با حذف نگاشت درونی هر سری در RAM و مرتب‌سازی بلوک‌ها روی دیسک با کلید اصلی درشت‌دانه (`ORDER BY (service_name, metric_name, toStartOfHour(event_time), event_time)`) میلیاردها شناسه یکتا را با مصرف RAM ثابت تحمل می‌کنند.
3. **پیش‌تجمیع و Exemplarها:** متریک‌ها را با کاردینالیتی پایین نگه دارید و تنها یک نمونه `trace_id` (به‌عنوان Exemplar) به سطل‌های هیستوگرام متصل کنید تا برای بررسی جزئیات به مخزن تریس‌ها متصل شوید.

### ۳. معماری Downsampling چنددقتی و سیاست‌های نگهداری لایه‌ای
نگهداری داده‌های خام ۱ ثانیه‌ای برای ۳ سال از نظر اقتصادی غیرقابل توجیه است و داشبوردهای چندماهه را کند می‌کند. پلتفرم‌های پروداکشن از **رول‌آپ‌های تدریجی** و **لایه‌های نگهداری مبتنی بر TTL** استفاده می‌کنند:

```text
+--------------------+     +-----------------------+     +-------------------------------------+
| Producers / Agents | --> | Kafka / Redpanda Bus  | --> | Raw Telemetry Table (1s granularity)|
| (OTel, IoT, SDKs)  |     | (Event-Time Stream)   |     | Hot NVMe | TTL: 7 days              |
+--------------------+     +-----------------------+     +------------------+------------------+
                                                                            |
                                           Materialized Views (Incremental) |
                        +---------------------------------------------------+------------------+
                        v                                                   v                  |
         +------------------------------+                   +-------------------------------+  |
         | Rollup 1m (AggregatingMT)    |                   | Rollup 1h (AggregatingMT)     |  |
         | Warm SSD | TTL: 90 days      |                   | Cold S3 / Object | TTL: 2 yrs |  |
         +------------------------------+                   +---------------+---------------+  |
                                                                            |                  |
                                                                            v                  |
                                                            +-------------------------------+  |
                                                            | Rollup 1d (Executive KPIs)    |  |
                                                            | Cold Object | TTL: 5+ yrs     |  |
                                                            +-------------------------------+  |
                                                                                               |
         [Bad / Corrupt / Future-Skewed Events] ---> Dead Letter Queue (DLQ) <-----------------+
```

> **قاعده حیاتی در رول‌آپ‌ها:** هرگز از میانگین‌های پیش‌محاسبه‌شده دوباره میانگین نگیرید (`avg(avg_1m)` زمانی که تعداد نمونه‌ها در بازه‌ها نابرابر است از نظر ریاضی غلط است). همیشه **وضعیت‌های تجمیع قابل جمع یا ادغام (Mergeable Aggregate States)** مانند `sum`، `count`، `min`، `max`، `uniqState` (HyperLogLog) و `quantileTDigestState` (DDSketch) را ذخیره کنید.

### ۴. کدک‌های تخصصی فشرده‌سازی سری‌های زمانی
فشرده‌سازهای عمومی (`LZ4`، `ZSTD`) برای رشته‌ها و JSON عالی هستند، اما برچسب‌های زمانی و مقادیر عددی حسگرها زمانی که با **زنجیره کدگذاری + فشرده‌سازی** ترکیب شوند، چندین برابر بهتر فشرده می‌شوند:

- **`Delta`:** تفاضل مقادیر متوالی ($v_i - v_{i-1}$) را ذخیره می‌کند؛ مناسب شمارنده‌های صعودی و برچسب‌های زمانی منظم.
- **`DoubleDelta`:** تفاضلِ تفاضل‌ها ($(v_i - v_{i-1}) - (v_{i-1} - v_{i-2})$) را ذخیره می‌کند. برای برچسب‌های زمانی با بازه ثابت (مثلاً هر ۱۰۰۰ میلی‌ثانیه)، مشتق دوم برابر `0` است و زمان‌های ۶۴ بیتی را به چند بیت در هر سطر کاهش می‌دهد.
- **`Gorilla` (کدگذاری XOR):** توسط پایگاه‌داده Gorilla فیسبوک برای اعداد اعشاری IEEE-754 معرفی شد. اعداد اعشاری متوالی (مثل بار CPU برابر `42.12` و `42.15`) در بیت‌های علامت، نما و بخش ابتدایی مانتیس یکسان‌اند؛ عمل XOR آن‌ها بیشتر صفر است و در حداقل بیت‌ها کد می‌شود.
- **`T64`:** تفاضل اعداد صحیح را در بلوک‌های ۶۴تایی با حذف صفرهای ابتدایی بسته‌بندی می‌کند و کاملاً سازگار با SIMD است.
- **کدک‌های زنجیره‌ای:** ترکیب کدگذارهای تخصصی با `ZSTD(1..3)` (مانند `CODEC(DoubleDelta, ZSTD(1))` برای زمان و `CODEC(Gorilla, ZSTD(1))` برای مقادیر اعشاری) معمولاً **۱۵ تا ۳۵ برابر فشرده‌سازی** را با حفظ سرعت بالای خواندن ارائه می‌دهد.

### ۵. رویدادهای خارج از ترتیب، دیررس و اختلاف ساعت (Clock Skew)
در سیستم‌های توزیع‌شده هرگز نمی‌توان تضمین کرد تولیدکنندگان داده، رویدادها را به ترتیب دقیق زمانی ارسال کنند:
- **تلاش‌های مجدد شبکه و بافر آفلاین موبایل** باعث ورود رویدادهای دیررس با تاخیر چند دقیقه تا چند روز می‌شوند.
- **اختلاف ساعت (Clock Skew)** ناشی از همگام نبودن NTP در دستگاه‌های IoT یا مرورگرها، رکوردهایی با زمان آینده یا گذشته دور تولید می‌کند.

**قواعد عملیاتی مدیریت در پروداکشن:**
1. **ذخیره دوگانه برچسب زمان:** همواره هر دو فیلد `event_time` (زمان وقوع رویداد) و `ingest_time` (زمان دریافت توسط سرور) را ذخیره کنید تا تاخیر دریافت و انحراف ساعت (`ingest_time - event_time`) قابل ممیزی باشد.
2. **قرنطینه برچسب‌های زمانی ناممکن:** رویدادهایی را که `event_time > ingest_time + 5 minutes` (زمان آینده) یا قدیمی‌تر از آستانه مجاز کسب‌وکار هستند رد یا به DLQ هدایت کنید.
3. **پارتیشن‌بندی ایمن بر اساس `event_time`:** دانه پارتیشن‌بندی را منطقی نگه دارید (روزانه `toYYYYMMDD` یا ماهانه `toYYYYMM`) تا رویدادهای دیررس باعث انفجار تعداد پارتیشن‌های فعال و خطای `Too many parts` نشوند.
4. **استفاده از Watermark + Allowed Lateness** در Flink (فصل ۰۱۰) و ادغام‌های تکرارپذیر `AggregatingMergeTree` در ClickHouse تا دسته‌های دیررس به‌طور خودکار در سطل‌های رول‌آپ ادغام شوند.

### ۶. مقایسه موتورها: ClickHouse در برابر TimescaleDB، InfluxDB و Prometheus

| معیار مقایسه | ClickHouse | TimescaleDB (PostgreSQL) | InfluxDB (v3 / IOx) | Prometheus |
| :--- | :--- | :--- | :--- | :--- |
| **موتور ذخیره‌سازی** | ستونی MergeTree + کدک‌های تخصصی | سطری Hypertables + فشرده‌سازی ستونی | Apache Arrow / Parquet روی Object Storage | بلوک‌های محلی TSDB + ایندکس معکوس |
| **تحمل کاردینالیتی بالا** | **عالی** (میلیاردها شناسه یکتا) | **خوب** (با تنظیم دقیق B-tree و segmentby) | **خوب** (نسخه v3 محدودیت TSM را حل کرده) | **ضعیف** (فقط برای متریک‌های عملیاتی کم‌کاردینالیتی) |
| **زبان کوئری** | SQL تحلیلی کامل + توابع سری زمانی | SQL کامل PostgreSQL + `time_bucket` و Join | SQL و InfluxQL | PromQL (تخصصی برای هشدار و نرخ‌ها) |
| **توان عملیاتی نوشتن** | میلیون‌ها سطر در ثانیه روی هر نود (دسته‌ای) | صدها هزار سطر در ثانیه | بالا (Arrow Flight / Line Protocol) | مبتنی بر Pull/Scrape (میلیون‌ها نمونه در ثانیه) |
| **بهترین کاربرد** | لاگ، تریس، کلیک‌استریم و متریک پرکاردینالیتی | اپلیکیشن‌های ترکیبی رابطه‌ای + سری زمانی | تحلیل اختصاصی IoT و تله‌متری لحظه‌ای | پایش زیرساخت/Kubernetes و Alerting لحظه‌ای |

---

## مثال‌ها و پیکربندی‌های پروداکشن

### ۱. بررسی نمونه رویداد تله‌متری
ساختار رویداد نمونه در [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl) شامل هر دو زمان رویداد و دریافت، متادیتای سرویس، مقدار عددی و شناسه‌های با کاردینالیتی بالاست:

```json
{
  "event_id": "evt-9f81a2c4",
  "event_time": "2026-03-14T10:15:02.120Z",
  "ingest_time": "2026-03-14T10:15:02.410Z",
  "tenant_id": "tenant_042",
  "service_name": "checkout-api",
  "region": "eu-central-1",
  "metric_name": "http_request_duration_ms",
  "metric_value": 142.75,
  "status_code": 200,
  "device_id": "dev-881293",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### ۲. اسکیمای تله‌متری ClickHouse با کدک‌ها، TTL و رول‌آپ ۱ دقیقه‌ای
این DDL پروداکشن هم‌راستا با [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql) بوده و ترتیب بهینه کلید اصلی، کدک‌های زنجیره‌ای، سیاست TTL و رول‌آپ افزایشی `AggregatingMergeTree` را نشان می‌دهد:

```sql
-- Raw high-granularity telemetry table (hot tier, 7-day retention)
CREATE TABLE IF NOT EXISTS telemetry.raw_events (
    event_id      String CODEC(ZSTD(1)),
    event_time    DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    ingest_time   DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    tenant_id     LowCardinality(String),
    service_name  LowCardinality(String),
    region        LowCardinality(String),
    metric_name   LowCardinality(String),
    metric_value  Float64 CODEC(Gorilla, ZSTD(1)),
    status_code   UInt16 CODEC(T64, ZSTD(1)),
    device_id     String CODEC(ZSTD(1)),
    trace_id      FixedString(32) CODEC(ZSTD(1))
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(event_time)
ORDER BY (tenant_id, service_name, metric_name, toStartOfHour(event_time), event_time)
TTL toDateTime(event_time) + INTERVAL 7 DAY DELETE
SETTINGS index_granularity = 8192, ttl_only_drop_parts = 1;

-- 1-minute downsampled rollup table (warm tier, 90-day retention)
CREATE TABLE IF NOT EXISTS telemetry.metrics_1m_rollup (
    bucket_1m        DateTime('UTC') CODEC(DoubleDelta, ZSTD(1)),
    tenant_id        LowCardinality(String),
    service_name     LowCardinality(String),
    metric_name      LowCardinality(String),
    sample_count     AggregateFunction(count, UInt64),
    value_sum        AggregateFunction(sum, Float64),
    value_min        AggregateFunction(min, Float64),
    value_max        AggregateFunction(max, Float64),
    p95_latency      AggregateFunction(quantileTDigest(0.95), Float64),
    unique_devices   AggregateFunction(uniqCombined, String)
)
ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(bucket_1m)
ORDER BY (tenant_id, service_name, metric_name, bucket_1m)
TTL bucket_1m + INTERVAL 90 DAY DELETE;

-- Materialized View triggered automatically on every inserted raw block
CREATE MATERIALIZED VIEW IF NOT EXISTS telemetry.mv_raw_to_1m_rollup
TO telemetry.metrics_1m_rollup AS
SELECT
    toStartOfMinute(event_time) AS bucket_1m,
    tenant_id,
    service_name,
    metric_name,
    countState(toUInt64(1)) AS sample_count,
    sumState(metric_value) AS value_sum,
    minState(metric_value) AS value_min,
    maxState(metric_value) AS value_max,
    quantileTDigestState(0.95)(metric_value) AS p95_latency,
    uniqCombinedState(device_id) AS unique_devices
FROM telemetry.raw_events
GROUP BY bucket_1m, tenant_id, service_name, metric_name;
```

### ۳. کوئری صحیح از رول‌آپ‌های ادغام‌پذیر و ممیزی اختلاف ساعت
```sql
-- Query 1-hour aggregates safely from the 1-minute rollup using *Merge combinators
SELECT
    toStartOfHour(bucket_1m) AS bucket_1h,
    service_name,
    countMerge(sample_count) AS total_requests,
    round(sumMerge(value_sum) / countMerge(sample_count), 2) AS exact_avg_ms,
    round(quantileTDigestMerge(0.95)(p95_latency), 2) AS approx_p95_ms,
    uniqCombinedMerge(unique_devices) AS active_devices
FROM telemetry.metrics_1m_rollup
WHERE tenant_id = 'tenant_042'
  AND metric_name = 'http_request_duration_ms'
  AND bucket_1m >= now() - INTERVAL 24 HOUR
GROUP BY bucket_1h, service_name
ORDER BY bucket_1h DESC;

-- Audit clock skew and late arrivals over the last hour
SELECT
    service_name,
    count() AS events,
    countIf(event_time > ingest_time + INTERVAL 5 SECOND) AS future_skewed_events,
    quantileExact(0.99)(dateDiff('millisecond', event_time, ingest_time)) AS p99_ingest_lag_ms
FROM telemetry.raw_events
WHERE ingest_time >= now() - INTERVAL 1 HOUR
GROUP BY service_name;
```

### ۴. بررسی نسبت فشرده‌سازی برای هر ستون
```sql
-- Verify codec effectiveness in production ClickHouse clusters
SELECT
    column,
    type,
    formatReadableSize(sum(column_data_uncompressed_bytes)) AS uncompressed,
    formatReadableSize(sum(column_data_compressed_bytes)) AS compressed,
    round(sum(column_data_uncompressed_bytes) / nullIf(sum(column_data_compressed_bytes), 0), 2) AS ratio
FROM system.parts_columns
WHERE database = 'telemetry' AND table = 'raw_events' AND active = 1
GROUP BY column, type
ORDER BY sum(column_data_compressed_bytes) DESC;
```

---

## اشتباهات رایج و تله‌های عملیاتی

1. **میانگین‌گیری از میانگین‌ها یا صدک‌ها در رول‌آپ‌ها:** اجرای `AVG(p95_1m)` روی خلاصه‌های ۱ دقیقه‌ای، محاسبات SLA را کاملاً غلط می‌کند. همیشه وضعیت‌های اسکچ ادغام‌پذیر (`quantileTDigestState`، `DDSketch` یا جفت `sum` و `count`) را نگه دارید.
2. **قرار دادن `event_time` در ابتدای کلید اصلی:** تنظیم `ORDER BY (event_time, service_name)` باعث می‌شود کوئری برای یک سرویس یا مشتری خاص مجبور به اسکن کل بازه زمانی شود. ستون‌های فیلتر با کاردینالیتی پایین تا متوسط را ابتدا و زمان را در انتها قرار دهید.
3. **پارتیشن‌بندی بیش از حد ریز (ساعتی یا به ازای هر مشتری):** ایجاد هزاران پارتیشن کوچک باعث خطای `Too many parts` و فشار شدید روی متادیتای ZooKeeper/Keeper می‌شود. پارتیشن‌بندی را روزانه یا ماهانه نگه دارید.
4. **درج تک‌سطری در موتورهای ستونی:** ارسال درخواست‌های HTTP `INSERT` به ازای هر رویداد منفرد، مکانیسم Merge در ClickHouse را فلج می‌کند. همواره داده‌ها را در دسته‌های ۱۰,۰۰۰ تا ۱۰۰,۰۰۰ سطری درج کنید (یا `async_insert=1` را با تایم‌اوت کنترل‌شده فعال کنید).
5. **فراموش کردن `ttl_only_drop_parts = 1`:** بدون حذف در سطح پارت کامل، ClickHouse برای حذف سطرهای منقضی‌شده مجبور به بازنویسی بلوک‌ها و ایجاد جهش سنگین I/O می‌شود. دانه پارتیشن را با پنجره انقضای TTL هم‌تراز کنید.
6. **برچسب‌های نامحدود در Prometheus:** قرار دادن `customer_id` یا مسیر URL حاوی UUID در برچسب‌های Prometheus به‌سرعت RAM را پر کرده و کل سیستم هشداردهی کلاستر را از کار می‌اندازد.

---

## تمرین عملی

### هدف
پیاده‌سازی، بارگذاری و بنچمارک یک پایپ‌لاین دریافت و رول‌آپ چندلایه تله‌متری با استفاده از [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql) و [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl).

### مراحل انجام
1. سرویس‌های آزمایشگاه را راه‌اندازی کنید (مطابق [`../RUNNING_Persian.md`](../RUNNING_Persian.md)) و اسکریپت [`../lab/clickhouse/001_init_telemetry.sql`](../lab/clickhouse/001_init_telemetry.sql) را اجرا نمایید.
2. یک اسکریپت پایتون کوتاه بنویسید که ۲۰۰,۰۰۰ رویداد مصنوعی مطابق ساختار [`../examples/data/sample_telemetry_events.jsonl`](../examples/data/sample_telemetry_events.jsonl) تولید کند — شامل ۲٪ رویداد دیررس (با تاخیر ۳۰ دقیقه) و ۰.۵٪ رویداد با ساعت جلوتر از زمان حال (`+10 minutes`) — و آن‌ها را در دسته‌های ۲۰,۰۰۰ سطری درج کند.
3. یک جدول رول‌آپ ساعتی (`telemetry.metrics_1h_rollup`) و Materialized View پایین‌دست `telemetry.metrics_1m_rollup` با ترکیب‌کننده‌های `*MergeState` اضافه کنید.
4. نسبت فشرده‌سازی را بین حالت پیش‌فرض `LZ4` و `DoubleDelta/Gorilla + ZSTD(1)` از طریق جدول `system.parts_columns` مقایسه کنید.
5. کوئری ممیزی بنویسید که رکوردهای با زمان آینده را جدا کرده و دقت `exact_avg_ms` را بین `raw_events` و `metrics_1m_rollup` مقایسه کند.

### معیارهای پذیرش
- درج دسته‌ای ۲۰۰,۰۰۰ سطر در کمتر از ۵ ثانیه و بدون هیچ‌گونه هشدار `Too many parts` انجام شود.
- ستون `event_time` با `CODEC(DoubleDelta, ZSTD(1))` حداقل **۱۰ برابر** نسبت فشرده‌سازی داشته باشد.
- اختلاف بین `avg(metric_value)` در جدول `raw_events` و `sumMerge(value_sum) / countMerge(sample_count)` در `metrics_1m_rollup` کمتر از `0.0001` باشد.
- کوئری ممیزی اختلاف ساعت، ۱۰۰٪ رکوردهای تزریق‌شده با زمان آینده را دقیقاً شناسایی کند.

---

## منابع و مستندات رسمی
- [ClickHouse Column Compression Codecs](https://clickhouse.com/docs/en/sql-reference/statements/create/table#column_compression_codec)
- [ClickHouse TTL for Columns and Tables](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/mergetree#table_engine-mergetree-ttl)
- [ClickHouse AggregatingMergeTree & Materialized Views](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/aggregatingmergetree)
- [TimescaleDB Hypertables & Continuous Aggregates](https://docs.timescale.com/use-timescale/latest/continuous-aggregates/)
- [Prometheus Metric and Label Naming Best Practices](https://prometheus.io/docs/practices/naming/)
- [Facebook Gorilla: A Fast, Scalable, In-Memory Time Series Database (VLDB Paper)](https://www.vldb.org/pvldb/vol8/p1816-teller.pdf)

---

> **فصل قبلی:** [فصل ۰۱۲: PostgreSQL و SQL Server در پلتفرم‌های داده](../012_PostgreSQL_and_SQL_Server_in_Data_Platforms/012_PostgreSQL_and_SQL_Server_in_Data_Platforms_Persian.md) | **فصل بعدی:** [فصل ۰۱۴: کیفیت، قابلیت اطمینان و حاکمیت داده](../014_Data_Quality_Reliability_and_Governance/014_Data_Quality_Reliability_and_Governance_Persian.md)

</div>
