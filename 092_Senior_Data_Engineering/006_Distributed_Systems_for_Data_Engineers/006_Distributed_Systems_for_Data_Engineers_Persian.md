<div dir="rtl">

# فصل ۰۰۶: سیستم‌های توزیع‌شده برای مهندسان داده

[نسخه انگلیسی](006_Distributed_Systems_for_Data_Engineers_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

در پایان این فصل، قادر خواهید بود:

- استراتژی‌های **پارتیشن‌بندی و شاردینگ (Partitioning/Sharding)** با کلیدهای هش طراحی کرده و **پارتیشن‌های داغ و کجی داده (Hot Partitions / Data Skew)** را با تکنیک Salting مهار کنید.
- ساختار داخلی **تکثیر (Replication)** شامل Leader-Follower، حد نصاب (Quorum)، رپلیکاهای همگام Kafka (`ISR`) و **پروتکل‌های اجماع** (Raft / KRaft) را تشریح نمایید.
- قضایای **CAP** و **PACELC** را برای تصمیم‌گیری میان سازگاری (Consistency) و تأخیر (Latency) در سیستم‌های ذخیره‌سازی و استریمینگ به کار ببرید.
- معناشناسی تحویل پیام شامل **At-most-once**، **At-least-once** و **Exactly-once** را تفکیک کرده و صحت سرتاسری عملی را با **Idempotency و Deduplication** پیاده‌سازی کنید.
- چالش‌های **فشار معکوس (Backpressure)**، **انحراف ساعت (Clock Skew)** و **حالت‌های شکست توزیع‌شده (Split-Brain و Workerهای زامبی)** را کنترل نمایید.

**پیش‌نیازها:** تکمیل [فصل ۰۰۵](../005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_Persian.md).

مثال قابل اجرای مرتبط در این مخزن: [../examples/003_partitioned_event_stream_sim.py](../examples/003_partitioned_event_stream_sim.py)

---

## ۲. پارتیشن‌بندی، کلیدهای هش و مهار پارتیشن داغ

موتورهای داده توزیع‌شده (Kafka، Spark، ClickHouse، Cassandra) با تقسیم مجموعه‌داده میان **پارتیشن‌ها یا شاردهای مستقل** به مقیاس‌پذیری افقی دست می‌یابند.

```text
Incoming Events (key = tenant_id)
        |
        v
  hash(key) % N_partitions
        |
   +----+-------------------------+-------------------------+
   |                              |                         |
   v                              v                         v
[Partition 0]               [Partition 1]             [Partition 2]
tenant_A (90% traffic!)     tenant_B (5%)             tenant_C (5%)
---> HOT PARTITION / SKEW!  ---> Underutilized        ---> Underutilized
```

### ۲.۱ مهار کجی داده با تکنیک نمک‌پاشی کلید (Key Salting)

وقتی یک حساب پرمصرف یا مستأجر سازمانی ۸۰٪ ترافیک را تولید کند، یک پارتیشن CPU، دیسک و Consumer Lag را اشباع می‌کند در حالی که سایر پارتیشن‌ها بیکار می‌مانند. **Key Salting** یک پسوند محدود (`0..K-1`) به کلیدهای داغ اضافه می‌کند تا بار آن‌ها میان `K` پارتیشن پخش شود و سپس با تجمیع دومرحله‌ای نتیجه نهایی محاسبه گردد.

```python
import hashlib


def route_partition(entity_key: str, num_partitions: int, salt_buckets: int = 1, salt_seed: int = 0) -> int:
    """Route a record deterministically; apply bounded salting for skewed hot keys."""
    effective_key = entity_key if salt_buckets <= 1 else f"{entity_key}#salt_{salt_seed % salt_buckets}"
    digest = hashlib.blake2b(effective_key.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % num_partitions
```

> **بده‌بستان Salting:** نمک‌پاشی ترتیب دقیق به ازای هر کلید را در سطح پارتیشن‌ها می‌شکند. از آن برای تجمیع‌ها و افزایش توان عملیاتی استفاده کنید، یا **Salting هدفمند** را صرفاً روی کلیدهای سنگین شناخته‌شده اعمال کنید تا ترتیب کلیدهای عادی حفظ شود.

---

## ۳. تکثیر، حد نصاب (Quorum)، ISR و اجماع

### ۳.۱ Leader-Follower، ISR و ریاضیات Quorum

- **تکثیر رهبر-پیرو (Leader-Follower):** تمام نوشتن‌ها به رهبر پارتیشن ارسال می‌شود و پیروان لاگ الحاقی را تکثیر می‌کنند.
- **رپلیکاهای همگام (ISR در Kafka/Redpanda):** پیروانی که در بازه `replica.lag.time.max.ms` همگام مانده‌اند. ترکیب `acks=all` با `min.insync.replicas=2` (با ضریب تکثیر ۳) تضمین می‌کند رکورد ثبت‌شده در برابر از کار افتادن یک بروکر بدون از دست رفتن داده دوام بیاورد.
- **اجماع حد نصاب (`W + R > N`):** در سیستم‌های بدون رهبر (Dynamo/Cassandra)، نوشتن روی `W` نود و خواندن از `R` نود از مجموع `N` رپلیکا تضمین می‌کند حداقل یک رپلیکا آخرین نسخه نوشته‌شده را دارد (مثلاً `N=3, W=2, R=2`).
- **اجماع Raft / KRaft:** در هر دوره از طریق رأی اکثریت (`floor(N/2) + 1`) یک رهبر واحد انتخاب کرده و لاگ ماشین حالت را تکثیر می‌کند. **KRaft** در Kafka جایگزین ZooKeeper شده است تا ناهماهنگی ابرداده و Split-Brain حذف شود.

### ۳.۲ قضایای CAP و PACELC

- **قضیه CAP:** هنگام وقوع جدایی شبکه (**P**artition)، سیستم توزیع‌شده باید میان **C**onsistency (رد یا مسدود کردن درخواست برای جلوگیری از خواندن داده کهنه) یا **A**vailability (پاسخ‌گویی حتی با داده بالقوه کهنه) یکی را انتخاب کند.
- **قضیه PACELC (کاربردی‌تر):** *اگر* جدایی شبکه (**P**) رخ دهد، توازن بین **A** و **C** است؛ *وگرنه* (**E**lse، در شرایط عادی!)، توازن میان **L**atency (تأخیر) و **C**onsistency است.
  - مثال: Kafka با `acks=all` گزینه **PC/EC** را انتخاب می‌کند (تأخیر بیشتر برای دوام داده)؛ در حالی که `acks=1` سازگاری را فدای تأخیر کمتر (**PA/EL**) می‌کند.

---

## ۴. معناشناسی تحویل پیام و Idempotency سرتاسری

| معناشناسی | سازوکار | رفتار هنگام خطا | کاربرد واقعی |
| :--- | :--- | :--- | :--- |
| **حداکثر یک‌بار (At-Most-Once)** | ثبت Offset *پیش* از پردازش | سریع؛ در صورت کرش Worker حین پردازش پیام از دست می‌رود | متریک‌های تقریبی و تله‌متری غیرحیاتی |
| **حداقل یک‌بار (At-Least-Once)** | ابتدا پردازش، *سپس* ثبت Offset | بدون از دست رفتن داده؛ هنگام کرش/Timeout تکرار رخ می‌دهد | پیش‌فرض استاندارد صنعت برای خطوط Kafka/SQS |
| **دقیقاً یک‌بار (Exactly-Once)** | تولیدکننده ایدمپوتنت + تراکنش Kafka + مقصد تراکنشی | بیشترین پیچیدگی و سربار تأخیر | دفاتر کل مالی، جریان‌های Kafka-به-Kafka در Flink/Streams |

**قانون طلایی مهندسی داده:** دست‌یابی به «دقیقاً یک‌بار» بین سیستم‌های مختلف (مثل Kafka به Python به PostgreSQL) در عمل از طریق **تحویل At-Least-Once + مصرف‌کننده/مقصد ایدمپوتنت** (ذخیره همزمان `event_id` یا `partition + offset` درون همان تراکنش مقصد) محقق می‌شود.

```text
[Broker Partition] --(At-Least-Once)--> [Worker] --(Single Sink TX: UPSERT data + record event_id)--> [Target DB]
                                             |
                                      Crash before offset commit?
                                      Re-delivery hits ON CONFLICT DO NOTHING -> Zero Duplicates!
```

---

## ۵. فشار معکوس (Backpressure)، زمان توزیع‌شده و حالت‌های شکست

### ۵.۱ فشار معکوس و کنترل جریان
وقتی بالادست ۱۰۰ هزار رویداد در ثانیه تولید می‌کند اما انبار داده پایین‌دستی تنها ۴۰ هزار رویداد را جذب می‌کند، صف‌های نامحدود در حافظه باعث کرش زنجیره‌ای OOM می‌شوند. **Backpressure** را این‌گونه اعمال کنید:
- مصرف Pull-based (مصرف‌کنندگان Kafka فقط هنگام آمادگی با `max.poll.records` دسته جدید می‌کشند).
- صف‌های با ظرفیت محدود (`asyncio.Queue(maxsize=1000)`) که هنگام پر شدن تولیدکننده را متوقف می‌کنند.
- بافرینگ پایدار روی دیسک در Kafka/Redpanda برای جذب پیک ترافیک تا زمان مقیاس‌گیری مصرف‌کنندگان.

### ۵.۲ انحراف ساعت و Event Time در برابر Processing Time
ساعت‌های دیواری فیزیکی (`CLOCK_REALTIME`) بین سرورها انحراف دارند و با تنظیم NTP ممکن است به عقب برگردند.
- هرگز برای تعیین ترتیب علّی بین دو نود به ساعت دیواری تکیه نکنید؛ برای Timeoutهای محلی از **ساعت یکنوا (Monotonic Clock)** و برای ترتیب‌دهی از **شماره توالی منطقی / Kafka Offset** استفاده کنید.
- در تحلیل جریانی، **Event Time** (زمان وقوع رویداد) را از **Processing Time** (زمان رسیدن به سرور) جدا کرده و با **Watermark** پنجره داده‌های دیررس را محدود کنید.

### ۵.۳ حالت‌های شکست و پیشگیری از Split-Brain
- **جدایی شبکه و Split-Brain:** دو نود همزمان خود را رهبر فعال می‌پندارند و نوشتن‌های متعارض می‌پذیرند. راهکار پیشگیری، استفاده از **حد نصاب اکثریت** (تعداد نود فرد: ۳ یا ۵) و **Fencing Token** (شماره دوره یکنوا صعودی که لایه ذخیره‌سازی بررسی می‌کند تا نوشتن Workerهای زامبی قدیمی رد شود) است.
- **خطاهای خاکستری و مکث‌های GC:** یک Worker به مدت ۴۰ ثانیه متوقف می‌شود، اجاره (Lease) خود را از دست می‌دهد و پس از بیداری تصور می‌کند هنوز مالک پارتیشن است. توکن‌های Fencing و Timeoutهای دقیق Lease از یکپارچگی داده محافظت می‌کنند.

---

## ۶. اشتباهات و دام‌های رایج

۱. **تنظیم `replication.factor=3` همراه با `acks=1`:** اگر رهبر نوشتن را تأیید کند و بلافاصله پیش از تکثیر روی پیروان کرش کند، با وجود ۳ رپلیکا داده به صورت خاموش از دست می‌رود.
۲. **انتخاب کلید پارتیشن با کاردینالیتی پایین:** پارتیشن‌بندی Kafka بر اساس `country` یا فیلد بولی بیش از ۷۰٪ بار را روی یک پارتیشن متمرکز کرده و کل گروه مصرف‌کننده را گلوگاه می‌کند.
۳. **استقرار کلاسترهای اجماع با تعداد نود زوج (۲ یا ۴ نود):** کلاستر ۴ نودی Raft برای حد نصاب به ۳ نود نیاز دارد و درست مانند کلاستر ۳ نودی تنها ۱ خرابی را تحمل می‌کند، اما هزینه و تأخیر بیشتری دارد.
۴. **تکرار خودکار درخواست شبکه بدون کلید Idempotency:** خطای Timeout در کلاینت به معنای شکست اجرا در سرور نیست؛ تکرار کورکورانه عملیات غیرایدمپوتنت باعث ثبت تکراری تراکنش مالی یا تورم آمار درآمد می‌شود.

---

## ۷. تمرین عملی: شبیه‌سازی جریان رویداد پارتیشن‌بندی‌شده

شبیه‌ساز جریان پارتیشن‌بندی‌شده مخزن را اجرا کنید تا پارتیشن‌بندی، کجی کلید داغ، تلاش مجدد و حذف تکرار ایدمپوتنت را در عمل مشاهده کنید:

```bash
python examples/003_partitioned_event_stream_sim.py
```

در شل‌های خودکار ویندوز:

```powershell
cmd /c python examples/003_partitioned_event_stream_sim.py
```

**تکلیف شما:**
۱. فایل [../examples/003_partitioned_event_stream_sim.py](../examples/003_partitioned_event_stream_sim.py) را بررسی کرده و توزیع بار پارتیشن‌ها را پیش و پس از تزریق یک کلید داغ (`tenant_vip` با تولید ۶۰٪ کل رویدادها) اندازه‌گیری کنید.
۲. قابلیت **Salting (`salt_buckets=4`)** را برای `tenant_vip` فعال کرده و کاهش نسبت کجی بیشینه به میانگین پارتیشن را ثبت کنید.
۳. نرخ کرش شبیه‌سازی‌شده ۱۵٪ را *پس از* نوشتن در مقصد اما *پیش از* ثبت Offset تزریق کرده و راستی‌آزمایی کنید که مخزن Deduplication ایدمپوتنت شمارش نهایی رکوردهای یکتا را دقیق نگه می‌دارد.

**معیارهای پذیرش:**
- نسبت کجی (`max_partition_events / avg_partition_events`) پس از Salting کلیدهای داغ به شکل محسوس کاهش یابد.
- تحت بازتحویل شبیه‌سازی‌شده At-Least-Once، هیچ رکورد تکراری در وضعیت نهایی ظاهر نشود.
- هر پارتیشن شماره توالی‌های محلی خود را به صورت کاملاً صعودی پردازش کند.

---

## ۸. مستندات رسمی و منابع

- [Apache Kafka — KRaft Consensus & Replication Design](https://kafka.apache.org/documentation/#design_replicatedlog)
- [Apache Flink — Event Time, Watermarks, and Backpressure](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)
- [Martin Kleppmann — How to Do Distributed Locking (Fencing Tokens)](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)
- [Daniel Abadi — Problems with CAP, and Yahoo's Little Known NoSQL System (PACELC)](https://dbmsmusings.blogspot.com/2010/04/problems-with-cap-and-yahoos-little.html)

---

**مسیر مطالعه:** [قبلی: فصل ۰۰۵ — خطوط لوله ETL، ELT و دریافت داده](../005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_Persian.md) | [بعدی: فصل ۰۰۷ — معماری‌های داده: Lambda، Kappa و Medallion](../007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_Persian.md)

</div>
