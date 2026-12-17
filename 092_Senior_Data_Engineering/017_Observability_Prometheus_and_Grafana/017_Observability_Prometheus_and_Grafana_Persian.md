<div dir="rtl">

# فصل ۰۱۷: مشاهده‌پذیری، Prometheus و Grafana

> **ناوبری:** [English Version (نسخه انگلیسی)](./017_Observability_Prometheus_and_Grafana_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرای آزمایشگاه](../RUNNING_Persian.md)

---

## اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل، شما قادر خواهید بود:
- **چهار سیگنال طلایی پایپ‌لاین‌های داده** (توان عملیاتی، تازگی/تاخیر سرتاسری، نرخ خطا/DLQ و اشباع شامل Consumer Lag و Backpressure) را ابزارگذاری و پایش کنید.
- معماری درونی **Prometheus** (مدل Pull/Scrape، Service Discovery، اکسپورترها و چهار نوع متریک **Counter**، **Gauge**، **Histogram** و **Summary**) را تشریح کرده و کوئری‌های دقیق **PromQL** با توابع `rate()`، `increase()` و `histogram_quantile()` بنویسید.
- حیاتی‌ترین متریک‌های پروداکشن را برای **Kafka/Redpanda**، **Apache Flink** و **ClickHouse** شناسایی و روی آن‌ها هشداردهی هوشمند تنظیم کنید.
- داشبوردهای هدفمند **Grafana** و هشدارهای **چندنرخ-سوزش (Multi-Burn-Rate SLO Alerts)** طراحی کنید که خستگی هشدار را از بین برده و هر هشدار را به یک Runbook عملیاتی متصل نمایند.
- دفترچه‌های عیب‌یابی سیستماتیک را هنگام رشد Consumer Lag، تایم‌اوت شدن Checkpointهای Flink یا بروز خطای `Too many parts` در ClickHouse اجرا نمایید.

### پیش‌نیازها
- آشنایی عملی با Kafka، Flink، ClickHouse و استقرار در Docker/Kubernetes (فصول ۰۰۸ تا ۰۱۶).
- فایل‌های مرجع محیط کار: [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py) و [`../lab/monitoring/prometheus.yml`](../lab/monitoring/prometheus.yml).

---

## مفاهیم کلیدی و سازوکارهای درونی

### ۱. چهار سیگنال طلایی برای پایپ‌لاین‌های داده
سیگنال‌های طلایی کلاسیک SRE در وب باید برای سیستم‌های ناهمگام و با وضعیت داده بازتعریف شوند:

| سیگنال طلایی | معنا در پلتفرم داده | نمونه متریک اصلی | نمونه SLO |
| :--- | :--- | :--- | :--- |
| **توان عملیاتی (Throughput)** | نرخ رکوردها/بایت‌های ورودی و خروجی در ثانیه | `rate(pipeline_records_ingested_total[5m])` | افت بیش از ۴۰٪ نسبت به میانگین ۷ روزه = هشدار |
| **تازگی / تاخیر (Freshness)** | سن سرتاسری داده (`ingest_time - event_time` یا Watermark Lag) | `histogram_quantile(0.99, ...)` / `flink_watermark_lag_ms` | تازگی صدک ۹۹ کمتر از `120 seconds` |
| **نرخ خطا / DLQ** | نقض اسکیما، پیام‌های سمی و خطای نوشتن در مقصد | `rate(pipeline_dlq_records_total[5m]) / rate(ingested[5m])` | نسبت DLQ کمتر از `0.5%` در پنجره ۱۵ دقیقه‌ای |
| **اشباع (Saturation)** | انباشت صف، فشار برگشتی، صف Merge و فشار حافظه | `kafka_consumergroup_lag`، `backPressuredTimeMsPerSecond` | بازگشت Lag به صفر در ۱۰ دقیقه؛ Backpressure زیر `20%` |

### ۲. معماری Prometheus و انواع متریک‌ها
پرامیتئوس بر اساس **مدل Pull (Scrape)** کار می‌کند؛ به‌طور دوره‌ای اندپوینت `/metrics` سرویس‌های کشف‌شده (از طریق Kubernetes SD، Consul یا پیکربندی ایستا) را می‌خواند، در TSDB محلی ذخیره می‌کند و هشدارها را به **Alertmanager** می‌فرستد:

