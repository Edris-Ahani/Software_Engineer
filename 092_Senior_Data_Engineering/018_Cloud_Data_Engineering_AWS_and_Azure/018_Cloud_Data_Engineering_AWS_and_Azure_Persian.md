<div dir="rtl">

# فصل ۰۱۸: مهندسی داده ابری در AWS و Azure

> **ناوبری:** [English Version (نسخه انگلیسی)](./018_Cloud_Data_Engineering_AWS_and_Azure_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرای آزمایشگاه](../RUNNING_Persian.md)

---

## اهداف یادگیری و پیش‌نیازها

### اهداف یادگیری
در پایان این فصل، شما قادر خواهید بود:
- تمام لایه‌های یک پلتفرم داده متن‌باز مدرن (Kafka، Flink، ClickHouse، Iceberg، Airflow، Kubernetes) را به شکل دقیق روی سرویس‌های مدیریت‌شده **AWS** و **Azure** نگاشت کرده و مصالحه‌های ساخت در برابر خرید (Build vs. Buy) را ارزیابی کنید.
- **شبکه خصوصی و امنیت بدون اعتماد (Zero-Trust)** را برای پلتفرم‌های داده با **IAM Roles (IRSA)** / **Azure Managed Identities (Workload Identity)**، ساب‌نت‌های خصوصی **VPC/VNet**، **PrivateLink / VPC Endpoints** و کلیدهای اختصاصی مشتری (**KMS / Key Vault CMK**) معماری نمایید.
- هزینه‌های پنهان قبض ابری را با مهندسی **FinOps** شناسایی و حذف کنید: حذف هزینه انتقال داده بین AZها، لایه‌بندی چرخه حیات S3/ADLS، فشرده‌سازی و هرس پارتیشن و انتخاب دقیق اندازه محاسبات به همراه نودهای Spot/Preemptible.
- معماری‌های متن‌باز را به قالب‌های تکرارپذیر زیرساخت به عنوان کد (Terraform) تبدیل کنید.

### پیش‌نیازها
- آشنایی با معماری‌های Lakehouse (فصل ۰۱۵)، کوبرنتیس و اپراتورها (فصل ۰۱۶) و مشاهده‌پذیری Prometheus/Grafana (فصل ۰۱۷).

---

## مفاهیم کلیدی و سازوکارهای درونی

### ۱. نگاشت کامل پشته متن‌باز به سرویس‌های AWS و Azure
یک مهندس ارشد داده **معماری‌های قابل حمل** را بر پایه پروتکل‌های باز (Kafka API، Iceberg/Parquet، Kubernetes، S3 API) بنا می‌کند و هوشمندانه از سرویس‌های مدیریت‌شده ابری برای کاهش بار عملیاتی بهره می‌برد:

| لایه پلتفرم | متن‌باز / خودمدیریت | آمازون وب سرویسز (AWS) | مایکروسافت آژور (Azure) | مصالحه کلیدی انتخاب |
| :--- | :--- | :--- | :--- | :--- |
| **ذخیره‌سازی شیءگرا** | MinIO / Ceph | **Amazon S3** | **Azure Data Lake Storage Gen2 (ADLS Gen2)** | ADLS Gen2 فضای نام سلسله‌مراتبی دارد؛ S3 استاندارد جهانی صنعت است |
| **استریمینگ رویداد** | Apache Kafka / Redpanda | **Amazon MSK** (Kafka) / **Kinesis Data Streams** | **Azure Event Hubs** (سازگار با پروتکل Kafka) | MSK تمام قابلیت‌های Kafka را حفظ می‌کند؛ Event Hubs/Kinesis بار مدیریت بروکر را کم می‌کنند |
| **پردازش جریانی** | Apache Flink روی K8s | **Managed Service for Apache Flink** / Flink روی EKS | **Flink روی AKS** / **Azure Stream Analytics** | Managed Flink عملیات را ساده می‌کند؛ EKS/AKS کنترل کامل بر نسخه و کانکتورها می‌دهد |
| **تحلیل و Lakehouse** | ClickHouse + Iceberg + Trino | **ClickHouse Cloud** / **Redshift** / **Athena + AWS Glue** | **ClickHouse Cloud** / **Microsoft Fabric** / **Synapse** / **Azure Databricks** | ClickHouse در تله‌متری زیرثانیه‌ای بی‌رقیب است؛ Athena/Databricks/Fabric در Lakehouse پتابایتی |
| **پلتفرم کانتینر** | Kubernetes + Operators | **Amazon EKS** (همراه با Karpenter) | **Azure Kubernetes Service (AKS)** | Karpenter و AKS نودها را سریع برای جاب‌های موجی Spark/Flink/KEDA مقیاس می‌دهند |
| **ارکستراسیون** | Apache Airflow / Dagster | **Amazon MWAA** / **AWS Step Functions** | **Azure Data Factory (ADF)** / Airflow روی AKS | MWAA/Airflow کد پایتون را قابل حمل نگه می‌دارد؛ ADF/Step Functions برای اتصال بومی ابری عالی‌اند |
| **متادیتا و رمزها** | Iceberg REST + Vault | **AWS Glue Catalog** + **Secrets Manager** + **KMS** | **Microsoft Purview / Unity Catalog** + **Key Vault** | کاتالوگ‌های باز Iceberg/Unity از قفل شدن به یک موتور کوئری جلوگیری می‌کنند |

