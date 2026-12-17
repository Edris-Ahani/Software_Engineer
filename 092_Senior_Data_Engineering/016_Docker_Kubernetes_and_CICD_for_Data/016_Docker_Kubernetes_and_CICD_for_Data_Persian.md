<div dir="rtl">

# فصل ۰۱۶: داکر، کوبرنتیس و CI/CD برای پلتفرم‌های داده

> **ناوبری:** [English Version (نسخه انگلیسی)](./016_Docker_Kubernetes_and_CICD_for_Data_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرای آزمایشگاه](../RUNNING_Persian.md)

---

## اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل، شما قادر خواهید بود:
- ایمیج‌های **Docker** مقاوم و آماده پروداکشن برای بارهای کاری داده را با ساخت چندمرحله‌ای (Multi-Stage Builds)، تگ‌ها/Digestهای ثابت، کاربر غیرروت و مدیریت صحیح سیگنال `SIGTERM` (برای تخلیه بافرها و ثبت آفست‌های Kafka) بسازید.
- استقرارهای مقاوم **Kubernetes** را هم برای مصرف‌کنندگان بدون وضعیت (**Deployments**) و هم برای موتورهای با وضعیت (**StatefulSets** همراه با PVC، StorageClass، PodDisruptionBudget و Pod Anti-Affinity) معماری کنید.
- مقادیر `requests` و `limits` پردازنده و حافظه را (به‌ویژه برای JVM/RocksDB/ClickHouse) به‌گونه‌ای تنظیم کنید که از خطای `OOMKilled` (`Exit Code 137`) و CPU Throttling جلوگیری شود.
- مقیاس‌دهی خودکار مصرف‌کنندگان جریانی را بر اساس **Kafka Consumer Lag** با ابزار **KEDA** (`ScaledObject`) پیاده‌سازی نمایید.
- از **اپراتورهای پروداکشن کوبرنتیس** (**Strimzi** برای Kafka، **Flink Kubernetes Operator** و **Altinity ClickHouse Operator**) برای مدیریت اعلانی چرخه حیات کلاسترها بهره ببرید.
- پایپ‌لاین جامع **CI/CD و GitOps** برای مهندسی داده شامل Lint، آزمون واحد و یکپارچگی، کنترل سازگاری اسکیما/SQL و ارتقای بدون از دست رفتن داده در Flink با **Savepoint** طراحی کنید.

### پیش‌نیازها
- آشنایی عملی با Kafka، Flink و ClickHouse (فصول ۰۰۸ تا ۰۱۳).
- فایل مرجع محیط کار: [`../lab/docker-compose.yml`](../lab/docker-compose.yml).

---

## مفاهیم کلیدی و سازوکارهای درونی

### ۱. بهترین شیوه‌های Docker برای بارهای کاری داده
برخلاف APIهای وب بدون وضعیت، یک کانتینر داده اغلب حاوی **بافرهای تخلیه‌نشده Parquet/ClickHouse**، **آفست‌های ثبت‌نشده Kafka** یا **وضعیت RocksDB** است:
- **ساخت چندمرحله‌ای و ایمیج‌های ثابت:** کتابخانه‌های بومی C/C++ (`librdkafka`، `pyarrow`، `dbt`) را در مرحله `builder` کامپایل کرده و تنها فایل‌های زمان اجرا را به ایمیج نهایی سبک منتقل کنید. همیشه نسخه دقیق و Digest (`python:3.11.11-slim@sha256:...`) را پین کنید و هرگز از `:latest` استفاده نکنید.
- **اجرای غیرروت (Non-Root):** فرآیند را با یک UID غیرروت صریح (`USER 10001:10001`) اجرا کنید تا آسیب‌پذیری‌های کانتینر نتوانند به حجم‌های ذخیره‌سازی میزبان دسترسی یابند.
- **قالب Exec (`ENTRYPOINT ["python", "-u", "worker.py"]`) و مدیریت `SIGTERM`:** قالب Shell (`CMD python worker.py`) باعث می‌شود `/bin/sh -c` با PID 1 اجرا شده و سیگنال `SIGTERM` را ببلعد. همیشه قالب آرایه‌ای JSON استفاده کنید تا PID 1 سیگنال `SIGTERM` را دریافت کند، خواندن از Kafka را متوقف نماید، بافرها را در ClickHouse/S3 ذخیره کرده، آفست‌ها را همگام ثبت کند و پیش از پایان `terminationGracePeriodSeconds` (`SIGKILL`) با کد `0` خارج شود.

