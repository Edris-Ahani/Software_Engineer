"""003 - Partitioned Event Stream Simulator (Kafka Core Concepts).

Purpose:
    Model core distributed messaging mechanics from Apache Kafka and Redpanda:
    append-only partitioned logs, deterministic key hashing, hot-key partition
    skew vs salted keys, consumer groups, offset tracking, lag calculation,
    replay from an earlier offset, and idempotent sink deduplication.

Working directory:
    092_Senior_Data_Engineering/

Input:
    Synthetic skewed telemetry workload generated deterministically in-memory.

Expected output:
    Prints partition distribution before and after key salting, consumer group
    offset progress, consumer lag, and idempotent replay verification.

Limitations:
    Runs single-process in memory without network replication or disk segments.
    Use lab/docker-compose.yml with Redpanda for real broker testing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple


@dataclass(frozen=True)
class EventMessage:
    """Immutable record appended to a topic partition."""

    offset: int
    key: str
    event_id: str
    payload: Dict[str, object]


class PartitionedTopic:
    """In-memory model of a Kafka/Redpanda partitioned append-only log."""

    def __init__(self, name: str, num_partitions: int) -> None:
        if num_partitions <= 0:
            raise ValueError("num_partitions must be positive")
        self.name = name
        self.num_partitions = num_partitions
        self.partitions: List[List[EventMessage]] = [
            [] for _ in range(num_partitions)
        ]

    def _partition_for_key(self, key: str) -> int:
        digest = hashlib.md5(key.encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "big") % self.num_partitions

    def produce(
        self, key: str, event_id: str, payload: Dict[str, object]
    ) -> Tuple[int, int]:
        """Append a message to the partition determined by hashing the key."""
        partition_id = self._partition_for_key(key)
        partition_log = self.partitions[partition_id]
        offset = len(partition_log)
        partition_log.append(
            EventMessage(offset=offset, key=key, event_id=event_id, payload=payload)
        )
        return partition_id, offset

    def distribution(self) -> Dict[int, int]:
        """Return message count per partition to inspect hot-key skew."""
        return {idx: len(log) for idx, log in enumerate(self.partitions)}

    def high_watermark(self, partition_id: int) -> int:
        """Return the next offset to be written (total records in partition)."""
        return len(self.partitions[partition_id])


class ConsumerGroup:
    """Tracks committed offsets and idempotent sink state across partitions."""

    def __init__(self, group_id: str, topic: PartitionedTopic) -> None:
        self.group_id = group_id
        self.topic = topic
        self.committed_offsets: Dict[int, int] = {
            p: 0 for p in range(topic.num_partitions)
        }
        self.processed_event_ids: Set[str] = set()
        self.sink_applied_count: int = 0
        self.duplicate_skipped_count: int = 0

    def poll_and_commit(self, max_records_per_partition: int) -> int:
        """Consume up to max_records_per_partition per partition with idempotency."""
        consumed = 0
        for partition_id in range(self.topic.num_partitions):
            start_offset = self.committed_offsets[partition_id]
            log = self.topic.partitions[partition_id]
            batch = log[start_offset : start_offset + max_records_per_partition]
            for message in batch:
                consumed += 1
                if message.event_id in self.processed_event_ids:
                    self.duplicate_skipped_count += 1
                else:
                    self.processed_event_ids.add(message.event_id)
                    self.sink_applied_count += 1
            self.committed_offsets[partition_id] = start_offset + len(batch)
        return consumed

    def reset_offsets(self, target_offset: int = 0) -> None:
        """Rewind offsets to simulate Kafka replay or crash recovery."""
        for partition_id in self.committed_offsets:
            self.committed_offsets[partition_id] = max(0, target_offset)

    def total_lag(self) -> int:
        """Compute total uncommitted lag across all partitions."""
        return sum(
            self.topic.high_watermark(p) - offset
            for p, offset in self.committed_offsets.items()
        )


def run_simulation() -> Dict[str, object]:
    """Compare skewed keys vs salted keys and verify idempotent replay."""
    skewed_topic = PartitionedTopic(name="telemetry.raw", num_partitions=4)
    salted_topic = PartitionedTopic(name="telemetry.salted", num_partitions=4)

    # 80% of events belong to one whale tenant ("tenant-whale")
    for idx in range(100):
        tenant = "tenant-whale" if idx < 80 else f"tenant-{idx % 5}"
        event_id = f"evt-{idx:04d}"
        payload = {"tenant": tenant, "latency_ms": 50 + (idx % 40)}
        skewed_topic.produce(key=tenant, event_id=event_id, payload=payload)

        # Salting spreads a hot key across 4 sub-buckets while preserving key prefix
        salted_key = f"{tenant}#salt-{idx % 4}"
        salted_topic.produce(key=salted_key, event_id=event_id, payload=payload)

    group = ConsumerGroup(group_id="analytics-writer", topic=salted_topic)
    first_poll = group.poll_and_commit(max_records_per_partition=10)
    mid_lag = group.total_lag()

    # Drain remaining records
    while group.total_lag() > 0:
        group.poll_and_commit(max_records_per_partition=25)
    final_lag = group.total_lag()

    # Simulate crash/replay by rewinding offsets to 0 and re-consuming
    group.reset_offsets(0)
    while group.total_lag() > 0:
        group.poll_and_commit(max_records_per_partition=50)

    return {
        "skewed_distribution": skewed_topic.distribution(),
        "salted_distribution": salted_topic.distribution(),
        "first_poll_consumed": first_poll,
        "mid_lag": mid_lag,
        "final_lag": final_lag,
        "sink_applied_count": group.sink_applied_count,
        "duplicate_skipped_count": group.duplicate_skipped_count,
    }


def main() -> None:
    """Print partition skew comparison and consumer group replay results."""
    result = run_simulation()
    print("=== 003: Partitioned Event Stream Simulation ===")
    print(f"Skewed partition counts : {result['skewed_distribution']}")
    print(f"Salted partition counts : {result['salted_distribution']}")
    print(f"First poll consumed     : {result['first_poll_consumed']}")
    print(f"Lag after first poll    : {result['mid_lag']}")
    print(f"Lag after full drain    : {result['final_lag']}")
    print(f"Unique events applied   : {result['sink_applied_count']}")
    print(f"Duplicates skipped      : {result['duplicate_skipped_count']}")


if __name__ == "__main__":
    main()
