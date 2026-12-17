# Chapter 009 — Redpanda, Schema Registry, Apache Avro, and Protocol Buffers

> **Navigation:** [فارسی (Persian)](./009_Redpanda_Schema_Registry_Avro_and_Protobuf_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Explain **Redpanda's** architecture (C++, Seastar thread-per-core, Direct I/O, Raft consensus, zero-JVM) and why it delivers significantly lower `p99`/`p999` tail latency than JVM-based brokers.
- Operate Redpanda using `rpk` CLI and configure **Tiered Storage** to offload older log segments to S3/GCS while keeping Kafka API compatibility.
- Design governed streaming pipelines using **Schema Registry**, understanding the 5-byte wire header (`0x00` magic byte + 4-byte Schema ID), **Subject Naming Strategies**, and **Compatibility Modes**.
- Compare **Apache Avro**, **Protocol Buffers (Protobuf)**, and **JSON** across wire size, CPU serialization cost, schema-on-read vs schema-on-write, and safe vs breaking schema evolution rules.

### Prerequisites
- Kafka fundamentals (topics, partitions, replication, producers/consumers) from [Chapter 008](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_English.md).

---

## 2. Core Concepts & Internals

### 2.1 Redpanda Architecture: C++, Seastar, and Raft
**Redpanda** is a Kafka-API-compatible streaming engine rewritten from scratch in **C++** on top of the **Seastar** asynchronous framework:
- **Zero-JVM / No GC Pauses:** Eliminates JVM stop-the-world garbage collection pauses that degrade `p999` latency in high-throughput Kafka clusters.
- **Thread-per-Core (Shared-Nothing):** Pins one OS thread per physical CPU core with its own pre-allocated memory slab, NVMe I/O queue (DMA Direct I/O bypassing OS page cache overhead), and network ring. Eliminates cross-core lock contention and context switching.
- **Raft Consensus per Partition:** Every partition is an independent Raft consensus group—no external ZooKeeper and a single unified binary that also embeds **Schema Registry** and HTTP Proxy (`pandaproxy`).
- **Tiered Storage (Shadow Indexing):** Streams closed log segments asynchronously to S3/GCS/MinIO while retaining hot segments on local NVMe, enabling practically infinite topic retention for Kappa replays at object-storage pricing.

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

### 2.2 Schema Registry & Wire Format Internals
Shipping raw JSON over Kafka repeats every field name in every single message (wasting 40–70% of network/disk bandwidth) and allows silent breaking changes. A **Schema Registry** stores versioned schemas centrally under **Subjects** and assigns each immutable schema a unique integer **Schema ID**.

**Confluent / Redpanda Binary Wire Format (5-Byte Prefix):**
```text
+------------+-----------------------------+------------------------------------+
| Magic Byte |   4-Byte Schema ID (BE)     |   Binary Avro / Protobuf Payload   |
|   (0x00)   |  e.g. 0x00 0x00 0x00 0x2A   |  (Optional Protobuf Message Index) |
+------------+-----------------------------+------------------------------------+
   1 byte               4 bytes                        N bytes (compact!)
```
*Note: For Protobuf, Confluent's wire format inserts a compact varint array right after the 4-byte Schema ID to identify which top-level message inside the `.proto` file is encoded.*

### 2.3 Subject Naming Strategies
- **`TopicNameStrategy` (Default):** Subject is `<topic>-key` or `<topic>-value`. Enforces **one schema type per topic**—best for strict single-entity streams and analytical ingestion (e.g., ClickHouse / Flink SQL tables).
- **`RecordNameStrategy`:** Subject is the fully qualified record name (`com.company.iot.DeviceBootEvent`). Allows **multiple event types in the same topic** while preserving partition ordering across heterogeneous domain events.
- **`TopicRecordNameStrategy`:** Subject is `<topic>-<record_full_name>`. Scopes multi-event schemas per topic.

### 2.4 Schema Compatibility Modes
Enforced by Schema Registry on every `POST /subjects/{subject}/versions`:

| Mode | Meaning (New vs Old) | Safe Changes | Upgrade Order Required |
| :--- | :--- | :--- | :--- |
| **`BACKWARD`** *(Default)* | New consumer can read data produced with previous schema (`N-1`). | Delete fields; add **optional** fields (with default in Avro). | Upgrade **Consumers first**, then Producers. |
| **`FORWARD`** | Old consumer (`N-1`) can read data produced with new schema (`N`). | Add fields; delete optional fields. | Upgrade **Producers first**, then Consumers. |
| **`FULL`** | Both `BACKWARD` and `FORWARD` compatible against `N-1`. | Add/delete **optional** fields with defaults only. | Upgrade in **any order**. |
| **`*_TRANSITIVE`** | Checks compatibility against **all** prior versions (`1..N-1`), not just `N-1`. | Same as above across entire topic history. | Mandatory for **long-retention / replayable** topics! |
| **`NONE`** | Disables all compatibility checks. | Any change (dangerous!). | Never use in production. |

### 2.5 Apache Avro vs Protocol Buffers vs JSON

| Dimension | JSON | Apache Avro | Protocol Buffers (`proto3`) |
| :--- | :--- | :--- | :--- |
| **Encoding** | UTF-8 text (field names repeated) | Compact binary (positional, no field tags!) | Compact binary (varint field tag + wire type) |
| **Payload Size** | 1.0x (Baseline, largest) | ~0.25x–0.35x (Smallest; zero field tags) | ~0.30x–0.45x (Very small; 1-byte tags) |
| **Schema Required to Decode?** | No (self-describing) | **Yes** (Writer + Reader schema mandatory) | Partial (tags readable; names need `.proto`) |
| **CPU Cost (SerDe)** | High (string parsing, float formatting) | Low–Medium | Very Low (fast compiled codegen) |
| **Schema Evolution Mechanism** | Ad-hoc / fragile | Field **names** + mandatory defaults | Explicit integer **field numbers** (`= 1, 2`) |
| **Best Ecosystem Fit** | Quick prototypes, webhooks | Hadoop/Flink/Kafka data engineering | gRPC microservices + streaming ingestion |

**Safe vs Breaking Evolution Rules:**
- **Avro Safe (BACKWARD):** Adding a field **with a `default` value** (`["null", "string"]` with `"default": null`); removing a field that had a default. **Breaking:** Renaming a field (without `aliases`), changing type (`int` -> `string`), adding a required field with no default.
- **Protobuf Safe (FULL):** Adding a new field with a brand-new field number; retiring a field and marking its number/name `reserved`. **Breaking:** Reusing a retired field number, changing a field's wire type (e.g., `int32` -> `string`), changing `optional` to `repeated` incompatibly.

---

## 3. Production Configurations & Code Examples

### 3.1 Operating Redpanda & Schema Registry via `rpk` CLI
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

### 3.2 Side-by-Side Schema Definitions (Avro vs Protobuf)

**Apache Avro (`device_telemetry_v2.avsc` — BACKWARD compatible addition):**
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

## 4. Common Mistakes & Pitfalls

1. **Using `BACKWARD` Instead of `BACKWARD_TRANSITIVE` on Replayable Topics:** Standard `BACKWARD` only checks `vN` against `vN-1`. Over three schema iterations (`v1 -> v2 -> v3`), you can accidentally break `v1` readability, causing Kappa replay jobs reading old segments to crash.
2. **Avro Union Default Ordering Bug:** In Avro, the `"default"` value **must match the FIRST type** in the union. Writing `"type": ["string", "null"], "default": null` is invalid; it must be `["null", "string"]` with `"default": null`.
3. **Auto-Registering Schemas in Production (`auto.register.schemas=true`):** Leaving auto-registration enabled allows a buggy staging/dev client to silently register unwanted schema versions in production. Disable it in production producers and register schemas exclusively through CI/CD.
4. **Reusing Deleted Protobuf Field Numbers:** Protobuf encodes fields purely by tag number (`1`, `2`, `3`). Reusing a deleted tag number silently corrupts historical data deserialization. Always use `reserved`.
5. **Running Redpanda on Shared Non-NVMe/Overcommitted Disks Without `rpk iotune`:** Redpanda's Seastar I/O scheduler relies on accurate NVMe throughput/IOPS profiles (`iotune.yaml`) to schedule Raft fsyncs without starving reads.

---

## 5. Hands-on Exercise

### Benchmark Binary Encodings & Validate Schema Evolution
1. Run the schema evolution and binary encoding benchmark script [006_schema_evolution_and_binary_encoding.py](../examples/006_schema_evolution_and_binary_encoding.py) to compare JSON vs compact binary wire sizes, Schema Registry 5-byte framing, and safe vs breaking evolution checks:
   ```bash
   python ../examples/006_schema_evolution_and_binary_encoding.py
   ```
2. Inspect the Redpanda service configuration (including embedded Schema Registry port and Kafka listeners) in [docker-compose.yml](../lab/docker-compose.yml).
3. **Acceptance Criteria:**
   - Measure and record the exact byte-size reduction (%) between JSON and binary-encoded telemetry payloads for a 10,000-event batch.
   - Register `v1` of `DeviceTelemetry` in the local Redpanda Schema Registry, set compatibility to `BACKWARD_TRANSITIVE`, then test:
     1. A **valid `v2`** adding an optional `firmware_version` field with default `null` (must succeed with HTTP `200`).
     2. An **invalid `v3`** changing `cpu_temp_c` from `double` to `string` (must be rejected with HTTP `409 Conflict`).

---

## 6. Official Documentation References

- Redpanda Architecture & Thread-per-Core Design: https://docs.redpanda.com/current/get-started/architecture/
- Redpanda Schema Registry & `rpk registry`: https://docs.redpanda.com/current/manage/schema-reg/
- Confluent Schema Registry Wire Format & Compatibility: https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html
- Apache Avro Specification (Schema Resolution): https://avro.apache.org/docs/current/specification/#schema-resolution
- Protocol Buffers (`proto3`) Language Guide: https://protobuf.dev/programming-guides/proto3/

---

> **Previous:** [Chapter 008 — Apache Kafka Deep Dive](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_English.md) | **Next:** [Chapter 010 — Apache Flink and Stream Processing](../010_Apache_Flink_and_Stream_Processing/010_Apache_Flink_and_Stream_Processing_English.md)
