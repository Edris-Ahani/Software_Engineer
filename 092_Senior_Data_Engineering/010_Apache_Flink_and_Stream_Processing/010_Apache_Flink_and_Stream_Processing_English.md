# Chapter 010 — Apache Flink and Stateful Stream Processing

> **Navigation:** [فارسی (Persian)](./010_Apache_Flink_and_Stream_Processing_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives & Prerequisites

### Learning Objectives
By the end of this chapter, you will be able to:
- Contrast **true event-at-a-time streaming** (Apache Flink) against **micro-batch processing** (Spark Structured Streaming) in latency, state scalability, and event-time precision.
- Architect Flink jobs understanding **JobManager, TaskManagers, Task Slots, Parallelism, Operator Chaining, and Network Buffers**.
- Manage large keyed state (`ValueState`, `ListState`, `MapState`) choosing between `HashMapStateBackend` and `EmbeddedRocksDBStateBackend` with proper **State TTL**.
- Master **Event Time vs Processing Time**, **Watermarks** (out-of-orderness & idle partitions), **Window types**, **Triggers**, **Allowed Lateness & Side Outputs**, and **Stream Joins** (Interval & Temporal Joins).
- Configure **Checkpoints** (Chandy-Lamport barriers, aligned vs unaligned) vs **Savepoints**, achieve **End-to-End Exactly-Once** with Kafka, and diagnose **Backpressure**.

### Prerequisites
- Kafka/Redpanda partitioning and schemas from [Chapters 008](../008_Apache_Kafka_Deep_Dive/008_Apache_Kafka_Deep_Dive_English.md) and [009](../009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_English.md).

---

## 2. Core Concepts & Internals

### 2.1 True Event-at-a-Time Streaming vs Micro-Batch

| Dimension | Apache Flink (Native Streaming) | Spark Structured Streaming (Micro-Batch) |
| :--- | :--- | :--- |
| **Execution Model** | Continuous long-lived operators; processes every event as it arrives. | Discretizes stream into periodic mini-DAG batch jobs. |
| **Typical Latency** | Single-digit to tens of milliseconds (`10–100 ms`). | Hundreds of milliseconds to seconds (`0.5–5 s`). |
| **State Management** | Local RocksDB incremental checkpoints; scales to multi-TB state. | State store per micro-batch; weaker for complex per-key timers/CEP. |
| **Event-Time & Joins** | Native fine-grained watermarks, timers, process functions, CEP. | Supported, but coarser batch boundary semantics. |

### 2.2 Runtime Architecture: JobManager, TaskManagers, Slots, and Chaining
- **JobManager:** Coordinates the distributed execution—contains the `Dispatcher`, `ResourceManager`, and per-job `JobMaster` (scheduling, checkpoint coordination, failover recovery).
- **TaskManagers:** Worker JVMs that execute operator subtasks inside **Task Slots** (isolated memory slices sharing the JVM).
- **Parallelism & Operator Chaining:** Each operator splits into `P` parallel subtasks. Flink automatically **chains** consecutive `1-to-1` operators (e.g., `Source -> Map -> Filter`) into a single thread, eliminating serialization and network buffer overhead until a `keyBy()` shuffle boundary.
- **Network Buffers:** Data moves between TaskManagers via credit-based flow-controlled network buffers. When a downstream operator cannot keep up, credits drop to `0`, naturally propagating **Backpressure** upstream without crashing the JVM.

```text
+-------------------------------------------------------------------------+
|                    JobManager (JobMaster + Checkpoint Coord)            |
+-------------------------------------------------------------------------+
           | schedules tasks & triggers checkpoint barriers |
           v                                                v
+-------------------------------+        +-------------------------------+
| TaskManager 1 (2 Slots)       |        | TaskManager 2 (2 Slots)       |
| [Slot 1: Source->Map] --keyBy-+------->+ [Slot 1: WindowAgg->Sink]     |
|     (Chained Thread)          | NetBuf |   + Local RocksDB State       |
+-------------------------------+        +-------------------------------+
                                                    | async incremental snapshot
                                                    v
                                         [Durable Storage: S3 / HDFS]
```

### 2.3 Stateful Stream Processing, State Backends & State TTL
Flink keeps **Keyed State** partitioned by `keyBy()` locally on each TaskManager for fast access:
- Primitives: `ValueState<T>` (single value per key), `ListState<T>` (appendable list), `MapState<K, V>` (nested map per key—especially efficient on RocksDB because it avoids deserializing the entire collection).
- **State Backends:**
  - `HashMapStateBackend`: Stores state as Java objects on JVM heap. Ultra-fast access, but limited by RAM and vulnerable to GC pauses above a few GB.
  - `EmbeddedRocksDBStateBackend`: Stores serialized bytes off-heap + local NVMe disk. Scales to **terabytes of state** and supports **incremental checkpoints** (uploading only new SSTable diffs to S3). Standard choice for production.
- **State TTL (`StateTtlConfig`):** Without TTL, unbounded key cardinality (e.g., millions of ephemeral user sessions or device IDs) leaks state forever until disks fill up. Always configure TTL with `cleanupInRocksdbCompactFilter`.

### 2.4 Time Semantics, Watermarks, Windows, and Late Data
- **Event Time** (timestamp embedded in payload when the device generated the event) vs **Processing Time** (TaskManager wall clock). Always use **Event Time** for deterministic, replayable results.
- **Watermarks:** Special monotonically increasing timestamp markers `W(t)` injected into the stream asserting *"no more events with timestamp `<= t` are expected"*. In practice, generated via **Bounded Out-of-Orderness** (`maxSeenTimestamp - maxOutOfOrderness`, e.g., 10 seconds).
- **Idle Sources (`withIdleness`):** A downstream operator's effective watermark is `min(watermarks of all input partitions)`. One silent Kafka partition freezes the entire job's watermark and stops all windows from firing unless `table.exec.source.idle-timeout` / `withIdleness()` is configured!
- **Window Types:**
  - **Tumbling:** Fixed-size, non-overlapping (e.g., every 1 minute).
  - **Hopping / Sliding:** Fixed-size, overlapping (e.g., 5-minute window advancing every 1 minute).
  - **Session:** Dynamic gap-based windows closing after inactivity (e.g., 15 minutes of user silence).
  - **Global:** All events for a key; requires a custom **Trigger** (e.g., count or purge trigger).
- **Allowed Lateness & Side Outputs:** After a window fires at `W(t) >= window_end`, keeping `allowedLateness(5 min)` lets moderately late events update results; extremely late events beyond allowed lateness are routed to a **Side Output** (audit/DLQ table) instead of being silently dropped.

### 2.5 Stream-Stream Interval Joins & Temporal Joins
- **Interval Join:** Joins two streams `A` and `B` on key `k` where `A.ts - lower <= B.ts <= A.ts + upper`. Both sides buffer events in keyed state only within the bounded time interval—preventing unbounded state explosions (unlike an unwindowed regular `JOIN`).
- **Temporal (Lookup / Versioned) Join:** Enriches a high-volume event stream with a slowly changing dimension table (e.g., CDC Kafka compacted topic of `device_metadata` or currency exchange rates) **as of the event's timestamp** (`FOR SYSTEM_TIME AS OF e.event_time`).

### 2.6 Checkpointing, Savepoints, Exactly-Once, and Backpressure
- **Chandy-Lamport Checkpointing:** JobManager injects lightweight **Checkpoint Barriers** into sources.
  - **Aligned Checkpoints:** An operator with multiple inputs pauses buffering on channels whose barrier arrived early until all channels deliver barrier `N`—ensuring exact state consistency, but can stall under heavy backpressure.
  - **Unaligned Checkpoints:** Snapshots in-flight network buffers directly into the checkpoint so barriers overtake backpressured data—dramatically reducing checkpoint time at the cost of larger checkpoint size.
- **Checkpoints vs Savepoints:** Checkpoints are **automatic, lightweight, incremental** snapshots managed by Flink for crash recovery. **Savepoints** are **manually triggered, canonical, portable** snapshots used for planned upgrades, rescaling parallelism, or A/B code migrations.
- **End-to-End Exactly-Once (EOS) with Kafka:** Requires (1) replayable source (Kafka offsets stored inside Flink checkpoint), (2) Flink `EXACTLY_ONCE` checkpointing, and (3) transactional sink (`TwoPhaseCommitSinkFunction` / KafkaSink `DeliveryGuarantee.EXACTLY_ONCE`) committing Kafka transactions **only when the JobManager notifies checkpoint completion**.
- **Diagnosing Backpressure:** Use Flink Web UI's per-task metrics (`backPressuredTimeMsPerSecond`, `busyTimeMsPerSecond`, `idleTimeMsPerSecond`). The bottleneck is the **first operator** that shows **high `busy` (red) and low `backPressured`**, while all operators upstream of it show high `backPressured`.

---

## 3. Production Configurations & Code Examples

### 3.1 Production Flink SQL: Watermarks, Tumbling Window, and Temporal Join
```sql
-- Configure RocksDB incremental checkpointing, idle source timeout, and state TTL
SET 'execution.checkpointing.interval' = '30s';
SET 'execution.checkpointing.mode' = 'EXACTLY_ONCE';
SET 'execution.checkpointing.unaligned.enabled' = 'true';
SET 'state.backend.type' = 'rocksdb';
SET 'state.backend.incremental' = 'true';
SET 'table.exec.source.idle-timeout' = '30s';
SET 'table.exec.state.ttl' = '24h';

CREATE TABLE kafka_telemetry_raw (
    event_id STRING,
    device_id STRING,
    cpu_temp_c DOUBLE,
    battery_pct DOUBLE,
    event_ts TIMESTAMP_LTZ(3),
    -- Bounded out-of-orderness watermark allowing 10s late arrival
    WATERMARK FOR event_ts AS event_ts - INTERVAL '10' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = 'prod.iot.telemetry.raw.v1',
    'properties.bootstrap.servers' = 'redpanda:9092',
    'properties.group.id' = 'flink-telemetry-agg-v1',
    'scan.startup.mode' = 'group-offsets',
    'format' = 'json'
);

-- Windowed 1-minute aggregation using Window TVF (recommended over legacy GROUP BY TUMBLE)
INSERT INTO clickhouse_telemetry_1m
SELECT
    window_start,
    window_end,
    device_id,
    COUNT(*) AS event_count,
    AVG(cpu_temp_c) AS avg_cpu_temp,
    MAX(cpu_temp_c) AS max_cpu_temp,
    MIN(battery_pct) AS min_battery_pct
FROM TABLE(
    TUMBLE(TABLE kafka_telemetry_raw, DESCRIPTOR(event_ts), INTERVAL '1' MINUTE)
)
GROUP BY window_start, window_end, device_id;
```

### 3.2 PyFlink Keyed State with State TTL & Alerting
```python
from pyflink.common import Time, Types
from pyflink.datastream import KeyedProcessFunction, RuntimeContext
from pyflink.datastream.state import ValueStateDescriptor, StateTtlConfig


class OverheatDetector(KeyedProcessFunction):
    """Emits an alert when a device exceeds 85C for two consecutive events."""

    def open(self, runtime_context: RuntimeContext) -> None:
        ttl_config = (
            StateTtlConfig.new_builder(Time.hours(6))
            .set_update_type(StateTtlConfig.UpdateType.OnCreateAndWrite)
            .cleanup_in_rocksdb_compact_filter(1000)
            .build()
        )
        descriptor = ValueStateDescriptor("last_temp", Types.DOUBLE())
        descriptor.enable_time_to_live(ttl_config)
        self.last_temp_state = runtime_context.get_state(descriptor)

    def process_element(self, value, ctx):
        device_id, cpu_temp, event_ts = value
        prev_temp = self.last_temp_state.value()
        self.last_temp_state.update(cpu_temp)

        if prev_temp is not None and prev_temp > 85.0 and cpu_temp > 85.0:
            yield (device_id, "CRITICAL_OVERHEAT", cpu_temp, event_ts)
```

---

## 4. Common Mistakes & Pitfalls

1. **Forgetting `table.exec.source.idle-timeout`:** If a 12-partition Kafka topic has 1 quiet partition, the global watermark stalls permanently and zero event-time windows emit output.
2. **Unbounded Regular Stream-Stream Joins Without State TTL:** Writing `SELECT * FROM stream_a JOIN stream_b ON a.id = b.id` retains **every event from both streams forever** in RocksDB until the cluster runs out of disk. Always use **Interval Joins** or set an explicit `table.exec.state.ttl`.
3. **Checkpoint Timeout Shorter Than Heavy State Snapshot Under Backpressure:** Leads to cascading checkpoint failures and restart loops. Enable unaligned checkpoints (`unaligned.enabled=true`) and monitor checkpoint alignment duration.
4. **Ignoring Kafka Transaction Timeout (`transaction.timeout.ms`):** For Flink EOS Kafka sinks, broker `transaction.max.timeout.ms` must be `>=` Flink's `transaction.timeout.ms`, which itself must exceed `checkpoint.interval + max_checkpoint_duration`.
5. **High-Cardinality Hot Keys After `keyBy()`:** A single skewed key sends 80% of traffic to one TaskManager slot, bottlenecking the entire pipeline regardless of total cluster parallelism. Mitigate with two-phase local-global aggregation (`table.optimizer.agg-phase-strategy = TWO_PHASE`).

---

## 5. Hands-on Exercise

### Build & Trace an Event-Time Watermark & Late-Data Pipeline
1. Run the Python Flink-style stream processor simulator in [004_flink_style_stream_processor.py](../examples/004_flink_style_stream_processor.py) to inspect out-of-order events, watermark progression, tumbling window emissions, allowed lateness, and side-output routing:
   ```bash
   python ../examples/004_flink_style_stream_processor.py
   ```
2. Inspect and run the real Flink SQL job in [001_telemetry_aggregation.sql](../lab/flink/001_telemetry_aggregation.sql) against the local Docker lab.
3. **Acceptance Criteria:**
   - Trace an event arriving 8 seconds late (within a 10-second watermark bound) vs 45 seconds late (outside watermark bound) and explain why the first joins its exact window while the second routes to late handling / side output.
   - Trigger a manual Flink **Savepoint**, stop the job, increase parallelism, and resume cleanly from the savepoint path without losing window state.
   - Identify from Flink Web UI metrics which operator is the true bottleneck when simulating a slow sink.

---

## 6. Official Documentation References

- Apache Flink Architecture Overview: https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/flink-architecture/
- Event Time & Watermarks (Including Idle Sources): https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/
- Checkpointing, Unaligned Checkpoints & Savepoints: https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/checkpoints/
- RocksDB State Backend & State TTL: https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/state_backends/
- Flink SQL Windowing TVFs & Joins: https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/table/sql/queries/window-tvf/

---

> **Previous:** [Chapter 009 — Redpanda, Schema Registry, Avro, and Protobuf](../009_Redpanda_Schema_Registry_Avro_and_Protobuf/009_Redpanda_Schema_Registry_Avro_and_Protobuf_English.md) | **Next:** [Chapter 011 — ClickHouse and Analytical Databases](../011_ClickHouse_and_Analytical_Databases/011_ClickHouse_and_Analytical_Databases_English.md)