```text
+-------------------+   HTTP GET /metrics   +--------------------+   PromQL   +-------------------+
| Kafka Exporter    | <--------------------+                    | <----------+ Grafana Dashboards|
| Flink PromReport  | <--------------------+  Prometheus Server |            +-------------------+
| ClickHouse /metr. | <--------------------+  (Scrape + TSDB +  |
| Custom Py Service | <--------------------+   Rule Evaluator)  | --alerts-> +-------------------+
+-------------------+                       +--------------------+            | Alertmanager      |
        ^                                                                     | (Dedupe/Route ->  |
        | Service Discovery (K8s Pods / Static Targets)                       |  PagerDuty/Slack) |
                                                                              +-------------------+
```

**انتخاب صحیح نوع متریک:**
- **Counter:** شمارنده تجمعی صعودی که فقط با ریستارت سرویس صفر می‌شود. *هرگز Counter خام را رسم نکنید*؛ همیشه با `rate()` یا `increase()` استفاده کنید. مثال: `records_processed_total`، `dlq_events_total`.
- **Gauge:** مقدار لحظه‌ای که بالا و پایین می‌رود. مثال: `kafka_consumer_lag`، `clickhouse_active_parts`، `jvm_heap_used_bytes`.
- **Histogram:** مشاهدات را در سطل‌های `_bucket{le="..."}` همراه با `_sum` و `_count` می‌شمارد. **قابل تجمیع در تمام پادها و رپلیکاها** با `sum by (le) (rate(..._bucket[5m]))` و `histogram_quantile()`! در پایپ‌لاین‌های توزیع‌شده همواره Histogram را بر Summary ترجیح دهید.
- **Summary:** صدک‌ها را در سمت کلاینت یک فرآیند محاسبه می‌کند و **قابل تجمیع میان چند پاد نیست** (میانگین گرفتن از p99 ده TaskManager از نظر ریاضی غلط است).

### ۳. متریک‌های بحرانی پروداکشن به تفکیک موتور

| موتور | نام متریک / سیگنال | وضعیت سالم | معنای خرابی و ریشه مشکل |
| :--- | :--- | :--- | :--- |
| **Kafka / Redpanda** | `kafka_consumergroup_lag` | ثابت یا در حال بازگشت به ۰ | کرش مصرف‌کننده، کندی مقصد یا کجی پارتیشن (Skew) |
| **Kafka / Redpanda** | `kafka_server_replicamanager_underreplicatedpartitions` | **دقیقاً `0`** | خرابی دیسک بروکر، اشباع شبکه یا مکث طولانی GC |
| **Kafka / Redpanda** | مصرف دیسک بروکر و درصد بیکاری Network Handler | دیسک `< 75%`، Idle `> 30%` | اشتباه در Retention یا اشباع کارت شبکه |
| **Apache Flink** | `flink_taskmanager_job_task_backPressuredTimeMsPerSecond` | `< 200 ms/s` | گلوگاه در Sink (ClickHouse/S3) یا کلید داغ (Hot Key) |
| **Apache Flink** | `lastCheckpointDuration` و `numberOfFailedCheckpoints` | `< 50%` بازه؛ `0` خطا | فشار I/O روی RocksDB، محدودیت S3 یا Backpressure شدید |
| **Apache Flink** | `numRestarts` و تاخیر `currentInputWatermark` | `0` ریستارت؛ تاخیر `< SLA` | چرخه OOM، خطای کنترل‌نشده Deserialization یا پارتیشن بیکار |
| **ClickHouse** | `ClickHouseAsyncMetrics_MaxPartCountForPartition` | `< 100` (هشدار `> 300`) | درج‌های ریز بدون دسته‌بندی که تردهای Merge را اشباع می‌کنند |
| **ClickHouse** | `ClickHouseMetrics_Merge` و `BackgroundMergesPoolTask` | پایدار و بسیار زیر سقف | عقب‌افتادگی Merge منجر به رد شدن درج با `Too many parts` |
| **ClickHouse** | زمان کوئری p95/p99 و `MemoryTracking` | زیر `75%` سقف RAM | نبود فیلتر کلید اصلی، `JOIN` یا `GROUP BY` سنگین |

