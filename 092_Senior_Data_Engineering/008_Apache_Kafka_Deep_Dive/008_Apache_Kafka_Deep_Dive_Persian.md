<div dir="rtl">

# فصل ۰۰۸ — بررسی عمیق Apache Kafka: معماری داخلی، تنظیمات و تضمین‌های عملیاتی

> **مسیرنما:** [English](./008_Apache_Kafka_Deep_Dive_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل قادر خواهید بود:
- ساختار فیزیکی ذخیره‌سازی کافکا (پارتیشن‌ها، سگمنت‌های لاگ، فایل‌های `.index` و `.timeindex`) و نحوه دستیابی به توان عملیاتی چند گیگابایت بر ثانیه از طریق **OS Page Cache و Zero-Copy (`sendfile`)** را توضیح دهید.
- تنظیمات پایداری تکرار (`replication.factor`، `min.insync.replicas`، `unclean.leader.election.enable`) را پیکربندی کرده و تفاوت اجماع متادیتای **KRaft** را با ZooKeeper قدیمی تحلیل کنید.
- تولیدکنندگان (Producers) را برای پایداری، حفظ ترتیب و توان عملیاتی (`acks=all`، `enable.idempotence=true`، `linger.ms`، `batch.size`، `compression.type`) بهینه‌سازی کنید.
- گروه‌های مصرف‌کننده (Consumer Groups) را مدیریت کنید، از Rebalanceهای متوقف‌کننده با `CooperativeStickyAssignor` جلوگیری کنید، آفست‌ها را دستی مدیریت کرده، **Consumer Lag** را پایش و **Dead Letter Topics (DLT)** را طراحی کنید.
- کاربردهای **Log Compaction**، **تراکنش‌ها و EOS**، و تفاوت دقیق کافکا با RabbitMQ را تشخیص دهید.

### پیش‌نیازها
- شناخت معماری‌های جریانی از [فصل ۰۰۷](../007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_Persian.md).
- آشنایی با اجماع توزیع‌شده و Quorum از فصل ۰۰۶.

---

## ۲. مفاهیم بنیادی و سازوکار داخلی

### ۲.۱ بروکرها، تاپیک‌ها، پارتیشن‌ها و سگمنت‌های لاگ
کلاستر کافکا از تعدادی **Broker** تشکیل شده است. هر **Topic** یک دسته‌بندی منطقی است که به یک یا چند **Partition** مرتب و تغییرناپذیر تقسیم می‌شود؛ پارتیشن واحد اصلی موازی‌سازی، تضمین ترتیب و تکرار است.
روی دیسک، هر پارتیشن پوشه‌ای شامل **سگمنت‌های لاگ** (پیش‌فرض `1 GB` با `segment.bytes`) است:
- `00000000000000000000.log` — بسته‌های خام رکوردها با نوشتن ترتیبی الحاقی.
- `00000000000000000000.index` — ایندکس خلوت نگاشت آفست به موقعیت بایت برای جستجوی `O(log N)`.
- `00000000000000000000.timeindex` — ایندکس نگاشت زمان به آفست برای بازپخش مبتنی بر زمان.

```text
Topic: telemetry.raw (3 Partitions, RF=3)

Partition 0 (Leader: Broker 1, Followers: B2, B3)
  [Segment 0: offsets 0..999] -> [Segment 1: offsets 1000..1999] -> [Active Segment: 2000..*]
        ^ sequential disk appends + OS Page Cache
        |
Zero-Copy Read Path (sendfile):
  [Disk] --DMA--> [OS Page Cache] --DMA--> [NIC Buffer]  (Zero copies through JVM user space!)
```

**چرا کافکا بسیار سریع است؟**
1. **ورودی/خروجی ترتیبی دیسک (Sequential Disk I/O):** نوشتن ترتیبی روی دیسک‌های مدرن از نظر سرعت با دسترسی تصادفی حافظه رقابت می‌کند.
2. **OS Page Cache + Zero-Copy (`sendfile`):** بروکرها به‌جای Heap بزرگ JVM (که بهتر است `<= 6-8 GB` نگه داشته شود) به کش سیستم‌عامل لینوکس تکیه می‌کنند. در خواندن داده، `sendfile()` بایت‌ها را مستقیماً از Page Cache هسته به بافر کارت شبکه از طریق DMA منتقل می‌کند و از کپی در فضای کاربری JVM و فشار GC جلوگیری می‌شود.

### ۲.۲ اجماع متادیتای KRaft در برابر ZooKeeper قدیمی
در گذشته کافکا برای ذخیره متادیتای کلاستر (ثبت بروکرها، تنظیمات تاپیک‌ها، ISR و انتخاب کنترلر) به **Apache ZooKeeper** وابسته بود که پیچیدگی عملیاتی دوگانه ایجاد می‌کرد و مقیاس‌پذیری پارتیشن‌ها را محدود می‌ساخت (حدود ۲۰۰ هزار پارتیشن).
- **KRaft (Kafka Raft, KIP-500 — پیش‌فرض در نسخه 3.5+ و اجباری در 4.0):** ZooKeeper را با یک Quorum داخلی Raft از گره‌های **Controller** جایگزین می‌کند که تمام متادیتا را در یک تاپیک فشرده‌شده (`__cluster_metadata`) ذخیره می‌کنند. زمان Failover از ده‌ها ثانیه به چند میلی‌ثانیه کاهش می‌یابد و کلاستر تا میلیون‌ها پارتیشن مقیاس می‌گیرد.

### ۲.۳ تکرار (Replication)، ISR و تضمین‌های پایداری
هر پارتیشن یک **Leader** (مسئول تمام نوشتن‌ها و خواندن‌ها مگر در حالت Follower Fetching) و `RF - 1` عدد **Follower** دارد. Followerهایی که در بازه `replica.lag.time.max.ms` (پیش‌فرض ۳۰ ثانیه) همگام باقی بمانند، عضو مجموعه **In-Sync Replicas (ISR)** هستند.
- **مثلث طلایی پایداری (بدون از دست رفتن داده):**
  1. `replication.factor = 3`
  2. `min.insync.replicas = 2` (در سطح بروکر یا تاپیک)
  3. در سمت Producer تنظیم `acks = all` (معادل `-1`) + `unclean.leader.election.enable = false`
- اگر ۱ بروکر از کار بیفتد، ISR دارای ۲ نسخه (`>= min.insync.replicas`) است و نوشتن موفق می‌شود. اگر ۲ بروکر از کار بیفتند، ISR به ۱ کاهش می‌یابد و کافکا به‌جای ریسک از دست رفتن بی‌صدای داده، خطای `NotEnoughReplicasException` برمی‌گرداند.
- **غیرفعال‌کردن Unclean Leader Election (`false`):** مانع می‌شود یک Replica عقب‌مانده به‌عنوان Leader انتخاب شود و آفست‌های Commit‌شده را پاک کند.

### ۲.۴ تنظیمات Producer، پارتیشن‌بندی و تضمین ترتیب
- **تضمین ترتیب (Ordering):** ترتیب صرفاً **درون یک پارتیشن** تضمین می‌شود، نه در کل تاپیک. رویدادهای مرتبط (مانند یک `device_id` یا `order_id`) را با کلید یکسان ارسال کنید تا از طریق هش `murmur2` همیشه به یک پارتیشن هدایت شوند.
- **Producer ایدمپوتنت (`enable.idempotence=true`):** به هر Producer یک `ProducerID (PID)` و شماره توالی یکنواخت به ازای هر پارتیشن اختصاص می‌دهد. بروکر بسته‌های تکراری ناشی از Retry را خودکار حذف می‌کند. این قابلیت نیازمند `acks=all`، `retries > 0` و `max.in.flight.requests.per.connection <= 5` است که ترتیب دقیق را حتی حین Retry حفظ می‌کند.
- **دسته‌بندی و فشرده‌سازی:** با تنظیم `linger.ms` (مثلاً `5–20 ms`) و `batch.size` (مثلاً `64–256 KB`) رکوردها در بسته‌های بزرگ‌تر جمع می‌شوند. الگوریتم `lz4` سربار CPU کم و سرعت بالا دارد، در حالی که `zstd` نسبت فشرده‌سازی را بهینه می‌کند (۲۰ تا ۴۰ درصد کاهش حجم شبکه و دیسک) با مصرف CPU اندکی بیشتر.

### ۲.۵ Consumer Groups، Rebalancing و مدیریت آفست
هر پارتیشن در هر لحظه به **حداکثر یک Consumer** در یک `group.id` اختصاص می‌یابد. افزودن Consumer بیش از تعداد پارتیشن‌ها باعث بیکار ماندن Consumerهای اضافی می‌شود.
- **Eager Rebalance (`RangeAssignor` / `RoundRobinAssignor`):** پروتکل Stop-the-World که در آن همه Consumerها تمام پارتیشن‌هایشان را هم‌زمان رها می‌کنند و باعث توقف پردازش و جهش Lag می‌شود.
- **Incremental Cooperative Rebalance (`CooperativeStickyAssignor`):** در یک فرآیند دو مرحله‌ای فقط پارتیشن‌هایی که واقعاً باید جابه‌جا شوند آزاد می‌شوند و سایر Consumerها بدون وقفه به پردازش ادامه می‌دهند.
- **مدیریت آفست:** در پایپ‌لاین‌های حیاتی حتماً `enable.auto.commit=false` قرار دهید و آفست را دستی (`commitSync` یا ترکیب `commitAsync` + `commitSync` در Rebalance/خروج) **پس از** ذخیره موفق در مقصد Commit کنید (`At-Least-Once`).
- **Consumer Lag:** برابر است با `Log End Offset (LEO) - Committed Offset`. رشد پایدار Lag نشانه کندی Consumer، کمبود پارتیشن، مکث‌های GC یا گلوگاه سیستم پایین‌دستی است.

### ۲.۶ Log Compaction، تراکنش‌ها (EOS) و Dead Letter Topics
- **نگهداری (Retention) در برابر Log Compaction:** سیاست `cleanup.policy=delete` سگمنت‌های قدیمی را بر اساس زمان/حجم پاک می‌کند. سیاست **Log Compaction** (`cleanup.policy=compact`) دست‌کم آخرین مقدار هر کلید را نگه می‌دارد (ایده‌آل برای CDC و جداول ابعادی؛ حذف کلید با رکورد **Tombstone** با مقدار `null` انجام می‌شود).
- **تراکنش‌ها و Exactly-Once Semantics (EOS):** در الگوی Consume-Transform-Produce، هماهنگ‌کننده تراکنش کافکا نوشتن رکوردهای خروجی و Commit آفست ورودی را با Two-Phase Commit اتمیک می‌کند. Consumerهای پایین‌دستی **باید** `isolation.level=read_committed` را فعال کنند تا تراکنش‌های لغوشده را نخوانند.
- **Dead Letter Topic (DLT):** پیام‌های مسموم (JSON خراب یا نقض اسکیما) نباید هرگز پارتیشن را متوقف کنند. پس از تعداد محدودی تلاش مجدد، پیام خطادار به همراه هدرهای تشخیصی (`x-error-reason`، `x-original-topic`، `x-original-offset`) به `<topic>.dlq` ارسال و آفست جلو برده می‌شود.

### ۲.۷ مقایسه Apache Kafka و RabbitMQ

| بُعد مقایسه | Apache Kafka | RabbitMQ |
| :--- | :--- | :--- |
| **مدل اصلی** | لاگ توزیع‌شده الحاقی (مدل Pull) | صف پیام با بروکر هوشمند (مدل Push) |
| **نگهداری پیام** | حفظ پیام پس از خواندن بر اساس زمان/حجم/Compaction | حذف فوری پس از ACK مصرف‌کننده |
| **قابلیت Replay** | بومی (ریست آفست در هر زمان) | غیربومی (نیازمند آرشیو خارجی) |
| **پیچیدگی مسیریابی** | ساده (تاپیک + کلید پارتیشن) | پیشرفته (Direct, Topic, Fanout, Headers Exchange) |
| **توان عملیاتی و مقیاس** | میلیون‌ها پیام در ثانیه، مقیاس افقی با پارتیشن | ده‌ها تا صدها هزار پیام در ثانیه |
| **بهترین کاربردها** | جریان رویداد، تله‌متری، CDC، گذرگاه تحلیلی | صف وظایف (Task Queue)، RPC، مسیریابی پیچیده |

---

## ۳. پیکربندی‌های محیط عملیاتی و مثال‌های کد

### ۳.۱ ساخت تاپیک پایدار و فشرده‌شده با CLI
ایجاد تاپیک تله‌متری با تنظیمات استاندارد محیط Production:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create \
  --topic prod.iot.telemetry.raw.v1 \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config retention.ms=604800000 \
  --config segment.bytes=536870912 \
  --config compression.type=zstd \
  --config unclean.leader.election.enable=false
```

### ۳.۲ Producer پایدار و Consumer با Cooperative Rebalance و DLQ (پایتون / `confluent-kafka`)
```python
import json
from confluent_kafka import Producer, Consumer, KafkaError

PRODUCER_CONFIG = {
    "bootstrap.servers": "localhost:19092",
    "acks": "all",
    "enable.idempotence": True,
    "max.in.flight.requests.per.connection": 5,
    "retries": 2147483647,
    "delivery.timeout.ms": 120000,
    "linger.ms": 10,
    "batch.size": 131072,          # 128 KB batch
    "compression.type": "zstd",
}

CONSUMER_CONFIG = {
    "bootstrap.servers": "localhost:19092",
    "group.id": "telemetry-silver-enricher-v1",
    "auto.offset.reset": "earliest",
    "enable.auto.commit": False,   # Manual commit for at-least-once safety
    "partition.assignment.strategy": "cooperative-sticky",
    "isolation.level": "read_committed",
    "max.poll.interval.ms": 300000,
    "session.timeout.ms": 45000,
}


def consume_with_dlq() -> None:
    consumer = Consumer(CONSUMER_CONFIG)
    dlq_producer = Producer(PRODUCER_CONFIG)
    consumer.subscribe(["prod.iot.telemetry.raw.v1"])

    try:
        while True:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                raise RuntimeError(f"Kafka consumer error: {msg.error()}")

            try:
                payload = json.loads(msg.value().decode("utf-8"))
                if "device_id" not in payload:
                    raise ValueError("Missing required field: device_id")
                # Process and persist payload to downstream store here
            except Exception as exc:
                dlq_producer.produce(
                    topic="prod.iot.telemetry.dlq.v1",
                    key=msg.key(),
                    value=msg.value(),
                    headers=[
                        ("x-error-reason", str(exc).encode("utf-8")),
                        ("x-original-topic", msg.topic().encode("utf-8")),
                        ("x-original-partition", str(msg.partition()).encode("utf-8")),
                        ("x-original-offset", str(msg.offset()).encode("utf-8")),
                    ],
                )
                dlq_producer.flush(timeout=5.0)

            # Commit offset only after processing or DLQ routing succeeds
            consumer.commit(message=msg, asynchronous=False)
    finally:
        consumer.close()
```

---

## ۴. اشتباهات رایج و دام‌های عملیاتی

1. **پارتیشن‌های داغ (Hot Partitions) ناشی از کلیدهای نامتوازن:** پارتیشن‌بندی با کلیدهای کم‌تنوع یا دارای چولگی شدید (مانند `country="US"`) یک بروکر و یک Consumer را اشباع می‌کند در حالی که سایر پارتیشن‌ها بیکار می‌مانند.
2. **تغییر تعداد پارتیشن‌های تاپیک‌های کلیددار:** افزایش پارتیشن‌ها نتیجه `hash(key) % num_partitions` را تغییر می‌دهد؛ در نتیجه رویدادهای قدیم و جدید یک `device_id` به پارتیشن‌های متفاوت می‌روند و ترتیب و Joinهای حالت‌دار می‌شکنند.
3. **فعال گذاشتن `enable.auto.commit=true`:** اگر Consumer پس از اجرای خودکار Commit هر ۵ ثانیه اما پیش از ذخیره در دیتابیس کرش کند، پیام‌ها **به‌صورت خاموش از دست می‌روند**.
4. **مسدود کردن حلقه `poll()` بیش از `max.poll.interval.ms`:** انجام فراخوانی‌های HTTP کند یا درج‌های سنگین همگام درون حلقه Consumer باعث می‌شود بروکر Consumer را مرده تشخیص دهد و طوفان Rebalance ایجاد شود.
5. **سوءبرداشت از `acks=1`:** با `acks=1` لیدر پیش از تکرار به Followerها تاییدیه می‌دهد؛ اگر لیدر بلافاصله از کار بیفتد، پیام‌های تاییدشده برای همیشه از بین می‌روند.

---

## ۵. تمرین عملی

### شبیه‌سازی پارتیشن‌بندی، ترتیب و Rebalance گروه مصرف‌کننده
1. شبیه‌ساز محلی جریان رویداد پارتیشن‌بندی‌شده را در [003_partitioned_event_stream_sim.py](../examples/003_partitioned_event_stream_sim.py) اجرا کنید و نگاشت قطعی کلید به پارتیشن، چولگی کلید داغ و پیشرفت آفست بین اعضای گروه مصرف‌کننده را مشاهده کنید:
   ```bash
   python ../examples/003_partitioned_event_stream_sim.py
   ```
2. پشته محلی آزمایشگاه را طبق [راهنمای آزمایشگاه](../lab/README_Persian.md) راه‌اندازی کرده و توزیع پارتیشن‌ها و Consumer Lag را بررسی کنید.
3. **معیارهای پذیرش:**
   - نشان دهید دو رویداد با `device_id` یکسان همواره ترتیب دقیق آفست را در یک پارتیشن حفظ می‌کنند.
   - یک پیام JSON خراب را عمداً به تاپیک تست تزریق کنید و تایید کنید که با هر ۴ هدر تشخیصی (`x-error-reason`، `x-original-topic`، `x-original-partition`، `x-original-offset`) به تاپیک DLQ هدایت می‌شود در حالی که پردازش پیام‌های معتبر بعدی متوقف نمی‌شود.
   - حداکثر تعداد Consumer مفید برای یک تاپیک ۱۲ پارتیشنه را محاسبه کرده و توضیح دهید با مقیاس دادن به ۱۶ Replica چه اتفاقی می‌افتد.

---

## ۶. مراجع مستندات رسمی

- Apache Kafka Documentation — Architecture & Design: https://kafka.apache.org/documentation/#design
- Apache Kafka — KRaft (KIP-500) Overview: https://kafka.apache.org/documentation/#kraft
- Apache Kafka — Producer Configurations: https://kafka.apache.org/documentation/#producerconfigs
- Apache Kafka — Consumer Configurations & Cooperative Rebalancing: https://kafka.apache.org/documentation/#consumerconfigs
- Confluent — Exactly-Once Semantics (EOS) Design: https://www.confluent.io/blog/exactly-once-semantics-are-possible-heres-how-apache-kafka-does-it/

---

> **فصل قبلی:** [فصل ۰۰۷ — معماری‌های مدرن داده](../007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_Persian.md) | **فصل بعدی:** [فصل ۰۰۹ — Redpanda، Schema Registry، Avro و Protobuf](../009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_Persian.md)

</div>