### ۲. مبانی کوبرنتیس برای مهندسان داده
تفاوت یک کلاستر شکننده توسعه با یک پلتفرم پروداکشن مقاوم، در انتخاب صحیح ساختارهای محافظتی کوبرنتیس است:

| مولفه | سرویس‌های بدون وضعیت (Consumers, Spark Drivers) | موتورهای با وضعیت (Kafka, ClickHouse, Flink JM) |
| :--- | :--- | :--- |
| **کنترلر بار کاری** | `Deployment` (نام‌های موقت پاد) | `StatefulSet` (DNS پایدار `broker-0` و استقرار ترتیبی) |
| **ذخیره‌سازی** | دیسک موقت `emptyDir` (RAM/NVMe) | `volumeClaimTemplates` + `StorageClass` سریع (`gp3`/`io2`/`local-nvme`) |
| **پیکربندی و رمزها** | `ConfigMap` + External Secrets Operator / Vault | مشابه + گواهی‌های TLS و تنظیمات SASL JAAS |
| **محافظت دسترس‌پذیری** | `PodDisruptionBudget` (`minAvailable: 80%`) | `PodDisruptionBudget` (`maxUnavailable: 1`) + `podAntiAffinity` میان AZها |
| **پروب‌های سلامت** | `livenessProbe` + `readinessProbe` | `startupProbe` (حیاتی برای بازیابی کند WAL!) + `readinessProbe` |

**پیشگیری از `OOMKilled` (`Exit 137`) و Guaranteed QoS:**
- برای پایگاه‌داده‌های با وضعیت و موتورهای JVM (Flink/Kafka)، مقدار **`requests.memory == limits.memory`** را برابر قرار دهید تا کلاس **Guaranteed QoS** فعال شده و kubelet تحت فشار حافظه نود، پادهای بروکر را حذف نکند.
- در کانتینرهای JVM، حافظه Heap را روی **۵۰ تا ۶۵ درصد حد کانتینر** (`-XX:MaxRAMPercentage=60.0`) تنظیم کنید تا فضای کافی برای RocksDB off-heap، بافرهای مستقیم Netty و Page Cache سیستم‌عامل باقی بماند.
- از تنظیم `limits.cpu` بسیار تنگ روی پادهای حساس به تاخیر (Kafka/ClickHouse) بپرهیزید؛ سهمیه‌بندی Linux CFS باعث جهش شدید تاخیر صدک ۹۹ می‌شود.

### ۳. مقیاس‌دهی خودکار با KEDA و اپراتورهای پروداکشن
مقیاس‌دهی استاندارد HPA کوبرنتیس بر مبنای CPU/RAM برای مصرف‌کنندگان I/O-bound کافکا یک شاخص با تاخیر است. **KEDA (Kubernetes Event-driven Autoscaling)** مستقیماً متادیتای بروکر Kafka را خوانده و تعداد پادهای مصرف‌کننده را متناسب با Lag مقیاس می‌دهد (حداکثر برابر با تعداد پارتیشن‌های تاپیک!).

**اپراتورهای پروداکشن کوبرنتیس** دانش عملیاتی Day-2 SRE را در قالب CRD پیاده‌سازی می‌کنند:
- **Strimzi Kafka Operator:** خودکارسازی کلاسترهای Kafka KRaft، ارتقای تدریجی بروکرها، توازن مجدد پارتیشن با Cruise Control، چرخش خودکار گواهی TLS و مدیریت اعلانی تاپیک‌ها.
- **Apache Flink Kubernetes Operator:** مدیریت چرخه حیات `FlinkDeployment`، **تهیه خودکار Savepoint پیش از ارتقا**، مدیریت HA و مقیاس‌دهی واکنشی.
- **Altinity ClickHouse Operator:** مدیریت کلاسترهای چندشارد/چندرپلیکای `ClickHouseInstallation`، کلاسترهای Keeper، انتشار اسکیما و ارتقای بدون قطعی.

