# Chapter 018: Cloud Data Engineering (AWS and Azure)

> **Navigation:** [Persian Version (نسخه فارسی)](./018_Cloud_Data_Engineering_AWS_and_Azure_Persian.md) | [Course Index](../README_English.md) | [Running the Lab](../RUNNING_English.md)

---

## Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Map every layer of a modern open-source data platform (Kafka, Flink, ClickHouse, Iceberg, Airflow, Kubernetes) cleanly onto **AWS** and **Azure** managed services, evaluating build-vs-buy trade-offs.
- Architect zero-trust **cloud networking and security** for data platforms using **IAM Roles (IRSA)** / **Azure Managed Identities (Workload Identity)**, private **VPC/VNet subnets**, **PrivateLink / VPC Endpoints**, and **Customer-Managed Keys (KMS / Key Vault)**.
- Diagnose and eliminate hidden **cloud data bills** using **FinOps engineering**: cross-AZ data transfer elimination, S3/ADLS lifecycle tiering, compression/partition pruning, and right-sized compute with Spot/Preemptible worker pools.
- Translate open-source deployment architectures into reproducible Infrastructure-as-Code (Terraform) templates.

### Prerequisites
- Understanding of Lakehouse architectures (Chapter 015), Kubernetes/Operators (Chapter 016), and Prometheus/Grafana observability (Chapter 017).

---

## Core Concepts & Internals

### 1. Open-Source Stack -> AWS & Azure Service Mapping
A senior data engineer designs **portable architectures** anchored on open protocols (Kafka API, Iceberg/Parquet, Kubernetes, S3 API) while selectively adopting managed cloud services to cut operational toil:

| Platform Layer | Open-Source / Self-Managed | Amazon Web Services (AWS) | Microsoft Azure | Key Selection Trade-Off |
| :--- | :--- | :--- | :--- | :--- |
| **Object Storage** | MinIO / Ceph | **Amazon S3** | **Azure Data Lake Storage Gen2 (ADLS Gen2)** | ADLS Gen2 adds hierarchical namespaces (atomic dir renames); S3 is universal standard |
| **Event Streaming** | Apache Kafka / Redpanda | **Amazon MSK** (Kafka) / **Kinesis Data Streams** | **Azure Event Hubs** (Kafka-compatible endpoint) | MSK preserves full Kafka semantics; Event Hubs / Kinesis reduce broker ops |
| **Stream Processing** | Apache Flink on K8s | **Managed Service for Apache Flink** / Flink on EKS | **Flink on AKS** / **Azure Stream Analytics** | Managed Flink lowers ops; EKS/AKS gives full control over custom connectors & versions |
| **Analytical / Lakehouse** | ClickHouse + Iceberg + Trino | **ClickHouse Cloud** / **Redshift** / **Athena + AWS Glue** | **ClickHouse Cloud** / **Microsoft Fabric** / **Synapse** / **Azure Databricks** | ClickHouse excels at sub-second telemetry; Athena/Databricks/Fabric excel at PB Lakehouse |
| **Container Platform** | Kubernetes + Operators | **Amazon EKS** (with Karpenter) | **Azure Kubernetes Service (AKS)** | Karpenter/AKS autoscale node pools rapidly for bursty Spark/Flink/KEDA jobs |
| **Orchestration** | Apache Airflow / Dagster | **Amazon MWAA** / **AWS Step Functions** | **Azure Data Factory (ADF)** / Airflow on AKS | MWAA/Airflow keeps Python DAGs portable; ADF/Step Functions excel at cloud-native glue |
| **Metadata & Secrets** | Iceberg REST + Vault | **AWS Glue Catalog** + **Secrets Manager** + **KMS** | **Microsoft Purview / Unity Catalog** + **Key Vault** | Use Iceberg/Unity open catalogs to avoid query-engine lock-in |

### 2. Cloud Security & Private Networking Architecture
Production data platforms must **never** transmit raw telemetry, customer PII, or S3 traffic over the public internet, nor embed static access keys inside pods or scripts:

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

