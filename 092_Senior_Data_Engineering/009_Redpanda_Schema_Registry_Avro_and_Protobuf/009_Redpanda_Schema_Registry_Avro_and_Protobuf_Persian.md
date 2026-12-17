<div dir="rtl">

# فصل ۰۰۹ — Redpanda، Schema Registry، Apache Avro و Protocol Buffers

> **مسیرنما:** [English](./009_Redpanda_Schema_Registry_Avro_and_Protobuf_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل قادر خواهید بود:
- معماری **Redpanda** (زبان C++، چارچوب Seastar با مدل Thread-per-Core، Direct I/O، اجماع Raft و حذف JVM) را توضیح دهید و علت تاخیر دنباله‌ای (`p99`/`p999`) بسیار پایین‌تر آن را تحلیل کنید.
- با ابزار خط فرمان `rpk` کار کنید و **Tiered Storage** را برای انتقال سگمنت‌های قدیمی به S3/GCS همراه با سازگاری کامل با Kafka API پیکربندی کنید.
- پایپ‌لاین‌های جریانی تحت حکمرانی را با **Schema Registry** طراحی کنید و ساختار ۵ بایتی شبکه (Magic Byte + شناسه ۴ بایتی اسکیما)، **استراتژی‌های نام‌گذاری Subject** و **حالت‌های سازگاری (Compatibility Modes)** را مسلط شوید.
- قالب‌های **Apache Avro**، **Protocol Buffers (Protobuf)** و **JSON** را از نظر حجم پیام، هزینه CPU، مکانیزم تکامل اسکیما و تغییرات امن در برابر مخرب مقایسه کنید.

### پیش‌نیازها
- مبانی کافکا (تاپیک‌ها، پارتیشن‌ها، تکرار و Producer/Consumer) از [فصل ۰۰۸](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_Persian.md).

---

## ۲. مفاهیم بنیادی و سازوکار داخلی

### ۲.۱ معماری Redpanda: زبان C++، Seastar و Raft
**Redpanda** یک موتور استریمینگ کاملاً سازگار با پروتکل Kafka است که از پایه با **C++** روی چارچوب ناهمگام **Seastar** نوشته شده است:
- **بدون JVM و بدون مکث GC:** مکث‌های Stop-the-World جمع‌آوری زباله JVM را که در کلاسترهای پرترافیک کافکا باعث جهش تاخیر `p999` می‌شوند حذف می‌کند.
- **معماری Thread-per-Core (Shared-Nothing):** دقیقاً یک نخ سیستم‌عامل به هر هسته فیزیکی CPU اختصاص می‌دهد که دارای حافظه مجزا، صف Direct I/O دیسک NVMe و صف شبکه اختصاصی است؛ در نتیجه رقابت قفل بین هسته‌ها و Context Switching حذف می‌شود.
- **اجماع Raft به ازای هر پارتیشن:** هر پارتیشن یک گروه اجماع Raft مستقل است؛ بدون نیاز به ZooKeeper و در قالب یک باینری واحد که **Schema Registry** و پروکسی HTTP (`pandaproxy`) را نیز درون خود دارد.
- **Tiered Storage (Shadow Indexing):** سگمنت‌های بسته‌شده لاگ را به‌صورت ناهمگام به S3/GCS/MinIO منتقل می‌کند و سگمنت‌های داغ را روی NVMe نگه می‌دارد؛ این قابلیت بازپخش‌های معماری Kappa را با هزینه Object Storage ممکن می‌سازد.

```text
+-----------------------------------------------------------------------+
|                       Redpanda Single Binary (C++)                    |
|  [Kafka Wire API :9092]  [Embedded Schema Registry :8081]  [Admin]    |
+-----------------------------------------------------------------------+
|  Core 0 (Seastar Reactor) | Core 1 (Seastar Reactor) | Core N ...     |
|  - Own RAM Slab           | - Own RAM Slab           | - Own RAM Slab |
|  - Partition 0,3 (Raft)   | - Partition 1,4 (Raft)   | - Part 2,5     |
|  - Direct NVMe I/O Queue  | - Direct NVMe I/O Queue  | - Direct NVMe  |
+---------------------------+--------------------------+----------------+
                                    |
                          [Tiered Storage -> S3/GCS]
```

### ۲.۲ سازوکار Schema Registry و قالب باینری شبکه (Wire Format)
ارسال JSON خام در کافکا نام تمام فیلدها را در هر پیام تکرار می‌کند (اتلاف ۴۰ تا ۷۰ درصدی پهنای باند و دیسک) و امکان تغییرات شکننده بی‌صدا را فراهم می‌آورد. **Schema Registry** نسخه‌های اسکیما را به‌صورت متمرکز تحت عنوان **Subject** نگهداری کرده و به هر نسخه تغییرناپذیر یک عدد یکتای **Schema ID** تخصیص می‌دهد.

**قالب باینری Confluent / Redpanda (پیشوند ۵ بایتی):**
```text
+------------+-----------------------------+------------------------------------+
| Magic Byte |   4-Byte Schema ID (BE)     |   Binary Avro / Protobuf Payload   |
|   (0x00)   |  e.g. 0x00 0x00 0x00 0x2A   |  (Optional Protobuf Message Index) |
+------------+-----------------------------+------------------------------------+
   1 byte               4 bytes                        N bytes (compact!)
```
*نکته: در Protobuf، قالب Confluent بلافاصله پس از Schema ID چهار بایتی، یک آرایه فشرده varint قرار می‌دهد تا مشخص کند کدام Message سطح بالا در فایل `.proto` کدگذاری شده است.*

### ۲.۳ استراتژی‌های نام‌گذاری Subject
- **`TopicNameStrategy` (پیش‌فرض):** نام Subject برابر با `<topic>-key` یا `<topic>-value` است. **دقیقاً یک نوع اسکیما به ازای هر تاپیک** را تضمین می‌کند و بهترین گزینه برای جداول تحلیلی Flink SQL و ClickHouse است.
- **`RecordNameStrategy`:** نام Subject برابر با نام کامل رکورد (`com.company.iot.DeviceBootEvent`) است. امکان ارسال **چند نوع رویداد مختلف در یک تاپیک** با حفظ ترتیب درون پارتیشن را می‌دهد.
- **`TopicRecordNameStrategy`:** نام Subject برابر با `<topic>-<record_full_name>` است و اسکیماهای چندگانه را به سطح همان تاپیک محدود می‌کند.

### ۲.۴ حالت‌های سازگاری اسکیما (Compatibility Modes)
هنگام ثبت هر نسخه جدید در `POST /subjects/{subject}/versions` توسط Schema Registry اعمال می‌شود:

| حالت | معنا (جدید در برابر قدیم) | تغییرات امن | ترتیب ارتقای سرویس‌ها |
| :--- | :--- | :--- | :--- |
| **`BACKWARD`** *(پیش‌فرض)* | مصرف‌کننده جدید می‌تواند داده‌های اسکیمای قبلی (`N-1`) را بخواند. | حذف فیلد؛ افزودن فیلد **اختیاری** (همراه با default در Avro). | ابتدا **Consumerها**، سپس Producerها. |
| **`FORWARD`** | مصرف‌کننده قدیمی (`N-1`) می‌تواند داده‌های اسکیمای جدید (`N`) را بخواند. | افزودن فیلد؛ حذف فیلد اختیاری. | ابتدا **Producerها**، سپس Consumerها. |
| **`FULL`** | هم `BACKWARD` و هم `FORWARD` نسبت به `N-1`. | فقط افزودن/حذف فیلدهای **اختیاری** دارای مقدار پیش‌فرض. | ارتقا به **هر ترتیبی**. |
| **`*_TRANSITIVE`** | بررسی سازگاری با **تمام** نسخه‌های قبلی (`1..N-1`) نه فقط `N-1`. | مشابه بالا در کل تاریخچه تاپیک. | الزامی برای تاپیک‌های **بلندمدت و قابل Replay**! |
| **`NONE`** | غیرفعال‌کردن تمام بررسی‌های سازگاری. | هر تغییری (بسیار خطرناک!). | هرگز در محیط Production استفاده نشود. |

### ۲.۵ مقایسه Apache Avro، Protocol Buffers و JSON

| معیار | JSON | Apache Avro | Protocol Buffers (`proto3`) |
| :--- | :--- | :--- | :--- |
| **کدگذاری** | متن UTF-8 (تکرار نام فیلدها) | باینری فشرده (موقعیّتی، بدون تگ فیلد!) | باینری فشرده (تگ عددی varint + نوع شبکه) |
| **حجم پیام** | 1.0x (مبنا، بزرگ‌ترین) | حدود 0.25x تا 0.35x (کوچک‌ترین) | حدود 0.30x تا 0.45x (بسیار کوچک) |
| **نیاز به اسکیما برای خواندن** | خیر (خودتوصیف) | **بله** (اسکیمای نویسنده + خواننده الزامی) | نسبی (تگ‌ها قابل خواندن؛ نام‌ها نیازمند `.proto`) |
| **هزینه CPU (SerDe)** | بالا (پارس رشته و اعداد اعشاری) | کم تا متوسط | بسیار کم (کد کامپایل‌شده سریع) |
| **مکانیزم تکامل اسکیما** | غیراستاندارد / شکننده | **نام فیلدها** + مقدار پیش‌فرض الزامی | **شماره فیلدهای عددی** صریح (`= 1, 2`) |
| **بهترین کاربرد** | نمونه‌سازی سریع، وب‌هوک‌ها | مهندسی داده، Flink، Kafka، Lakehouse | میکروسرویس‌های gRPC + ورود جریانی |

**قوانین تکامل امن در برابر مخرب:**
- **امن در Avro (BACKWARD):** افزودن فیلد **دارای مقدار `default`** (مانند `["null", "string"]` با `"default": null`) یا حذف فیلد دارای default. **مخرب:** تغییر نام فیلد (بدون `aliases`)، تغییر نوع (`int` به `string`)، افزودن فیلد اجباری بدون default.
- **امن در Protobuf (FULL):** افزودن فیلد جدید با شماره جدید؛ حذف فیلد و علامت‌گذاری شماره و نام آن با `reserved`. **مخرب:** استفاده مجدد از شماره فیلد حذف‌شده یا تغییر نوع سیم‌کشی فیلد (`int32` به `string`).

---

## ۳. پیکربندی‌های محیط عملیاتی و مثال‌های کد

### ۳.۱ مدیریت Redpanda و Schema Registry با `rpk`
```bash
# Check Redpanda cluster health and broker metadata
rpk cluster info --brokers localhost:19092

# Create a topic with tiered storage enabled (cloud offloading)
rpk topic create prod.iot.telemetry.avro.v1 \
  --partitions 12 \
  --replicas 3 \
  --topic-config redpanda.remote.write=true \
  --topic-config redpanda.remote.read=true \
  --topic-config retention.bytes=10737418240

# Register an Avro schema and enforce BACKWARD_TRANSITIVE compatibility
rpk registry schema create prod.iot.telemetry.avro.v1-value \
  --schema ./device_telemetry_v1.avsc \
  --type avro

curl -X PUT -H "Content-Type: application/vnd.schemaregistry.v1+json" \
  --data '{"compatibility": "BACKWARD_TRANSITIVE"}' \
  http://localhost:18081/config/prod.iot.telemetry.avro.v1-value
```

### ۳.۲ مقایسه تعریف اسکیما در Avro و Protobuf

**Apache Avro (`device_telemetry_v2.avsc` — افزودن سازگار با BACKWARD):**
```json
{
  "type": "record",
  "name": "DeviceTelemetry",
  "namespace": "com.platform.iot.v1",
  "fields": [
    { "name": "event_id", "type": "string" },
    { "name": "device_id", "type": "string" },
    { "name": "event_ts_ms", "type": { "type": "long", "logicalType": "timestamp-millis" } },
    { "name": "cpu_temp_c", "type": "double" },
    { "name": "battery_pct", "type": "float" },
    {
      "name": "firmware_version",
      "type": ["null", "string"],
      "default": null,
      "doc": "Added in v2 with null default for BACKWARD_TRANSITIVE compatibility"
    }
  ]
}
```

**Protocol Buffers (`device_telemetry.proto`):**
```protobuf
syntax = "proto3";
package platform.iot.v1;

message DeviceTelemetry {
  string event_id = 1;
  string device_id = 2;
  int64 event_ts_ms = 3;
  double cpu_temp_c = 4;
  float battery_pct = 5;
  optional string firmware_version = 6; // Explicit presence tracking in proto3

  // Reserve retired tags so they are never accidentally reused
  reserved 7, 8;
  reserved "legacy_sensor_code";
}
```

---

## ۴. اشتباهات رایج و دام‌های عملیاتی

1. **استفاده از `BACKWARD` به‌جای `BACKWARD_TRANSITIVE` در تاپیک‌های قابل بازپخش:** حالت `BACKWARD` ساده فقط `vN` را با `vN-1` می‌سنجد. در طول سه نسخه (`v1 -> v2 -> v3`) ممکن است خواندن `v1` بشکند و Jobهای Replay در Kappa با خطا متوقف شوند.
2. **باگ ترتیب Union و Default در Avro:** در Avro مقدار `"default"` **باید دقیقاً با اولین نوع** در آرایه Union هم‌خوان باشد. نوشتن `"type": ["string", "null"], "default": null` نامعتبر است و باید `["null", "string"]` باشد.
3. **فعال گذاشتن ثبت خودکار اسکیما در Production (`auto.register.schemas=true`):** این گزینه به یک کلاینت خطادار اجازه می‌دهد نسخه‌های ناخواسته در محیط عملیاتی ثبت کند. در Production آن را خاموش کنید و ثبت اسکیما را صرفاً از طریق CI/CD انجام دهید.
4. **استفاده مجدد از شماره فیلدهای حذف‌شده در Protobuf:** چون Protobuf فیلدها را با شماره تگ ذخیره می‌کند، استفاده مجدد از شماره قدیمی باعث خواندن غلط داده‌های تاریخی می‌شود. همیشه از `reserved` استفاده کنید.
5. **اجرای Redpanda بدون اجرای `rpk iotune`:** زمان‌بند I/O در Seastar برای تنظیم همزمانی Raft fsync و جلوگیری از گرسنگی خواندن، به پروفایل دقیق دیسک (`iotune.yaml`) نیاز دارد.

---

## ۵. تمرین عملی

### محک‌زنی کدگذاری باینری و راستی‌آزمایی تکامل اسکیما
1. اسکریپت محک‌زنی تکامل اسکیما و کدگذاری باینری در [006_schema_evolution_and_binary_encoding.py](../examples/006_schema_evolution_and_binary_encoding.py) را اجرا کنید تا حجم JSON و باینری، قاب‌بندی ۵ بایتی Schema Registry و تغییرات امن در برابر مخرب را مقایسه کنید:
   ```bash
   python ../examples/006_schema_evolution_and_binary_encoding.py
   ```
2. تنظیمات سرویس Redpanda (از جمله پورت Schema Registry داخلی و Listenerهای Kafka) را در فایل [docker-compose.yml](../lab/docker-compose.yml) بررسی کنید.
3. **معیارهای پذیرش:**
   - درصد کاهش دقیق حجم بایتی بین پیام‌های JSON و باینری را برای یک دسته ۱۰٬۰۰۰ تایی رویداد تله‌متری ثبت کنید.
   - نسخه `v1` اسکیمای `DeviceTelemetry` را در Schema Registry محلی Redpanda ثبت کرده، حالت سازگاری را روی `BACKWARD_TRANSITIVE` بگذارید و دو آزمون زیر را انجام دهید:
     1. نسخه **معتبر `v2`** با افزودن فیلد اختیاری `firmware_version` دارای پیش‌فرض `null` (باید با کد HTTP `200` تایید شود).
     2. نسخه **نامعتبر `v3`** با تغییر نوع `cpu_temp_c` از `double` به `string` (باید با کد HTTP `409 Conflict` رد شود).

---

## ۶. مراجع مستندات رسمی

- Redpanda Architecture & Thread-per-Core Design: https://docs.redpanda.com/current/get-started/architecture/
- Redpanda Schema Registry & `rpk registry`: https://docs.redpanda.com/current/manage/schema-reg/
- Confluent Schema Registry Wire Format & Compatibility: https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html
- Apache Avro Specification (Schema Resolution): https://avro.apache.org/docs/current/specification/#schema-resolution
- Protocol Buffers (`proto3`) Language Guide: https://protobuf.dev/programming-guides/proto3/

---

> **فصل قبلی:** [فصل ۰۰۸ — بررسی عمیق Apache Kafka](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_Persian.md) | **فصل بعدی:** [فصل ۰۱۰ — Apache Flink و پردازش جریانی](../010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_Persian.md)

</div>