### ۴. معماری CI/CD و GitOps برای پلتفرم‌های داده
```text
[ Developer PR ]
       |
       v
+-----------------------------------------------------------------------+
| CI Pipeline (GitHub Actions / GitLab CI)                              |
|  1. Lint & Static Checks (ruff, sqlfluff, yamllint, hadolint)         |
|  2. Schema & Contract Gate (Avro/Protobuf BACKWARD compatibility)     |
|  3. Unit + Ephemeral Integration Tests (Testcontainers / Docker Comp.)|
|  4. Build Immutable Container Image + Trivy CVE Scan + Push Digest    |
+----------------------------------+------------------------------------+
                                   | PR Merged to main
                                   v
+-----------------------------------------------------------------------+
| GitOps Continuous Delivery (Argo CD / Flux)                           |
|  - Updates image digest in Helm/Kustomize repo (declarative state)    |
|  - Flink Operator: upgradeMode: savepoint -> stops job -> takes       |
|    consistent Savepoint to S3 -> starts new image from Savepoint      |
|  - Post-deploy Smoke Test + Prometheus SLO Burn Check -> Auto-Rollback|
+-----------------------------------------------------------------------+
```

---

## مثال‌ها و پیکربندی‌های پروداکشن

### ۱. Dockerfile چندمرحله‌ای مقاوم با خروج ایمن
این الگو نحوه بسته‌بندی سرویس‌های پایتونی دریافت داده در کنار [`../lab/docker-compose.yml`](../lab/docker-compose.yml) را برای محیط Kubernetes نشان می‌دهد:

```dockerfile
# Stage 1: Build dependencies in an isolated wheelhouse
FROM python:3.11.11-slim AS builder
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends gcc librdkafka-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# Stage 2: Minimal non-root runtime image
FROM python:3.11.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends librdkafka1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 dataeng \
    && useradd --uid 10001 --gid 10001 --shell /usr/sbin/nologin --create-home dataeng

WORKDIR /app
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels
COPY --chown=dataeng:dataeng src/ ./src/

USER 10001:10001
# Exec form ensures Python runs as PID 1 and receives SIGTERM directly
ENTRYPOINT ["python", "-m", "src.telemetry_consumer"]
```

### ۲. مدیریت ایمن `SIGTERM` برای مصرف‌کننده Kafka به ClickHouse (پایتون)
```python
import logging
import signal
import sys
from types import FrameType

logger = logging.getLogger("telemetry_consumer")
shutdown_requested = False


def handle_sigterm(signum: int, frame: FrameType | None) -> None:
    """Stop polling cleanly so in-flight batch flushes and offsets commit."""
    global shutdown_requested
    logger.info("Received signal %s; initiating graceful drain...", signum)
    shutdown_requested = True


def run_consumer(consumer, sink, batch_size: int = 10000) -> None:
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    buffer: list[dict] = []

    try:
        while not shutdown_requested:
            msg = consumer.poll(timeout=1.0)
            if msg is None or msg.error():
                continue
            buffer.append(msg.value())
            if len(buffer) >= batch_size:
                sink.flush_batch(buffer)
                consumer.commit(asynchronous=False)
                buffer.clear()
    finally:
        # Final drain before Kubernetes sends SIGKILL
        if buffer:
            logger.info("Flushing final %d buffered records before exit...", len(buffer))
            sink.flush_batch(buffer)
            consumer.commit(asynchronous=False)
        consumer.close()
        logger.info("Consumer closed cleanly.")
        sys.exit(0)
```