**Non-Negotiable Cloud Security Controls:**
1. **Identity Over Static Keys:** Bind Kubernetes ServiceAccounts to **AWS IRSA / EKS Pod Identity** or **Azure Workload Identity**. Pods obtain short-lived OIDC tokens automatically—eliminating leaked `AWS_SECRET_ACCESS_KEY` incidents.
2. **Private Networking (`PrivateLink` & Gateway Endpoints):** Attach **S3 Gateway Endpoints** (AWS, free!) or **Azure Private Endpoints** so petabytes of Parquet traffic bypass NAT Gateways (which charge ~\$0.045/GB + hourly fees) and stay entirely inside the cloud provider backbone.
3. **Encryption at Rest & In Transit:** Enforce TLS 1.3 everywhere (`enforce_ssl` bucket policy) and encrypt S3 buckets, EBS/Managed Disks, and Kafka brokers using **Customer-Managed Keys (CMKs)** in AWS KMS or Azure Key Vault with automated annual key rotation.
4. **Least-Privilege Prefix Scoping:** Never grant `s3:*` on `*`. Restrict each Flink/dbt role to exact bucket prefixes (`s3://corp-lakehouse/silver/orders/*`) and specific KMS key ARNs.

### 3. FinOps & Cloud Cost Optimization for Data Platforms
At terabyte-to-petabyte scale, naive cloud architectures routinely waste **40%–70%** of monthly spend on invisible line items.

| Cost Leak | Root Cause | Concrete Engineering Fix | Typical Savings |
| :--- | :--- | :--- | :--- |
| **Cross-AZ Data Transfer** | Kafka/Flink/ClickHouse talking across AZs (\$0.02/GB round-trip!) | Enable **Kafka Rack-Aware Follower Fetching (`client.rack`)**, co-locate AZ-pinned consumer pools, avoid cross-AZ NAT | **30%–60%** of networking bill |
| **NAT Gateway Data Processing** | EKS/Spark writing to S3 via NAT Gateway instead of VPC Gateway Endpoint | Deploy S3/DynamoDB **VPC Gateway Endpoints** (zero per-GB cost) | **90%–100%** of S3 NAT charges |
| **Hot Storage Bloat** | Keeping 3 years of raw Bronze JSON/Parquet in S3 Standard / Hot Blob | Apply **S3 Intelligent-Tiering / Lifecycle Rules** (Standard -> Glacier Instant Retrieval -> Deep Archive) | **50%–80%** of cold storage bill |
| **Full-Table Serverless Scans** | Athena / Synapse / BigQuery scanning uncompressed CSV/JSON (`$5/TB`) | Convert to **ZSTD Parquet + Iceberg**, enforce partition pruning + column projection | **85%–98%** of query scan cost |
| **Over-Provisioned On-Demand Compute** | Static 24/7 clusters sized for peak Black Friday traffic | Use **Spot / Preemptible nodes** for stateless Spark executors & batch backfill; **Savings Plans / Reserved Instances** for 24/7 Kafka/ClickHouse; **KEDA/Karpenter** for elastic consumers | **40%–65%** of compute bill |

---

## Production Examples & Configurations

### 1. Terraform: Secure S3 Lakehouse Bucket with KMS & Lifecycle Tiering (AWS)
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

### 2. Eliminating Cross-AZ Kafka Costs via Rack-Aware Follower Fetching
```properties
# Kafka Broker Config (server.properties / Strimzi spec.kafka.config)
replica.selector.class=org.apache.kafka.common.replica.RackAwareReplicaSelector
broker.rack=eu-central-1a

# Kafka Consumer Config (injected dynamically from Kubernetes Node AZ label)
client.rack=eu-central-1a
# Consumers read from the in-sync replica in the SAME Availability Zone,
# slashing cross-AZ transfer charges ($0.02/GB) by up to 66% on RF=3 clusters.
```

### 3. FinOps Cost Estimator Script (Cross-AZ & Serverless Scan Impact)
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

## Common Mistakes & Pitfalls

