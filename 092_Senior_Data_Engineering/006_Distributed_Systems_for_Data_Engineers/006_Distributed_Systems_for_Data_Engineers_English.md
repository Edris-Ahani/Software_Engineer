# Chapter 006: Distributed Systems for Data Engineers

[Persian Version](006_Distributed_Systems_for_Data_Engineers_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives and Prerequisites

By the end of this chapter, you will be able to:

- Design **partitioning/sharding** strategies with hash keys and mitigate **hot partitions / data skew** using salting techniques.
- Explain **replication** internals (Leader-Follower, Quorum reads/writes, Kafka In-Sync Replicas `ISR`) and **consensus protocols** (Raft / KRaft).
- Apply **CAP** and **PACELC** theorems to choose consistency vs. latency trade-offs across distributed storage and streaming engines.
- Distinguish **At-most-once**, **At-least-once**, and **Exactly-once** delivery semantics and achieve practical end-to-end correctness via **idempotency and deduplication**.
- Mitigate **backpressure**, **clock skew** (monotonic vs. wall clocks, event time vs. processing time), and distributed **failure modes (split-brain, network partitions, zombie workers)**.

**Prerequisites:** Completion of [Chapter 005](../005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_English.md).

Runnable reference in this repository: [../examples/003_partitioned_event_stream_sim.py](../examples/003_partitioned_event_stream_sim.py)

---

## 2. Partitioning, Hash Keys, and Hot Partition Mitigation

Distributed data engines (Kafka, Spark, ClickHouse, Cassandra) achieve horizontal scalability by splitting datasets across independent **partitions/shards**.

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

### 2.1 Mitigating Data Skew with Key Salting

When a single celebrity account or enterprise tenant generates 80% of traffic, one partition saturates CPU, disk, and consumer lag while other partitions sit idle. **Key salting** appends a bounded random or deterministic suffix (`0..K-1`) to hot keys to fan them out across `K` partitions, followed by a two-stage partial-to-global aggregation.

```python
import hashlib


def route_partition(entity_key: str, num_partitions: int, salt_buckets: int = 1, salt_seed: int = 0) -> int:
    """Route a record deterministically; apply bounded salting for skewed hot keys."""
    effective_key = entity_key if salt_buckets <= 1 else f"{entity_key}#salt_{salt_seed % salt_buckets}"
    digest = hashlib.blake2b(effective_key.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % num_partitions
```

> **Trade-off of Salting:** Salting breaks strict per-key ordering across partitions. Use it for aggregations and throughput scaling, or apply **targeted salting** only to known heavy-hitter keys while preserving strict ordering for normal keys.

---

## 3. Replication, Quorums, ISR, and Consensus

### 3.1 Leader-Follower, ISR, and Quorum Math

- **Leader-Follower Replication:** All writes go to the partition leader; followers replicate the append-only log.
- **In-Sync Replicas (ISR — Kafka/Redpanda):** Followers caught up within `replica.lag.time.max.ms`. Combining `acks=all` with `min.insync.replicas=2` (on replication factor 3) guarantees a committed record survives single-broker loss without data loss.
- **Quorum Consensus (`W + R > N`):** In leaderless systems (Dynamo/Cassandra), writing to `W` nodes and reading from `R` nodes out of `N` replicas ensures at least one replica holds the latest write (e.g., `N=3, W=2, R=2`).
- **Raft / KRaft Consensus:** Elects a single leader per term via majority vote (`floor(N/2) + 1`) and replicates a state machine log. Kafka's **KRaft** replaces ZooKeeper with an embedded Raft metadata quorum, eliminating split-brain metadata divergence.

### 3.2 CAP and PACELC Theorems

- **CAP Theorem:** During a network **P**artition, a distributed store must choose between **C**onsistency (rejecting/blocking requests to avoid stale reads) or **A**vailability (serving potentially stale reads/writes).
- **PACELC Theorem (More Practical):** *If* there is a **P**artition, trade off **A** vs **C**; **E**lse (during normal operation!), trade off **L**atency vs **C**onsistency.
  - Example: Kafka with `acks=all` chooses **PC/EC** (higher latency for durability); Kafka with `acks=1` trades consistency for lower **L**atency (**PA/EL**).

---

## 4. Delivery Semantics and End-to-End Idempotency

| Semantic | Mechanism | Failure Behavior | Real-World Usage |
| :--- | :--- | :--- | :--- |
| **At-Most-Once** | Commit offset *before* processing | Fast; loses messages if worker crashes mid-processing | Best-effort metrics, non-critical click telemetry |
| **At-Least-Once** | Process *first*, then commit offset | Zero data loss; duplicates occur on crash/timeout | Industry default for Kafka/SQS pipelines |
| **Exactly-Once (EOS)** | Idempotent producer + Kafka transactions + transactional sink | Highest complexity and latency overhead | Financial ledgers, Kafka-to-Kafka stateful Flink/Streams |

**The Golden Rule of Data Engineering:** True cross-system "Exactly-Once" (e.g., Kafka -> Python -> PostgreSQL) is practically achieved via **At-Least-Once Delivery + Idempotent Consumer/Sink** (storing the processed `event_id` or `partition + offset` atomically inside the same sink transaction).

```text
[Broker Partition] --(At-Least-Once)--> [Worker] --(Single Sink TX: UPSERT data + record event_id)--> [Target DB]
                                             |
                                      Crash before offset commit?
                                      Re-delivery hits ON CONFLICT DO NOTHING -> Zero Duplicates!
```

---

## 5. Backpressure, Distributed Time, and Failure Modes

### 5.1 Backpressure and Flow Control
When upstream produces 100k events/sec and the downstream warehouse ingests only 40k/sec, unbounded in-memory queues cause cascading OOM failures. Enforce **backpressure** via:
- Pull-based consumption (Kafka consumers pull batches only when ready via `max.poll.records`).
- Bounded queues (`asyncio.Queue(maxsize=1000)`) that block producers when full.
- Durable buffering in Kafka/Redpanda (disk-backed retention absorbs spikes while consumers scale out).

### 5.2 Clock Skew and Event Time vs. Processing Time
Physical wall clocks (`CLOCK_REALTIME`) drift across servers and jump backward during NTP adjustments.
- Never rely on wall-clock timestamps across two nodes to determine causal order; use **monotonic clocks** for measuring local timeouts and **logical sequence numbers / Kafka offsets** for ordering.
- In streaming analytics, distinguish **Event Time** (when the user clicked) from **Processing Time** (when the server received it) and configure **watermarks** to bound late-arriving data.

### 5.3 Failure Modes and Split-Brain Prevention
- **Network Partition & Split-Brain:** Two nodes both believe they are the active leader and accept conflicting writes. Prevent split-brain using **majority quorums** (odd node counts: 3 or 5) and **fencing tokens** (monotonically increasing epoch numbers verified by the storage layer so a stale "zombie" worker's writes are rejected).
- **Gray Failures & GC Pauses:** A JVM/Python worker pauses for 40 seconds, loses its lease, and wakes up thinking it still owns the partition. Fencing tokens and strict lease timeouts protect data integrity.

---

## 6. Common Mistakes and Pitfalls

1. **Setting `replication.factor=3` with `acks=1`:** If the leader acknowledges a write and immediately crashes before followers replicate it, data is silently lost despite having 3 replicas.
2. **Choosing Low-Cardinality Partition Keys:** Partitioning Kafka by `country` or `boolean` concentrates 70%+ of volume onto one partition, bottlenecking the entire consumer group.
3. **Deploying Even-Sized Consensus Clusters (2 or 4 Nodes):** A 4-node Raft cluster requires 3 nodes for quorum—tolerating only 1 failure, the exact same fault tolerance as a 3-node cluster at higher latency and cost.
4. **Assuming Network Retries Are Safe Without Idempotency Keys:** A client timeout does *not* mean the server failed to execute the write; blindly retrying non-idempotent inserts creates duplicate charges or inflated revenue.

---

## 7. Hands-On Exercise: Partitioned Event Stream Simulation

Run the repository's partitioned stream simulator to observe partitioning, hot-key skew, retries, and idempotent deduplication in action:

```bash
python examples/003_partitioned_event_stream_sim.py
```

On Windows automated shells:

```powershell
cmd /c python examples/003_partitioned_event_stream_sim.py
```

**Your Task:**
1. Inspect [../examples/003_partitioned_event_stream_sim.py](../examples/003_partitioned_event_stream_sim.py) and measure the partition load distribution before and after injecting a skewed hot key (`tenant_vip` generating 60% of events).
2. Enable **salting (`salt_buckets=4`)** for `tenant_vip` and measure the reduction in max-to-average partition skew ratio.
3. Inject a 15% simulated worker crash rate *after* sink write but *before* offset commit, and verify that the idempotent deduplication store keeps final unique counts exact.

**Acceptance Criteria:**
- Skew ratio (`max_partition_events / avg_partition_events`) drops measurably after salting hot keys.
- Under simulated at-least-once redelivery, zero duplicate records appear in the final materialized state.
- Every partition processes its local sequence numbers strictly monotonically.

---

## 8. Official Documentation and References

- [Apache Kafka — KRaft Consensus & Replication Design](https://kafka.apache.org/documentation/#design_replicatedlog)
- [Apache Flink — Event Time, Watermarks, and Backpressure](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)
- [Martin Kleppmann — How to Do Distributed Locking (Fencing Tokens)](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)
- [Daniel Abadi — Problems with CAP, and Yahoo's Little Known NoSQL System (PACELC)](https://dbmsmusings.blogspot.com/2010/04/problems-with-cap-and-yahoos-little.html)

---

**Navigation:** [Previous: Chapter 005 — ETL, ELT, and Data Ingestion Pipelines](../005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_English.md) | [Next: Chapter 007 — Data Architectures: Lambda, Kappa, and Medallion](../007_Data_Architectures_Lambda_Kappa_Medallion/007_Data_Architectures_Lambda_Kappa_Medallion_English.md)