### ۲. معماری امنیت ابری و شبکه خصوصی
پلتفرم‌های داده پروداکشن **هرگز** نباید تله‌متری خام، داده‌های PII مشتریان یا ترافیک S3 را از اینترنت عمومی عبور دهند و هرگز نباید کلیدهای دسترسی ایستا را درون پادها یا اسکریپت‌ها قرار دهند:

```text
+---------------------------------------------------------------------------------+
| Private VPC / VNet (Zero Public IPs on Data Nodes)                              |
|                                                                                 |
|  +------------------------------+      PrivateLink /      +------------------+  |
|  | EKS / AKS Private Subnets    | ---  Gateway Endpoint ->| S3 / ADLS Gen2   |  |
|  |  - Flink / Consumers         |  (Zero NAT GW Fees!)    | (SSE-KMS / CMK)  |  |
|  |  - Identity: IRSA / Workload |                         +------------------+  |
|  |    Identity (Short-Lived OIDC|                                               |
|  |    Tokens, Zero Static Keys) |      PrivateLink        +------------------+  |
|  +--------------+---------------+ ----------------------> | ClickHouse Cloud |  |
|                 | (Same-AZ Follower Fetch)                | / Redshift / DBX |  |
|                 v                                         +------------------+  |
|  +------------------------------+                                               |
|  | MSK / Event Hubs (TLS + IAM) | <--- KMS / Azure Key Vault (CMK Encryption)   |
|  +------------------------------+                                               |
+---------------------------------------------------------------------------------+
```

**کنترل‌های امنیتی غیرقابل مذاکره در ابر:**
1. **هویت پویا به جای کلید ایستا:** ServiceAccount کوبرنتیس را به **AWS IRSA / EKS Pod Identity** یا **Azure Workload Identity** متصل کنید تا پادها توکن‌های کوتاه‌مدت OIDC دریافت کرده و ریسک نشت `AWS_SECRET_ACCESS_KEY` به صفر برسد.
2. **شبکه‌سازی خصوصی (`PrivateLink` و Gateway Endpoints):** از **S3 Gateway Endpoints** (در AWS رایگان!) یا **Azure Private Endpoints** استفاده کنید تا پتابایت‌ها ترافیک Parquet از NAT Gateway (با هزینه حدود \$0.045 به ازای هر GB) عبور نکند و کاملاً درون شبکه خصوصی ابر باقی بماند.
3. **رمزنگاری در حالت سکون و انتقال:** TLS 1.3 را همه‌جا اجباری کرده و باکت‌های S3، دیسک‌های EBS/Managed و بروکرهای Kafka را با **کلیدهای تحت مدیریت مشتری (CMK)** در AWS KMS یا Azure Key Vault همراه با چرخش خودکار سالانه رمزنگاری کنید.
4. **محدودسازی اصل حداقل دسترسی روی پیشوندها:** هرگز `s3:*` روی `*` ندهید. هر نقش Flink/dbt را دقیقاً به پیشوند مربوطه (`s3://corp-lakehouse/silver/orders/*`) و ARN کلید KMS خاص محدود کنید.

