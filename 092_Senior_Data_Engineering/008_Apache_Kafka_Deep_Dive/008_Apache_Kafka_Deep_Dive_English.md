# Chapter 008 — Apache Kafka Deep Dive: Internals, Tuning, and Production Guarantees

> **Navigation:** [فارسی (Persian)](./008_Apache_Kafka_Deep_Dive_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Explain Kafka's physical storage layout (partitions, log segments, `.index`/`.timeindex` files) and how **OS page cache + zero-copy (`sendfile`)** deliver multi-GB/s throughput.
- Configure replication durability (`replication.factor`, `min.insync.replicas`, `unclean.leader.election.enable`) and understand **KRaft** metadata quorum vs legacy ZooKeeper.
- Tune producers for durability, ordering, and throughput (`acks=all`, `enable.idempotence=true`, `linger.ms`, `batch.size`, `compression.type`).
- Manage consumer groups, avoid stop-the-world rebalances using `CooperativeStickyAssignor`, handle manual offsets, monitor **consumer lag**, and design **Dead Letter Topics (DLT)**.
- Evaluate when to use **log compaction**, **Kafka transactions / EOS**, and when RabbitMQ is a better fit than Kafka.

### Prerequisites
- Architectural context from [Chapter 007](../007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_English.md).
- Familiarity with distributed consensus and replication quorums from Chapter 006.

---

## 2. Core Concepts & Internals

### 2.1 Brokers, Topics, Partitions, and Log Segments
A Kafka cluster consists of **brokers**. A **topic** is a logical category split into one or more ordered, immutable **partitions**—the unit of parallelism, ordering, and replication.
On disk, each partition is a directory containing rolling **log segments** (default `1 GB` via `segment.bytes`):
- `00000000000000000000.log` — raw sequential append-only record batches.
- `00000000000000000000.index` — sparse offset-to-byte-position index for `O(log N)` lookup.
- `00000000000000000000.timeindex` — timestamp-to-offset index enabling time-based replay.

```text
Topic: telemetry.raw (3 Partitions, RF=3)

Partition 0 (Leader: Broker 1, Followers: B2, B3)
  [Segment 0: offsets 0..999] -> [Segment 1: offsets 1000..1999] -> [Active Segment: 2000..*]
        ^ sequential disk appends + OS Page Cache
        |
Zero-Copy Read Path (sendfile):
  [Disk] --DMA--> [OS Page Cache] --DMA--> [NIC Buffer]  (Zero copies through JVM user space!)
```

**Why Kafka is Fast:**
1. **Sequential Disk I/O:** Modern NVMe/HDD sequential writes match or exceed random memory access patterns.
2. **OS Page Cache + Zero-Copy (`sendfile`):** Brokers rely on Linux page cache rather than large JVM heaps (keep broker heap `<= 6-8 GB`). On reads, `sendfile()` transfers bytes directly from kernel page cache to the network socket via DMA, bypassing JVM serialization and GC pressure.

### 2.2 KRaft Metadata Quorum vs Legacy ZooKeeper
Historically, Kafka depended on **Apache ZooKeeper** to store cluster metadata (broker registry, topic configs, ISR, controller election). This created split-brain operational complexity and capped partition scalability (~200K partitions).
- **KRaft (Kafka Raft, KIP-500 — default in Kafka 3.5+ / mandatory in 4.0):** Replaces ZooKeeper with an internal Raft quorum of **Controller nodes** storing all metadata in a single compacted topic (`__cluster_metadata`). Failover drops from tens of seconds to milliseconds, and clusters scale to millions of partitions.

### 2.3 Replication, ISR, and Durability Guarantees
Every partition has one **Leader** (handles all reads/writes, unless follower fetching is enabled) and `RF - 1` **Followers**. Followers that stay caught up within `replica.lag.time.max.ms` (default 30s) belong to the **In-Sync Replicas (ISR)** set.
- **Golden Durability Triad (Zero Data Loss):**
  1. `replication.factor = 3`
  2. `min.insync.replicas = 2` (broker/topic level)
  3. Producer `acks = all` (alias `-1`) + `unclean.leader.election.enable = false`
- If 1 broker dies, ISR has 2 replicas (`>= min.insync.replicas`), writes succeed. If 2 brokers die, ISR drops to 1 (`< 2`) and Kafka rejects writes with `NotEnoughReplicasException` rather than risking silent data loss.
- **Unclean Leader Election (`false` in production):** Prevents an out-of-sync replica from becoming leader and truncating committed offsets.

### 2.4 Producer Tuning, Partitioning, and Ordering
- **Ordering Guarantee:** Strictly preserved **within a single partition**, never across partitions. Route related events (e.g., `device_id` or `order_id`) to the same partition via deterministic key hashing (`murmur2`).
- **Idempotent Producer (`enable.idempotence=true`, default in modern clients):** Assigns each producer a `ProducerID (PID)` and per-partition monotonic sequence number. Brokers deduplicate retried batches automatically. Requires `acks=all`, `retries > 0`, and `max.in.flight.requests.per.connection <= 5` (broker tracks the last 5 sequence numbers, preserving strict ordering even during retries).
- **Batching & Compression:** Tune `linger.ms` (e.g., `5–20 ms`) and `batch.size` (e.g., `64–256 KB`) so records accumulate into larger compressed batches. `compression.type=lz4` gives low CPU overhead and high speed; `zstd` maximizes compression ratio (~20–40% smaller network/disk footprint) at slightly higher CPU cost.

### 2.5 Consumer Groups, Rebalancing, and Offset Management
Each partition in a topic is assigned to **at most one consumer** inside a given `group.id`. Adding consumers beyond the partition count leaves extra consumers idle.
- **Eager Rebalance (`RangeAssignor` / `RoundRobinAssignor`):** Stop-the-world protocol—all consumers revoke all partitions simultaneously, causing processing stalls and lag spikes.
- **Incremental Cooperative Rebalance (`CooperativeStickyAssignor`):** Only the specific partitions being moved are revoked in a two-phase handshake; unaffected consumers keep processing uninterrupted.
- **Offset Management:** Disable `enable.auto.commit=false` for critical pipelines. Commit offsets manually (`commitSync` or `commitAsync` + `commitSync` on rebalance/shutdown) **after** downstream persistence succeeds (`At-Least-Once`).
- **Consumer Lag:** `Log End Offset (LEO) - Committed Offset`. Sustained lag growth signals slow consumers, under-partitioned topics, GC pauses, or downstream bottlenecks.

### 2.6 Log Compaction, Transactions (EOS), and Dead Letter Topics
- **Retention vs Log Compaction:** Time/size retention (`cleanup.policy=delete`, e.g., `retention.ms=604800000`) drops old segments. **Log Compaction** (`cleanup.policy=compact`) retains at least the latest value for every message key (ideal for CDC changelogs and dimension tables; deleting a key uses a `null`-value **tombstone**).
- **Transactions & Exactly-Once Semantics (EOS):** For consume-transform-produce pipelines, Kafka's Transaction Coordinator writes output records and consumer offsets atomically via a two-phase commit marker. Downstream consumers **must** set `isolation.level=read_committed` to ignore aborted transactions.
- **Dead Letter Topic (DLT):** Poison pills (malformed JSON, schema violations) must never block a partition indefinitely. After bounded retries, publish the failing payload + error headers (`x-error-reason`, `x-original-topic`, `x-original-offset`) to `<topic>.dlq` and advance the offset.

### 2.7 Apache Kafka vs RabbitMQ

| Dimension | Apache Kafka | RabbitMQ |
| :--- | :--- | :--- |
| **Core Model** | Distributed append-only commit log (pull) | Smart broker / dumb consumer message queue (push) |
| **Message Retention** | Retained by time/size/compaction after read | Deleted immediately upon consumer ACK |
| **Replayability** | Native (reset consumer offsets anytime) | Not native (requires external archive) |
| **Routing Complexity** | Simple (topic + partition key) | Rich (direct, topic, fanout, headers exchanges) |
| **Throughput & Scale** | Millions of msgs/sec, horizontal partition scaling | Tens to hundreds of thousands msgs/sec |
| **Best Use Cases** | Event streaming, telemetry, CDC, analytics bus | Task queues, RPC, complex per-message routing |

---

## 3. Production Configurations & Code Examples

### 3.1 Production Topic & Broker Configuration (CLI)
Create a durable, compressed, properly partitioned telemetry topic using Kafka CLI:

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

### 3.2 High-Throughput, Durable Producer & Cooperative Consumer (Python / `confluent-kafka`)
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

## 4. Common Mistakes & Pitfalls

1. **Hot Partitions from Skewed Keys:** Partitioning by a low-cardinality or heavily skewed key (e.g., `country="US"` or a `null` key routed inconsistently) overloads a single broker and consumer while other partitions sit idle.
2. **Changing Partition Count on Keyed Topics:** Increasing partitions breaks `hash(key) % num_partitions`, meaning historical and new events for the same `device_id` land on different partitions—violating ordering and breaking stateful joins or log compaction.
3. **Leaving `enable.auto.commit=true`:** If a consumer crashes after the 5-second auto-commit interval fires but before writing to the database, messages are **silently lost**.
4. **Blocking the Poll Loop Beyond `max.poll.interval.ms`:** Running slow synchronous HTTP calls or giant DB batches inside a consumer loop causes the broker to declare the consumer dead, triggering endless rebalance storms.
5. **Misunderstanding `acks=1`:** With `acks=1`, the leader acknowledges before followers replicate. If the leader crashes immediately after acking, acknowledged messages vanish permanently.

---

## 5. Hands-on Exercise

### Simulate Partitioning, Ordering, and Consumer Group Rebalancing
1. Run the local partitioned event-stream simulator in [003_partitioned_event_stream_sim.py](../examples/003_partitioned_event_stream_sim.py) to observe deterministic key-to-partition assignment, hot-key skew, and offset progression across consumer group members:
   ```bash
   python ../examples/003_partitioned_event_stream_sim.py
   ```
2. Start the local streaming stack described in [Lab Guide](../lab/README_English.md) and inspect topic partition distribution and consumer lag.
3. **Acceptance Criteria:**
   - Demonstrate that two events with the same `device_id` always preserve strict offset order within the same partition.
   - Deliberately inject a malformed JSON record into your test topic and verify it is routed to the DLQ topic with all 4 diagnostic headers (`x-error-reason`, `x-original-topic`, `x-original-partition`, `x-original-offset`) while subsequent valid messages keep flowing.
   - Calculate the maximum safe consumer count for a 12-partition topic and explain what happens when you scale to 16 replicas.

---

## 6. Official Documentation References

- Apache Kafka Documentation — Architecture & Design: https://kafka.apache.org/documentation/#design
- Apache Kafka — KRaft (KIP-500) Overview: https://kafka.apache.org/documentation/#kraft
- Apache Kafka — Producer Configurations: https://kafka.apache.org/documentation/#producerconfigs
- Apache Kafka — Consumer Configurations & Cooperative Rebalancing: https://kafka.apache.org/documentation/#consumerconfigs
- Confluent — Exactly-Once Semantics (EOS) Design: https://www.confluent.io/blog/exactly-once-semantics-are-possible-heres-how-apache-kafka-does-it/

---

> **Previous:** [Chapter 007 — Modern Data Architectures](../007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_English.md) | **Next:** [Chapter 009 — Redpanda, Schema Registry, Avro, and Protobuf](../009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_English.md)