1. **Routing S3/ADLS Traffic Through NAT Gateways:** A single Spark compaction job rewriting 20 TB/day through an AWS NAT Gateway silently adds **\$27,000/month** in data processing fees alone. Always configure free **S3 Gateway VPC Endpoints** (or Azure Service/Private Endpoints).
2. **Ignoring `bucket_key_enabled = true` with SSE-KMS:** High-throughput Flink/Spark jobs making millions of S3 `PUT`/`GET` requests per hour can incur massive KMS `GenerateDataKey` API charges unless S3 Bucket Keys are enabled.
3. **Leaving Incomplete Multipart Uploads Forever:** When Spot Spark executors are preempted mid-upload to S3, hidden multipart fragments remain billed indefinitely until you configure an `abort_incomplete_multipart_upload` lifecycle rule.
4. **Running Stateful Brokers or ClickHouse on Spot Instances:** Spot/Preemptible instances can be reclaimed with 30–120 seconds notice—excellent for stateless Spark executors or batch backfills, disastrous for Kafka brokers or ClickHouse shards (causing constant partition re-replication storms).
5. **Overlooking Cross-AZ Transfer in Multi-AZ Streaming:** Spreading Kafka brokers and Flink TaskManagers across 3 AZs without `RackAwareReplicaSelector` makes 66% of every consumed byte pay cross-AZ egress/ingress charges.
6. **Hardcoding IAM Users / Storage Account Keys in Airflow or Kubernetes:** Long-lived static credentials violate compliance audits and are the #1 cause of cloud data breaches. Always use short-lived OIDC Workload Identity / IRSA.

---

## Hands-on Exercise

### Objective
Design a cost-optimized, secure multi-tier cloud blueprint migrating the local course stack (Redpanda/Kafka + Flink + ClickHouse + Iceberg + Prometheus/Grafana) to either **AWS** or **Azure**, backed by a FinOps budget calculation.

### Tasks
1. Select **AWS** or **Azure** and draft an architecture diagram + service table covering all 6 layers (Storage, Streaming, Stream Processing, Serving/Lakehouse, Containers, Orchestration) with private networking (`VPC/VNet`, `PrivateLink`, `Gateway Endpoint`) and keyless identity (`IRSA` or `Workload Identity`).
2. Write a Terraform module (or validate with `terraform validate`) provisioning:
   - An encrypted Object Storage bucket/container with CMK encryption (`bucket_key_enabled = true`), public access blocked, and 3-tier lifecycle transition rules + 3-day multipart upload abort.
   - A least-privilege IAM Role / Managed Identity scoped strictly to `silver/telemetry/*` read-write and `bronze/telemetry/*` read-only.
3. Calculate the monthly cloud cost for a platform ingesting **2 TB/day** of raw telemetry with 30-day hot ClickHouse retention and 2-year cold Iceberg retention, comparing:
   - **Naive deployment:** On-demand compute, NAT Gateway S3 access, uncompressed JSON, no rack-aware reads.
   - **FinOps-optimized deployment:** Gateway Endpoints, ZSTD Parquet + Iceberg pruning, rack-aware Kafka reads, S3 lifecycle tiering, and Spot batch workers.

### Acceptance Criteria
- Architecture contains **zero public IPs** on data stores and **zero static credentials** in application configuration.
- Terraform configuration passes `terraform fmt -check` and `terraform validate` cleanly.
- FinOps comparison quantifies at least **4 distinct cost levers** (Cross-AZ, NAT Gateway, Storage Tiering/Compression, Compute Right-Sizing/Spot) and demonstrates `>= 50%` monthly cost reduction.

---

## Official Documentation References
- [AWS Well-Architected Data Analytics Lens](https://docs.aws.amazon.com/wellarchitected/latest/analytics-lens/welcome.html)
- [Amazon S3 Bucket Keys & Lifecycle Configuration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html)
- [Amazon EKS Pod Identity & IRSA](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Azure Data Lake Storage Gen2 & Private Endpoints](https://learn.microsoft.com/en-us/azure/storage/blobs/data-lake-storage-introduction)
- [Azure AKS Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview)
- [Apache Kafka KIP-392: Allow Consumers to Fetch from Closest Replica](https://cwiki.apache.org/confluence/display/KAFKA/KIP-392%3A+Allow+consumers+to+fetch+from+closest+replica)

---

> **Prev:** [Chapter 017: Observability, Prometheus, and Grafana](../017_Observability_Prometheus_and_Grafana/017_Observability_Prometheus_and_Grafana_English.md) | **Next:** [Chapter 019: Performance Optimization and Capacity Planning](../019_Performance_Optimization_and_Capacity_Planning/019_Performance_Optimization_and_Capacity_Planning_English.md)