### ۴. هشداردهی Multi-Burn-Rate و دفترچه عیب‌یابی سریع
به جای بیدار کردن مهندسان آنکال با جهش‌های لحظه‌ای پرنویز (`lag > 1000`)، از **هشدارهای پایدار و عمل‌محور** استفاده کنید:
- **هشدار بحرانی (PagerDuty / بر مبنای علامت):** تنها زمانی پیج کنید که بودجه خطای SLO کسب‌وکار با سرعت بالا در حال سوختن است (مثلاً نرخ سوزش هم‌زمان در پنجره ۵ دقیقه و ۱ ساعت بیش از ۱۴.۴ برابر، یعنی تخلیه بودجه ۳۰ روزه در ۲ ساعت).
- **هشدار پیشگیرانه (Slack / بر مبنای علت):** زمانی که نشانگرهای پیشرو افت می‌کنند (تعداد پارت‌های ClickHouse > 250، دیسک بروکر > 75% یا طولانی شدن Checkpoint در Flink).

**دفترچه عیب‌یابی سریع — «رشد پیوسته Consumer Lag»:**
1. **بررسی Backpressure در Flink/مصرف‌کننده:** آیا `backPressuredTimeMsPerSecond` روی اپراتور Sink نزدیک `1000 ms/s` است؟
   - *اگر بله:* مشکل در لایه پایین‌دست است! `MaxPartCountForPartition` و صف Merge در ClickHouse یا خطای 503 در S3 را چک کنید.
   - *اگر خیر:* مشکل درون خود مرحله پردازش است (اشباع CPU، مکث GC، کلید داغ یا فراخوانی کند API بیرونی).
2. **بررسی کجی پارتیشن (Partition Skew):** مقدار `kafka_consumergroup_lag` را به تفکیک `partition` ببینید. اگر ۱ پارتیشن ۹۵٪ Lag را دارد و ۱۱ پارتیشن دیگر صفرند، دچار **Hot Key** (مثل `tenant_id="default"` یا `null`) شده‌اید.
3. **مهار و بازیابی:** پادهای مصرف‌کننده را تا سقف تعداد پارتیشن‌ها با KEDA افزایش دهید، اندازه دسته Sink را تنظیم کنید یا غنی‌سازی‌های غیرحیاتی را موقتاً قطع کنید تا صف تخلیه شود.

---

## مثال‌ها و پیکربندی‌های پروداکشن

### ۱. پیکربندی Scrape در Prometheus (`prometheus.yml`)
هم‌راستا با [`../lab/monitoring/prometheus.yml`](../lab/monitoring/prometheus.yml) برای جمع‌آوری متریک از Redpanda/Kafka، Flink، ClickHouse و سرویس پایتون:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "/etc/prometheus/alerts/data_platform_rules.yml"

scrape_configs:
  - job_name: "redpanda_or_kafka"
    metrics_path: "/public_metrics"
    static_configs:
      - targets: ["redpanda:9644"]

  - job_name: "flink_cluster"
    static_configs:
      - targets: ["flink-jobmanager:9249", "flink-taskmanager:9249"]

  - job_name: "clickhouse"
    metrics_path: "/metrics"
    static_configs:
      - targets: ["clickhouse:9363"]

  - job_name: "python_lag_and_pipeline_monitor"
    static_configs:
      - targets: ["host.docker.internal:8000"]