### ۳. پیکربندی KEDA `ScaledObject` و ارتقای با Savepoint در Flink Operator
```yaml
# k8s/keda-telemetry-consumer.yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: telemetry-consumer-scaler
  namespace: data-platform
spec:
  scaleTargetRef:
    name: telemetry-consumer
  pollingInterval: 15
  cooldownPeriod: 120
  minReplicaCount: 2
  maxReplicaCount: 12        # Never exceed Kafka topic partition count!
  triggers:
    - type: kafka
      metadata:
        bootstrapServers: kafka-cluster-kafka-bootstrap.kafka.svc:9092
        consumerGroup: telemetry-clickhouse-ingestor
        topic: telemetry.raw.v1
        lagThreshold: "50000"
---
# k8s/flink-telemetry-job.yaml (Apache Flink Kubernetes Operator CRD)
apiVersion: flink.apache.org/v1beta1
kind: FlinkDeployment
metadata:
  name: telemetry-aggregator
  namespace: data-platform
spec:
  image: registry.internal/data/flink-telemetry:1.19.1-sha256-abc123
  flinkVersion: v1_19
  serviceAccount: flink-runner
  flinkConfiguration:
    state.backend.type: rocksdb
    state.checkpoints.dir: s3a://corp-flink-state/checkpoints/telemetry-agg
    state.savepoints.dir: s3a://corp-flink-state/savepoints/telemetry-agg
    execution.checkpointing.interval: "30000"
  jobManager:
    resource: { memory: "2048m", cpu: 1 }
  taskManager:
    resource: { memory: "4096m", cpu: 2 }
  job:
    jarURI: local:///opt/flink/usrlib/telemetry-aggregator.jar
    parallelism: 6
    upgradeMode: savepoint   # Guarantees zero state loss during rolling upgrades
```

---

## اشتباهات رایج و تله‌های عملیاتی

1. **نادیده گرفتن `SIGTERM` یا کوتاه بودن `terminationGracePeriodSeconds`:** مهلت پیش‌فرض کوبرنتیس ۳۰ ثانیه است. اگر مصرف‌کننده `SIGTERM` را دریافت نکند (به‌دلیل قالب Shell در `CMD`) یا تخلیه بافر ۴۵ ثانیه طول بکشد، kubelet سیگنال `SIGKILL` می‌فرستد و باعث درج تکراری و طوفان Rebalance در Kafka می‌شود.
2. **تنظیم `maxReplicaCount` در KEDA بیشتر از تعداد پارتیشن‌های Kafka:** پادهای اضافی ۱۰۰٪ بیکار می‌مانند چون هر پارتیشن Kafka در یک گروه مصرف‌کننده فقط به یک پاد اختصاص می‌یابد و صرفاً RAM/CPU هدر می‌رود.
3. **تنظیم `livenessProbe` تهاجمی روی پایگاه‌داده‌های با وضعیت:** اگر ClickHouse یا Kafka در حال بازیابی WAL پس از ریستارت باشد و `livenessProbe` پس از ۱۵ ثانیه آن را بکشد، سیستم وارد چرخه بی‌پایان `CrashLoopBackOff` می‌شود. همیشه یک `startupProbe` با مهلت کافی تعریف کنید.
4. **اجرای تمام رپلیکاهای `StatefulSet` روی یک نود یا یک AZ:** بدون `topologySpreadConstraints` یا `podAntiAffinity` ممکن است هر ۳ بروکر Kafka روی یک سرور فیزیکی قرار گیرند و خرابی یک سرور باعث قطعی کامل شود.
5. **ارتقای جاب‌های Flink در حالت `stateless`:** استقرار ایمیج جدید بدون `upgradeMode: savepoint` کل وضعیت پنجره‌های تجمیع، کش‌های حذف تکرار و آفست‌ها را پاک کرده و شما را ناچار به Backfill پرهزینه می‌کند.
6. **ذخیره رمزها به‌صورت متن ساده در Git یا `docker-compose.yml`:** نگهداری کلیدهای S3 یا رمز ClickHouse درون فایل‌های مانیفست باعث نشت اطلاعات در تاریخچه Git و etcd می‌شود. از External Secrets Operator متصل به AWS Secrets Manager یا Azure Key Vault استفاده کنید.

