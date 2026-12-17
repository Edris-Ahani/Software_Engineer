<div dir="rtl">

# فصل ۰۱۰ — Apache Flink و پردازش جریانی حالت‌دار (Stateful Stream Processing)

> **مسیرنما:** [English](./010_Apache_Flink_and_Stream_Processing_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل قادر خواهید بود:
- **پردازش جریانی واقعی رویدادبه‌رویداد** (Apache Flink) را در برابر **پردازش Micro-Batch** (Spark Structured Streaming) از نظر تاخیر، مقیاس‌پذیری State و دقت زمان رویداد مقایسه کنید.
- Jobهای Flink را با درک دقیق **JobManager، TaskManagers، Task Slots، Parallelism، Operator Chaining و Network Buffers** معماری کنید.
- وضعیت کلیدبندی‌شده بزرگ (`ValueState`، `ListState`، `MapState`) را با انتخاب درست بین `HashMapStateBackend` و `EmbeddedRocksDBStateBackend` و تنظیم **State TTL** مدیریت کنید.
- مفاهیم **Event Time در برابر Processing Time**، **Watermarkها** (بی‌نظمی کران‌دار و پارتیشن‌های بیکار)، **انواع پنجره‌ها**، **Triggerها**، **Allowed Lateness و Side Outputs**، و **Joinهای جریانی** (Interval و Temporal Join) را مسلط شوید.
- **Checkpointها** (موانع Chandy-Lamport، حالت Aligned در برابر Unaligned) و **Savepointها** را پیکربندی کرده، **Exactly-Once سرتاسری** با کافکا برقرار کنید و **Backpressure** را عیب‌یابی کنید.

### پیش‌نیازها
- آشنایی با پارتیشن‌بندی و اسکیماهای Kafka/Redpanda از [فصل ۰۰۸](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_Persian.md) و [فصل ۰۰۹](../009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_Persian.md).

---

## ۲. مفاهیم بنیادی و سازوکار داخلی

### ۲.۱ پردازش جریانی واقعی در برابر Micro-Batch

| معیار | Apache Flink (Streaming بومی) | Spark Structured Streaming (Micro-Batch) |
| :--- | :--- | :--- |
| **مدل اجرایی** | عملگرهای دائمی و پیوسته؛ پردازش هر رویداد به محض ورود. | تقسیم جریان به Jobهای کوچک Batch دوره‌ای. |
| **تاخیر متداول** | چند میلی‌ثانیه تا ده‌ها میلی‌ثانیه (`10–100 ms`). | صدها میلی‌ثانیه تا چند ثانیه (`0.5–5 s`). |
| **مدیریت State** | چک‌پوینت‌های افزایشی RocksDB محلی؛ مقیاس تا چندین ترابایت State. | ذخیره State در هر Micro-Batch؛ ضعیف‌تر برای تایمرهای پیچیده و CEP. |
| **زمان رویداد و Joinها** | Watermark دقیق، تایمر به ازای کلید، ProcessFunction و CEP بومی. | پشتیبانی می‌شود اما با مرزهای درشت‌تر Micro-Batch. |

### ۲.۲ معماری زمان اجرا: JobManager، TaskManagers، Slots و Chaining
- **JobManager:** هماهنگ‌کننده اجرای توزیع‌شده شامل `Dispatcher`، `ResourceManager` و یک `JobMaster` برای هر Job (زمان‌بندی، هماهنگی Checkpoint و بازیابی خطا).
- **TaskManagers:** فرآیندهای JVM کارگر که زیرتکلیف‌های عملگرها را درون **Task Slots** (برش‌های حافظه مجزا در یک JVM) اجرا می‌کنند.
- **Parallelism و Operator Chaining:** هر عملگر به `P` زیرتکلیف موازی تقسیم می‌شود. Flink به‌طور خودکار عملگرهای متوالی `1-to-1` (مثل `Source -> Map -> Filter`) را در یک نخ واحد زنجیره (Chain) می‌کند تا سریال‌سازی و سربار شبکه تا مرز `keyBy()` حذف شود.
- **بافرهای شبکه (Network Buffers):** داده‌ها بین TaskManagerها با کنترل جریان مبتنی بر اعتبار (Credit-Based Flow Control) جابه‌جا می‌شوند. اگر عملگر پایین‌دستی کند شود، اعتبار به صفر می‌رسد و **Backpressure** به‌طور طبیعی به بالادست منتقل می‌شود بدون اینکه JVM کرش کند.

```text
+-------------------------------------------------------------------------+
|                    JobManager (JobMaster + Checkpoint Coord)            |
+-------------------------------------------------------------------------+
           | schedules tasks & triggers checkpoint barriers |
           v                                                v
+-------------------------------+        +-------------------------------+
| TaskManager 1 (2 Slots)       |        | TaskManager 2 (2 Slots)       |
| [Slot 1: Source->Map] --keyBy-+------->+ [Slot 1: WindowAgg->Sink]     |
|     (Chained Thread)          | NetBuf |   + Local RocksDB State       |
+-------------------------------+        +-------------------------------+
                                                    | async incremental snapshot
                                                    v
                                         [Durable Storage: S3 / HDFS]
```

### ۲.۳ پردازش حالت‌دار، State Backendها و State TTL
Flink وضعیت کلیدبندی‌شده (**Keyed State**) را پس از `keyBy()` به‌صورت محلی روی هر TaskManager نگه می‌دارد:
- انواع اصلی: `ValueState<T>` (یک مقدار به ازای کلید)، `ListState<T>` (لیست قابل افزودن)، `MapState<K, V>` (نگاشت تودرتو — روی RocksDB بسیار بهینه است چون کل مجموعه را هم‌زمان از دیسک نمی‌خواند).
- **State Backendها:**
  - `HashMapStateBackend`: نگهداری State به‌صورت اشیای جاوا در Heap. دسترسی فوق‌سریع اما محدود به RAM و آسیب‌پذیر در برابر مکث‌های GC در ابعاد بیش از چند گیگابایت.
  - `EmbeddedRocksDBStateBackend`: ذخیره بایت‌های سریال‌شده خارج از Heap و روی دیسک NVMe محلی. مقیاس‌پذیری تا **ترابایت‌ها State** و پشتیبانی از **چک‌پوینت‌های افزایشی (Incremental)** (آپلود فقط تفاوت‌های SSTable به S3). انتخاب استاندارد Production.
- **State TTL (`StateTtlConfig`):** بدون TTL، کلیدهای بی‌نهایت (مانند میلیون‌ها شناسه سشن موقت) تا پر شدن کامل دیسک نشت حافظه ایجاد می‌کنند. همیشه TTL را همراه با `cleanupInRocksdbCompactFilter` تنظیم کنید.

### ۲.۴ معناشناسی زمان، Watermarkها، پنجره‌ها و داده‌های دیررس
- **Event Time** (زمان ثبت رویداد روی دستگاه مبدا) در برابر **Processing Time** (ساعت سرور TaskManager). برای نتایج قطعی و قابل بازپخش همواره از **Event Time** استفاده کنید.
- **Watermarkها:** نشانگرهای زمانی یکنواخت افزایشی `W(t)` درون جریان هستند که اعلام می‌کنند: *«دیگر انتظار رویدادی با زمان `<= t` نداریم»*. معمولاً با استراتژی **Bounded Out-of-Orderness** (`maxSeenTimestamp - maxOutOfOrderness`، مثلاً ۱۰ ثانیه) تولید می‌شوند.
- **منابع بیکار (Idle Sources):** Watermark موثر یک عملگر پایین‌دستی برابر با `min` تمام پارتیشن‌های ورودی است. یک پارتیشن ساکت کافکا کل Watermark سیستم را متوقف کرده و مانع بسته شدن پنجره‌ها می‌شود؛ مگر اینکه `table.exec.source.idle-timeout` یا `withIdleness()` تنظیم شده باشد!
- **انواع پنجره (Windows):**
  - **Tumbling:** طول ثابت و بدون همپوشانی (مثلاً هر ۱ دقیقه).
  - **Sliding / Hopping:** طول ثابت و با همپوشانی (مثلاً پنجره ۵ دقیقه‌ای با گام ۱ دقیقه‌ای).
  - **Session:** پنجره پویا بر اساس شکاف عدم فعالیت (مثلاً ۱۵ دقیقه سکوت کاربر).
  - **Global:** تمام رویدادهای یک کلید؛ نیازمند **Trigger** سفارشی.
- **Allowed Lateness و Side Outputs:** پس از فعال شدن پنجره در `W(t) >= window_end`، تنظیم `allowedLateness` به رویدادهای اندکی دیررس اجازه می‌دهد نتیجه را اصلاح کنند؛ رویدادهای خیلی دیررس به‌جای حذف بی‌صدا به یک **Side Output** (جدول ممیزی یا DLQ) هدایت می‌شوند.

### ۲.۵ Joinهای جریانی: Interval Join و Temporal Join
- **Interval Join:** دو جریان `A` و `B` را روی کلید `k` در شرط زمانی `A.ts - lower <= B.ts <= A.ts + upper` متصل می‌کند. هر دو طرف فقط رویدادهای داخل بازه زمانی محدود را در State نگه می‌دارند و از انفجار State جلوگیری می‌شود.
- **Temporal Join (Versioned Lookup):** جریان پرترافیک رویداد را با جدول ابعادی کم‌تغییر (مثلاً تاپیک CDC فشرده‌شده `device_metadata` یا نرخ ارز) دقیقاً **بر اساس نسخه معتبر در زمان وقوع رویداد** (`FOR SYSTEM_TIME AS OF e.event_time`) غنی‌سازی می‌کند.

### ۲.۶ Checkpointing، Savepoints، Exactly-Once و Backpressure
- **چک‌پوینت Chandy-Lamport:** JobManager موانع سبک **Checkpoint Barrier** را به منابع تزریق می‌کند.
  - **Aligned Checkpoints:** عملگرهای چندورودی کانال‌هایی را که زودتر مانع `N` را دریافت کرده‌اند متوقف می‌کنند تا همه ورودی‌ها به مانع `N` برسند؛ سازگاری دقیق اما آسیب‌پذیر در زمان Backpressure شدید.
  - **Unaligned Checkpoints:** بافرهای در حال حرکت شبکه را مستقیم در چک‌پوینت ذخیره می‌کند تا موانع از داده‌های انباشته‌شده سبقت بگیرند؛ زمان چک‌پوینت را شدیداً کاهش می‌دهد ولی حجم چک‌پوینت را بیشتر می‌کند.
- **تفاوت Checkpoint و Savepoint:** Checkpointها **خودکار، سبک و افزایشی** برای بازیابی پس از کرش هستند. **Savepointها** **دستی، استاندارد و قابل حمل** برای ارتقای نسخه کد، تغییر Parallelism یا مهاجرت کلاستر هستند.
- **Exactly-Once سرتاسری (EOS) با Kafka:** نیازمند سه شرط است: (۱) منبع قابل بازپخش (ذخیره آفست کافکا در چک‌پوینت Flink)، (۲) چک‌پوینت `EXACTLY_ONCE` در Flink، و (۳) Sink تراکنشی (`DeliveryGuarantee.EXACTLY_ONCE`) که تراکنش کافکا را **تنها پس از اعلان اتمام چک‌پوینت توسط JobManager** نهایی (Commit) کند.
- **عیب‌یابی Backpressure:** در رابط وب Flink معیارهای `backPressuredTimeMsPerSecond`، `busyTimeMsPerSecond` و `idleTimeMsPerSecond` را ببینید. گلوگاه واقعی **اولین عملگری** است که **`busy` بالا (قرمز) و `backPressured` پایین** دارد، در حالی که تمام عملگرهای بالادست آن `backPressured` بالا نشان می‌دهند.

---

## ۳. پیکربندی‌های محیط عملیاتی و مثال‌های کد

### ۳.۱ نمونه عملیاتی Flink SQL: Watermark، پنجره Tumbling و تنظیمات RocksDB
```sql
-- Configure RocksDB incremental checkpointing, idle source timeout, and state TTL
SET 'execution.checkpointing.interval' = '30s';
SET 'execution.checkpointing.mode' = 'EXACTLY_ONCE';
SET 'execution.checkpointing.unaligned.enabled' = 'true';
SET 'state.backend.type' = 'rocksdb';
SET 'state.backend.incremental' = 'true';
SET 'table.exec.source.idle-timeout' = '30s';
SET 'table.exec.state.ttl' = '24h';

CREATE TABLE kafka_telemetry_raw (
    event_id STRING,
    device_id STRING,
    cpu_temp_c DOUBLE,
    battery_pct DOUBLE,
    event_ts TIMESTAMP_LTZ(3),
    -- Bounded out-of-orderness watermark allowing 10s late arrival
    WATERMARK FOR event_ts AS event_ts - INTERVAL '10' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = 'prod.iot.telemetry.raw.v1',
    'properties.bootstrap.servers' = 'redpanda:9092',
    'properties.group.id' = 'flink-telemetry-agg-v1',
    'scan.startup.mode' = 'group-offsets',
    'format' = 'json'
);

-- Windowed 1-minute aggregation using Window TVF (recommended over legacy GROUP BY TUMBLE)
INSERT INTO clickhouse_telemetry_1m
SELECT
    window_start,
    window_end,
    device_id,
    COUNT(*) AS event_count,
    AVG(cpu_temp_c) AS avg_cpu_temp,
    MAX(cpu_temp_c) AS max_cpu_temp,
    MIN(battery_pct) AS min_battery_pct
FROM TABLE(
    TUMBLE(TABLE kafka_telemetry_raw, DESCRIPTOR(event_ts), INTERVAL '1' MINUTE)
)
GROUP BY window_start, window_end, device_id;
```

### ۳.۲ استفاده از Keyed State و State TTL در PyFlink
```python
from pyflink.common import Time, Types
from pyflink.datastream import KeyedProcessFunction, RuntimeContext
from pyflink.datastream.state import ValueStateDescriptor, StateTtlConfig


class OverheatDetector(KeyedProcessFunction):
    """Emits an alert when a device exceeds 85C for two consecutive events."""

    def open(self, runtime_context: RuntimeContext) -> None:
        ttl_config = (
            StateTtlConfig.new_builder(Time.hours(6))
            .set_update_type(StateTtlConfig.UpdateType.OnCreateAndWrite)
            .cleanup_in_rocksdb_compact_filter(1000)
            .build()
        )
        descriptor = ValueStateDescriptor("last_temp", Types.DOUBLE())
        descriptor.enable_time_to_live(ttl_config)
        self.last_temp_state = runtime_context.get_state(descriptor)

    def process_element(self, value, ctx):
        device_id, cpu_temp, event_ts = value
        prev_temp = self.last_temp_state.value()
        self.last_temp_state.update(cpu_temp)

        if prev_temp is not None and prev_temp > 85.0 and cpu_temp > 85.0:
            yield (device_id, "CRITICAL_OVERHEAT", cpu_temp, event_ts)
```

---

## ۴. اشتباهات رایج و دام‌های عملیاتی

1. **فراموش کردن `table.exec.source.idle-timeout`:** اگر تنها ۱ پارتیشن از ۱۲ پارتیشن کافکا موقتاً بی‌ترافیک باشد، Watermark کل Job متوقف می‌شود و هیچ پنجره Event-Time خروجی تولید نمی‌کند.
2. **Join عادی بدون محدودیت زمانی یا State TTL:** اجرای `stream_a JOIN stream_b` بدون کران زمانی تمام رکوردهای هر دو جریان را **تا ابد** در RocksDB نگه می‌دارد تا دیسک پر شود. همیشه از **Interval Join** یا `table.exec.state.ttl` استفاده کنید.
3. **Timeout کوتاه چک‌پوینت تحت Backpressure:** منجر به شکست زنجیره‌ای چک‌پوینت‌ها و حلقه ری‌استارت می‌شود. `unaligned.enabled=true` را فعال کرده و زمان هم‌ترازی (Alignment Duration) را پایش کنید.
4. **ناهماهنگی `transaction.timeout.ms` در EOS کافکا:** در Sinkهای EOS کافکا، مقدار `transaction.max.timeout.ms` در بروکر باید بزرگ‌تر یا مساوی `transaction.timeout.ms` در Flink باشد و خود آن بیشتر از مجموع فاصله چک‌پوینت و حداکثر زمان انجام چک‌پوینت باشد.
5. **چولگی کلید داغ (Hot Key) پس از `keyBy()`:** یک کلید پرتکرار ۸۰٪ ترافیک را به یک Slot می‌فرستد و کل کلاستر را کند می‌کند. از تجمیع دو مرحله‌ای محلی-سراسری (`table.optimizer.agg-phase-strategy = TWO_PHASE`) استفاده کنید.

---

## ۵. تمرین عملی

### ساخت و ردیابی پایپ‌لاین Watermark و مدیریت داده‌های دیررس
1. شبیه‌ساز پردازشگر جریانی به سبک Flink در [004_flink_style_stream_processor.py](../examples/004_flink_style_stream_processor.py) را اجرا کنید و رویدادهای بی‌نظم، حرکت Watermark، خروج پنجره‌های Tumbling، `allowedLateness` و هدایت به Side Output را مشاهده کنید:
   ```bash
   python ../examples/004_flink_style_stream_processor.py
   ```
2. کوئری واقعی Flink SQL در فایل [001_telemetry_aggregation.sql](../lab/flink/001_telemetry_aggregation.sql) را بررسی کرده و در محیط آزمایشگاهی داکر اجرا کنید.
3. **معیارهای پذیرش:**
   - یک رویداد با ۸ ثانیه تاخیر (داخل کران ۱۰ ثانیه‌ای Watermark) را با یک رویداد با ۴۵ ثانیه تاخیر مقایسه کنید و توضیح دهید چرا اولی در پنجره دقیق خود لحاظ می‌شود ولی دومی به مسیر Late Data / Side Output می‌رود.
   - یک **Savepoint** دستی در Flink بگیرید، Job را متوقف کرده، Parallelism را افزایش دهید و بدون از دست رفتن State پنجره‌ها از مسیر Savepoint بازیابی کنید.
   - هنگام شبیه‌سازی یک Sink کند، از روی متریک‌های Flink Web UI مشخص کنید کدام عملگر گلوگاه واقعی است.

---

## ۶. مراجع مستندات رسمی

- Apache Flink Architecture Overview: https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/
- Event Time & Watermarks (Including Idle Sources): https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/
- Checkpointing, Unaligned Checkpoints & Savepoints: https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpoints/
- RocksDB State Backend & State TTL: https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/
- Flink SQL Windowing TVFs & Joins: https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/table/sql/queries/window-tvf/

---

> **فصل قبلی:** [فصل ۰۰۹ — Redpanda، Schema Registry، Avro و Protobuf](../009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_Persian.md) | **فصل بعدی:** [فصل ۰۱۱ — ClickHouse و پایگاه‌های داده تحلیلی](../011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_Persian.md)

</div>