```

### ۲. کوئری‌های کلیدی PromQL و قواعد هشدار عملیاتی
```yaml
# alerts/data_platform_rules.yml
groups:
  - name: data_pipeline_slos
    rules:
      # 1. Alert on sustained consumer lag growth (not brief spikes)
      - alert: KafkaConsumerLagSustainedGrowth
        expr: |
          sum by (consumergroup, topic) (kafka_consumergroup_lag) > 100000
          and deriv(sum by (consumergroup, topic) (kafka_consumergroup_lag)[15m:1m]) > 0
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Consumer lag growing continuously for {{ $labels.consumergroup }}"
          runbook_url: "https://wiki.internal/runbooks/kafka-lag-triage"

      # 2. Alert when DLQ error ratio breaches 1% over 10m
      - alert: HighPipelineDLQRatio
        expr: |
          (
            sum(rate(pipeline_dlq_records_total[10m]))
            / clamp_min(sum(rate(pipeline_records_ingested_total[10m])), 1)
          ) > 0.01
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "DLQ error ratio exceeded 1% (current: {{ $value | humanizePercentage }})"

      # 3. Alert on Flink chronic backpressure (>70% over 10m)
      - alert: FlinkOperatorBackpressured
        expr: |
          avg by (job_name, task_name) (
            flink_taskmanager_job_task_backPressuredTimeMsPerSecond
          ) > 700
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Flink task {{ $labels.task_name }} backpressured > 70%"

      # 4. Alert before ClickHouse hits max_parts_in_total (default 300)
      - alert: ClickHouseTooManyPartsRisk
        expr: ClickHouseAsyncMetrics_MaxPartCountForPartition > 200
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "ClickHouse partition part count at {{ $value }} (risk of insert rejection)"
```

### ۳. ابزارگذاری سرویس پایپ‌لاین پایتون با کتابخانه Prometheus
این الگو مکمل [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py) است و Counter، Histogram و Gauge با کاردینالیتی کنترل‌شده منتشر می‌کند:

```python
from prometheus_client import Counter, Gauge, Histogram, start_http_server
import time

RECORDS_INGESTED = Counter(
    "pipeline_records_ingested_total",
    "Total records consumed from Kafka",
    ["topic", "service"],
)
DLQ_RECORDS = Counter(
    "pipeline_dlq_records_total",
    "Total invalid records routed to DLQ",
    ["topic", "error_code"],
)
END_TO_END_LATENCY = Histogram(
    "pipeline_end_to_end_freshness_seconds",
    "Seconds elapsed between event_time and sink commit",
    ["service"],
    buckets=(0.1, 0.5, 1.0, 5.0, 15.0, 30.0, 60.0, 120.0, 300.0),
)
CONSUMER_LAG = Gauge(
    "pipeline_kafka_consumer_lag",
    "Current consumer group offset lag per topic partition",
    ["topic", "partition", "consumer_group"],
)


def start_metrics_endpoint(port: int = 8000) -> None:
    """Expose /metrics HTTP endpoint for Prometheus scraping."""
    start_http_server(port)


def observe_batch_commit(topic: str, service: str, count: int, freshness_sec: float) -> None:
    RECORDS_INGESTED.labels(topic=topic, service=service).inc(count)
    END_TO_END_LATENCY.labels(service=service).observe(freshness_sec)