### ۳. مهندسی FinOps و بهینه‌سازی هزینه‌های ابری
در مقیاس ترابایت تا پتابایت، معماری‌های ابری غیربهینه معمولاً **۴۰٪ تا ۷۰٪** بودجه ماهانه را در ردیف‌های پنهان قبض هدر می‌دهند:

| نشت هزینه | علت ریشه‌ای | راهکار مهندسی دقیق | صرفه‌جویی معمول |
| :--- | :--- | :--- | :--- |
| **انتقال داده بین AZها (Cross-AZ)** | ارتباط Kafka/Flink/ClickHouse میان AZهای مختلف (\$0.02 به ازای هر GB رفت‌وبرگشت!) | فعال‌سازی **Kafka Rack-Aware Follower Fetching (`client.rack`)** و هم‌محلی‌سازی مصرف‌کنندگان در همان AZ | **۳۰٪ تا ۶۰٪** قبض شبکه |
| **پردازش داده NAT Gateway** | نوشتن EKS/Spark روی S3 از مسیر NAT Gateway به جای VPC Gateway Endpoint | استقرار **VPC Gateway Endpoint** برای S3 و DynamoDB (هزینه صفر به ازای هر GB) | **۹۰٪ تا ۱۰۰٪** هزینه NAT برای S3 |
| **تورم فضای ذخیره داغ** | نگهداری ۳ سال فایل خام Bronze در S3 Standard یا Hot Blob | اعمال **S3 Intelligent-Tiering و Lifecycle Rules** (Standard -> Glacier Instant Retrieval -> Deep Archive) | **۵۰٪ تا ۸۰٪** قبض ذخیره‌سازی سرد |
| **اسکن کامل جداول Serverless** | کوئری Athena / Synapse روی CSV/JSON فشرده‌نشده (\$5 به ازای هر TB) | تبدیل به **ZSTD Parquet + Iceberg** و اجبار هرس پارتیشن و ستون‌ها | **۸۵٪ تا ۹۸٪** هزینه اسکن کوئری |
| **محاسبات بیش‌ازحد On-Demand** | کلاستر ۲۴ ساعته سایزشده برای اوج ترافیک جمعه سیاه | استفاده از نودهای **Spot / Preemptible** برای Executorهای Spark و Backfill؛ **Savings Plans** برای Kafka/ClickHouse ۲۴ ساعته؛ و **KEDA/Karpenter** | **۴۰٪ تا ۶۵٪** قبض محاسبات |

---

## مثال‌ها و پیکربندی‌های پروداکشن

### ۱. Terraform: باکت امن S3 Lakehouse با KMS و لایه‌بندی خودکار (AWS)
```hcl
# infra/aws/s3_lakehouse.tf
resource "aws_s3_bucket" "lakehouse" {
  bucket = "corp-prod-data-lakehouse"
}

resource "aws_s3_bucket_public_access_block" "lakehouse" {
  bucket                  = aws_s3_bucket.lakehouse.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data_platform.arn
    }
    bucket_key_enabled = true # Reduces KMS API request costs by up to 99%
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  rule {
    id     = "bronze-raw-tiering"
    status = "Enabled"
    filter { prefix = "bronze/" }

    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }
    transition {
      days          = 90
      storage_class = "GLACIER_IR"
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 3 # Prevents silent billing for crashed Spark/Flink uploads
    }
  }
}
```

### ۲. حذف هزینه انتقال بین-AZ در Kafka با Rack-Aware Follower Fetching
```properties
# Kafka Broker Config (server.properties / Strimzi spec.kafka.config)
replica.selector.class=org.apache.kafka.common.replica.RackAwareReplicaSelector
broker.rack=eu-central-1a

# Kafka Consumer Config (injected dynamically from Kubernetes Node AZ label)
client.rack=eu-central-1a
# Consumers read from the in-sync replica in the SAME Availability Zone,
# slashing cross-AZ transfer charges ($0.02/GB) by up to 66% on RF=3 clusters.
```