---

## تمرین عملی

### هدف
ممیزی فایل [`../lab/docker-compose.yml`](../lab/docker-compose.yml) از منظر آمادگی پروداکشن، کانتینرسازی یک مصرف‌کننده با خروج ایمن و نوشتن بسته مانیفست Kubernetes و CI.

### مراحل انجام
1. فایل [`../lab/docker-compose.yml`](../lab/docker-compose.yml) را بررسی کرده و تمام شکاف‌های آن را با استانداردهای پروداکشن Kubernetes فهرست کنید (تگ ایمیج‌ها، محدودیت منابع، Healthcheck، کاربر غیرروت، دیسک پایدار و سیاست Restart).
2. یک `Dockerfile` چندمرحله‌ای برای مصرف‌کننده تله‌متری پایتون با تگ ثابت، کاربر غیرروت `10001` و `ENTRYPOINT` آرایه‌ای بسازید و با `docker inspect` غیرروت بودن آن را تایید کنید.
3. خروج ایمن را به صورت محلی آزمایش کنید: کانتینر را اجرا کرده، دستور `docker kill --signal=SIGTERM <container_id>` را ارسال کنید و در لاگ‌ها تخلیه نهایی بافر و کد خروج `0` را در کمتر از ۵ ثانیه تایید نمایید.
4. یک بسته مانیفست Kubernetes بنویسید شامل:
   - یک `Deployment` با کلاس حافظه Guaranteed QoS، مقدار `terminationGracePeriodSeconds: 60`، `readinessProbe` و `PodDisruptionBudget`.
   - یک KEDA `ScaledObject` که هنگام عبور Kafka Lag از `25000` تعداد پادها را بین ۲ تا ۶ مقیاس دهد.
5. یک گردش‌کار GitHub Actions (`.github/workflows/data-ci.yml`) بنویسید که روی هر Pull Request ابزارهای `ruff`، `sqlfluff`، آزمون‌های `pytest` و ساخت ایمیج Docker را اجرا کند.

### معیارهای پذیرش
- خروجی `docker run --rm <image> id` مقدار `uid=10001` را گزارش دهد نه `uid=0(root)`.
- ارسال `SIGTERM` موجب تخلیه تمیز بافر و کد خروج دقیق `0` شود (قابل تایید با `docker inspect --format='{{.State.ExitCode}}'`).
- دستور `kubectl apply --dry-run=client` (یا `kubeconform`) تمام فایل‌های YAML را بدون هیچ خطای اسکیما تایید کند.
- پایپ‌لاین CI در صورت خطای Lint یا شکستن سازگاری اسکیما فوراً خطا داده و مانع Merge شود.

---

## منابع و مستندات رسمی
- [Docker Multi-Stage Builds & Best Practices](https://docs.docker.com/build/building/multi-stage/)
- [Kubernetes StatefulSets & Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [KEDA Apache Kafka Scaler Documentation](https://keda.sh/docs/latest/scalers/apache-kafka/)
- [Strimzi Kafka Operator for Kubernetes](https://strimzi.io/docs/operators/latest/overview.html)
- [Apache Flink Kubernetes Operator — Job Management & Savepoints](https://nightlies.apache.org/flink/flink-kubernetes-operator-docs-main/docs/custom-resource/job-management/)
- [Altinity ClickHouse Operator for Kubernetes](https://docs.altinity.com/clickhouseoperator/)

---

> **فصل قبلی:** [فصل ۰۱۵: معماری‌های Data Lakehouse](../015_Data_Lakehouse_Architectures/015_Data_Lakehouse_Architectures_Persian.md) | **فصل بعدی:** [فصل ۰۱۷: مشاهده‌پذیری، Prometheus و Grafana](../017_Observability_Prometheus_and_Grafana/017_Observability_Prometheus_and_Grafana_Persian.md)

</div>