```

---

## اشتباهات رایج و تله‌های عملیاتی

1. **استفاده از `irate()` در قواعد هشدار:** تابع `irate()` تنها بر مبنای دو نمونه آخر نرخ لحظه‌ای را حساب می‌کند و باعث هشدارهای کاذب ۱۵ ثانیه‌ای می‌شود. در قواعد Alert همیشه از `rate([5m])` یا `rate([10m])` استفاده کنید.
2. **قرار دادن مقادیر پرکاردینالیتی در برچسب‌های Prometheus:** گذاشتن `event_id`، `user_id` یا متن خام خطا در برچسب `DLQ_RECORDS` میلیون‌ها سری TSDB ساخته و Prometheus را دچار OOM می‌کند. برچسب‌ها را به Enumهای کوچک و بسته (`error_code`، `service`، `topic`) محدود کنید.
3. **هشداردهی صرف بر اساس آستانه عددی ثابت Lag:** تاپیکی با ورودی ۵۰۰٬۰۰۰ رویداد در ثانیه به شکل طبیعی ۱۰۰٬۰۰۰ تاخیر (معادل ۲۰۰ میلی‌ثانیه) دارد که کاملاً سالم است! همیشه بر اساس **تاخیر زمانی** (`lag / consumption_rate`) یا **مشتق مثبت پایدار (`deriv(...) > 0`)** هشدار بدهید.
4. **میانگین‌گیری از صدک‌ها میان پادها:** محاسبه `avg(summary_latency_p99)` روی چند پاد بی‌معناست. از **Histogram** و فرمول `histogram_quantile(0.99, sum by (le) (rate(pipeline_end_to_end_freshness_seconds_bucket[5m])))` استفاده کنید.
5. **پایش صرف زیرساخت (CPU/RAM) بدون تازگی داده:** یک مصرف‌کننده بن‌بست‌شده ۰٪ CPU و ۲۰٪ RAM مصرف می‌کند — تمام نمودارهای زیرساخت سبز هستند در حالی که داشبوردهای مدیریتی ۱۲ ساعت عقب مانده‌اند! همیشه روی **تازگی کسب‌وکار** و **افت توان عملیاتی به صفر** هشدار بگذارید.
6. **داشبوردهای شلوغ بدون سلسله‌مراتب یا Runbook:** چیدن ۴۰ نمودار نامرتب در یک صفحه Grafana عیب‌یابی بحران را کند می‌کند. داشبورد را از بالا به پایین بسازید: **خلاصه SLO -> سیگنال‌های طلایی -> متریک‌های درونی موتورها -> پیوند به لاگ و تریس**.

---

## تمرین عملی

### هدف
راه‌اندازی و توسعه آزمایشگاه مشاهده‌پذیری با استفاده از [`../lab/monitoring/prometheus.yml`](../lab/monitoring/prometheus.yml) و [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py) و شبیه‌سازی یک خرابی واقعی برای تایید فعال شدن هشدارها.

### مراحل انجام
1. سرویس‌های Prometheus، Grafana و پشته تله‌متری را مطابق [`../RUNNING_Persian.md`](../RUNNING_Persian.md) اجرا کرده و در آدرس `http://localhost:9090/targets` وضعیت `UP` تمام هدف‌ها را بررسی کنید.
2. اسکریپت [`../examples/007_prometheus_metrics_and_lag_monitor.py`](../examples/007_prometheus_metrics_and_lag_monitor.py) را اجرا کرده و خروجی خام متریک‌ها را در `http://localhost:8000/metrics` مشاهده نمایید.
3. سه کوئری PromQL زیر را در رابط Prometheus نوشته و یک داشبورد ۴ پنلی در Grafana بسازید:
   - توان عملیاتی ورودی (`sum(rate(pipeline_records_ingested_total[5m]))`).
   - تازگی صدک ۹۵ و ۹۹ سرتاسری (`histogram_quantile(0.99, sum by (le) (rate(..._bucket[5m])))`).
   - درصد خطای DLQ در بازه ۵ دقیقه‌ای.
   - مقدار Consumer Lag به تفکیک پارتیشن و متریک `ClickHouseAsyncMetrics_MaxPartCountForPartition`.
4. قواعد هشدار این فصل را به Prometheus اضافه کرده، سپس کندی Sink یا تزریق ۵٪ رکورد خراب را شبیه‌سازی کنید و گذار وضعیت هشدار را از `Inactive -> Pending -> Firing` مشاهده نمایید.

### معیارهای پذیرش
- صفحه `/targets` در Prometheus تمامی سرویس‌ها را `UP` با زمان Scrape زیر `500ms` نشان دهد.
- داشبورد Grafana به‌صورت زنده توان عملیاتی، تازگی p99، نسبت DLQ و Consumer Lag را بدون سری گمشده نمایش دهد.
- خرابی شبیه‌سازی‌شده با اطمینان هشدار `HighPipelineDLQRatio` یا `KafkaConsumerLagSustainedGrowth` را به وضعیت `Firing` ببرد و پس از رفع مشکل به‌طور خودکار برطرف شود.

---

## منابع و مستندات رسمی
- [Prometheus Querying Basics & PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus Histograms & Summaries Best Practices](https://prometheus.io/docs/practices/histograms/)
- [Google SRE Workbook — Alerting on SLOs (Multi-Burn-Rate)](https://sre.google/workbook/alerting-on-slos/)
- [Apache Flink Metrics & Prometheus Reporter](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/metrics/)
- [ClickHouse Built-in Prometheus Endpoint](https://clickhouse.com/docs/en/operations/server-configuration-parameters/settings#prometheus)
- [Grafana Dashboard Best Practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)

---

> **فصل قبلی:** [فصل ۰۱۶: داکر، کوبرنتیس و CI/CD برای پلتفرم‌های داده](../016_Docker_Kubernetes_and_CICD_for_Data/016_Docker_Kubernetes_and_CICD_for_Data_Persian.md) | **فصل بعدی:** [فصل ۰۱۸: مهندسی داده ابری در AWS و Azure](../018_Cloud_Data_Engineering_AWS_and_Azure/018_Cloud_Data_Engineering_AWS_and_Azure_Persian.md)

</div>