### ۳. اسکریپت برآورد صرفه‌جویی FinOps (تاثیر Cross-AZ و هرس Parquet)
```python
def estimate_monthly_savings(
    daily_ingest_tb: float,
    replication_factor: int = 3,
    daily_adhoc_queries: int = 500,
    unoptimized_scan_gb: float = 50.0,
    pruning_reduction_ratio: float = 0.92,
) -> dict[str, float]:
    """Estimate monthly AWS FinOps savings from rack-aware reads and Parquet pruning."""
    days_per_month = 30
    cross_az_cost_per_gb = 0.02
    athena_cost_per_tb = 5.00

    # Without rack-aware fetching on a 3-AZ cluster, ~2/3 of consumer reads cross AZs
    monthly_read_gb = daily_ingest_tb * 1024 * days_per_month
    cross_az_savings = monthly_read_gb * ((replication_factor - 1) / replication_factor) * cross_az_cost_per_gb

    # Converting JSON/CSV full scans to ZSTD Parquet + Iceberg partition pruning
    monthly_raw_scan_tb = (daily_adhoc_queries * unoptimized_scan_gb * days_per_month) / 1024
    scan_savings = monthly_raw_scan_tb * pruning_reduction_ratio * athena_cost_per_tb

    return {
        "monthly_cross_az_savings_usd": round(cross_az_savings, 2),
        "monthly_query_scan_savings_usd": round(scan_savings, 2),
        "total_monthly_savings_usd": round(cross_az_savings + scan_savings, 2),
    }


if __name__ == "__main__":
    print(estimate_monthly_savings(daily_ingest_tb=5.0))
```

---

## اشتباهات رایج و تله‌های عملیاتی

1. **عبور ترافیک S3/ADLS از NAT Gateway:** تنها یک جاب Compaction اسپارک که روزانه ۲۰ ترابایت داده را از طریق NAT Gateway بازنویسی کند، بی‌سر‌و‌صدا **\$27,000 در ماه** فقط هزینه پردازش NAT ایجاد می‌کند! همیشه **S3 Gateway VPC Endpoint** رایگان (یا Azure Service/Private Endpoint) را تنظیم کنید.
2. **فراموش کردن `bucket_key_enabled = true` هنگام استفاده از SSE-KMS:** جاب‌های پرسرعت Flink/Spark با میلیون‌ها درخواست `PUT`/`GET` در ساعت، در صورت نبود S3 Bucket Key، قبض سنگین درخواست‌های API سرویس KMS تولید می‌کنند.
3. **رها کردن آپلودهای چندتکه‌ای (Multipart Uploads) ناتمام:** هنگامی که Executorهای Spot اسپارک حین آپلود به S3 پس گرفته می‌شوند، تکه‌های مخفی تا ابد در قبض S3 حساب می‌شوند مگر آنکه قاعده `abort_incomplete_multipart_upload` فعال باشد.
4. **اجرای بروکرهای با وضعیت یا ClickHouse روی نودهای Spot:** نودهای Spot با اخطار ۳۰ تا ۱۲۰ ثانیه‌ای پس گرفته می‌شوند؛ این نودها برای Executorهای بی‌وضعیت Spark و Backfill عالی‌اند، اما برای بروکر Kafka یا شارد ClickHouse فاجعه‌بارند و طوفان Re-replication ایجاد می‌کنند.
5. **غفلت از هزینه انتقال Cross-AZ در استریمینگ چند-AZ:** پخش کردن بروکرهای Kafka و TaskManagerهای Flink در ۳ منطقه دسترس‌پذیری بدون `RackAwareReplicaSelector` باعث می‌شود ۶۶٪ تمام بایت‌های خوانده‌شده مشمول هزینه انتقال Cross-AZ شوند.
6. **قرار دادن کلیدهای ایستا در Airflow یا Kubernetes:** کلیدهای دائمی IAM یا Storage Account بزرگ‌ترین عامل نفوذ به مخازن ابری هستند؛ همیشه از OIDC کوتاه‌مدت (IRSA / Workload Identity) استفاده کنید.

---

## تمرین عملی

### هدف
طراحی یک نقشه راه ابری امن و بهینه‌شده از نظر هزینه برای انتقال پشته آزمایشگاهی دوره (Redpanda/Kafka + Flink + ClickHouse + Iceberg + Prometheus/Grafana) به **AWS** یا **Azure** همراه با محاسبه بودجه FinOps.

### مراحل انجام
1. یکی از دو ابر **AWS** یا **Azure** را انتخاب کرده و نمودار معماری + جدول سرویس‌ها را برای هر ۶ لایه (Storage، Streaming، Stream Processing، Serving/Lakehouse، Containers، Orchestration) با شبکه خصوصی (`VPC/VNet`، `PrivateLink`، `Gateway Endpoint`) و هویت بدون کلید ایستا (`IRSA` یا `Workload Identity`) تدوین کنید.
2. یک ماژول Terraform بنویسید (و با `terraform validate` تایید کنید) که شامل موارد زیر باشد:
   - باکت/کانتینر Object Storage با رمزنگاری CMK (`bucket_key_enabled = true`)، مسدودسازی کامل دسترسی عمومی، انتقال لایه‌ای ۳ مرحله‌ای و لغو خودکار Multipart Upload پس از ۳ روز.
   - نقش IAM / Managed Identity با اصل حداقل دسترسی دقیقاً محدود به خواندن/نوشتن `silver/telemetry/*` و فقط خواندن `bronze/telemetry/*`.
3. هزینه ماهانه ابری را برای پلتفرمی با ورودی **۲ ترابایت در روز** تله‌متری خام (۳۰ روز نگهداری داغ در ClickHouse و ۲ سال نگهداری سرد در Iceberg) در دو حالت مقایسه کنید:
   - **استقرار ساده:** محاسبات On-Demand، دسترسی S3 از NAT Gateway، فایل JSON فشرده‌نشده و بدون خواندن Rack-Aware.
   - **استقرار بهینه‌شده FinOps:** Gateway Endpoints، ZSTD Parquet + Iceberg Pruning، خواندن Rack-Aware کافکا، لایه‌بندی S3 و نودهای Spot برای پردازش دسته‌ای.

### معیارهای پذیرش
- معماری دارای **صفر IP عمومی** روی مخازن داده و **صفر کلید ایستا** در پیکربندی سرویس‌ها باشد.
- پیکربندی Terraform آزمون‌های `terraform fmt -check` و `terraform validate` را بدون خطا بگذراند.
- مقایسه FinOps حداقل **۴ اهرم مجزای هزینه** (Cross-AZ، NAT Gateway، لایه‌بندی/فشرده‌سازی، سایزبندی/Spot) را به‌صورت عددی محاسبه کرده و حداقل **۵۰٪ کاهش هزینه ماهانه** نشان دهد.

---

## منابع و مستندات رسمی
- [AWS Well-Architected Data Analytics Lens](https://docs.aws.amazon.com/wellarchitected/latest/analytics-lens/welcome.html)
- [Amazon S3 Bucket Keys & Lifecycle Configuration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html)
- [Amazon EKS Pod Identity & IRSA](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Azure Data Lake Storage Gen2 & Private Endpoints](https://learn.microsoft.com/en-us/azure/storage/blobs/data-lake-storage-introduction)
- [Azure AKS Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview)
- [Apache Kafka KIP-392: Allow Consumers to Fetch from Closest Replica](https://cwiki.apache.org/confluence/display/KAFKA/KIP-392%3A+Allow+consumers+to+fetch+from+closest+replica)

---

> **فصل قبلی:** [فصل ۰۱۷: مشاهده‌پذیری، Prometheus و Grafana](../017_Observability_Prometheus_and_Grafana/017_Observability_Prometheus_and_Grafana_Persian.md) | **فصل بعدی:** [فصل ۰۱۹: بهینه‌سازی عملکرد و برنامه‌ریزی ظرفیت](../019_Performance_Optimization_and_Capacity_Planning/019_Performance_Optimization_and_Capacity_Planning_Persian.md)

</div>
