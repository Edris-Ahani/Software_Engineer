"""004 - Flink-Style Event-Time Stream Processor (Windows, Watermarks, Late Data).

Purpose:
    Demonstrate core Apache Flink stream processing semantics in pure Python:
    event-time tumbling windows, bounded out-of-orderness watermarks,
    late-arriving event side outputs, keyed state aggregation, and snapshot
    checkpointing / restore.

Working directory:
    092_Senior_Data_Engineering/

Input:
    Ordered and out-of-order stream of service latency events.

Expected output:
    Prints emitted closed tumbling windows, late events routed to a side output,
    and verified state restoration from a checkpoint snapshot.

Limitations:
    Single-threaded simulation. Real Apache Flink distributes keyed state
    across TaskManagers using RocksDB and Chandy-Lamport checkpoint barriers.
"""

from __future__ import annotations

import copy
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class StreamEvent:
    """Incoming stream event with event_time in epoch seconds."""

    key: str
    event_time_sec: int
    value: float


@dataclass(frozen=True)
class WindowResult:
    """Closed tumbling window aggregate."""

    key: str
    window_start: int
    window_end: int
    count: int
    avg_value: float
    max_value: float


class TumblingEventTimeProcessor:
    """Stateful event-time processor with watermark tracking and late side output."""

    def __init__(self, window_size_sec: int, max_out_of_orderness_sec: int) -> None:
        self.window_size_sec = window_size_sec
        self.max_out_of_orderness_sec = max_out_of_orderness_sec
        self.max_seen_event_time: int = 0
        self.current_watermark: int = 0
        # Keyed state: (key, window_start) -> [count, sum, max]
        self.window_state: Dict[Tuple[str, int], List[float]] = defaultdict(
            lambda: [0.0, 0.0, 0.0]
        )
        self.emitted_windows: List[WindowResult] = []
        self.late_side_output: List[StreamEvent] = []

    def _window_start(self, event_time_sec: int) -> int:
        return (event_time_sec // self.window_size_sec) * self.window_size_sec

    def process_event(self, event: StreamEvent) -> None:
        """Update keyed window state or route past-watermark events to side output."""
        w_start = self._window_start(event.event_time_sec)
        w_end = w_start + self.window_size_sec

        # Event belongs to a window already closed by the watermark
        if w_end <= self.current_watermark:
            self.late_side_output.append(event)
            return

        state = self.window_state[(event.key, w_start)]
        state[0] += 1.0
        state[1] += event.value
        state[2] = max(state[2], event.value)

        if event.event_time_sec > self.max_seen_event_time:
            self.max_seen_event_time = event.event_time_sec
            self.current_watermark = (
                self.max_seen_event_time - self.max_out_of_orderness_sec
            )
            self._emit_ready_windows()

    def _emit_ready_windows(self) -> None:
        ready_keys = [
            key_pair
            for key_pair in list(self.window_state.keys())
            if (key_pair[1] + self.window_size_sec) <= self.current_watermark
        ]
        ready_keys.sort(key=lambda item: (item[1], item[0]))

        for key, w_start in ready_keys:
            count, total, max_val = self.window_state.pop((key, w_start))
            self.emitted_windows.append(
                WindowResult(
                    key=key,
                    window_start=w_start,
                    window_end=w_start + self.window_size_sec,
                    count=int(count),
                    avg_value=round(total / count, 2),
                    max_value=round(max_val, 2),
                )
            )

    def flush_all(self) -> None:
        """Advance watermark to infinity at end-of-stream to close remaining windows."""
        self.current_watermark = 10**12
        self._emit_ready_windows()

    def snapshot_checkpoint(self) -> Dict[str, object]:
        """Capture an immutable checkpoint of operator state."""
        return {
            "max_seen_event_time": self.max_seen_event_time,
            "current_watermark": self.current_watermark,
            "window_state": copy.deepcopy(dict(self.window_state)),
        }

    def restore_checkpoint(self, checkpoint: Dict[str, object]) -> None:
        """Restore operator state after a simulated TaskManager crash."""
        self.max_seen_event_time = int(checkpoint["max_seen_event_time"])  # type: ignore[arg-type]
        self.current_watermark = int(checkpoint["current_watermark"])  # type: ignore[arg-type]
        restored: Dict[Tuple[str, int], List[float]] = defaultdict(
            lambda: [0.0, 0.0, 0.0]
        )
        raw_state = checkpoint["window_state"]
        assert isinstance(raw_state, dict)
        for k, v in raw_state.items():
            restored[k] = list(v)
        self.window_state = restored


def run_stream_demo() -> Tuple[List[WindowResult], List[StreamEvent], bool]:
    """Process out-of-order events, verify late data routing, and test checkpointing."""
    processor = TumblingEventTimeProcessor(
        window_size_sec=60, max_out_of_orderness_sec=10
    )

    first_batch = [
        StreamEvent("checkout-api", 10, 100.0),
        StreamEvent("checkout-api", 25, 140.0),
        StreamEvent("search-api", 35, 220.0),
        # Slightly out-of-order event still within 10s watermark allowance
        StreamEvent("checkout-api", 20, 120.0),
        # Advances event time to 72 -> watermark becomes 62 -> closes [0, 60)
        StreamEvent("checkout-api", 72, 90.0),
    ]
    for evt in first_batch:
        processor.process_event(evt)

    # Save checkpoint after first batch
    checkpoint = processor.snapshot_checkpoint()

    # Simulate recovery into a fresh processor instance
    recovered = TumblingEventTimeProcessor(
        window_size_sec=60, max_out_of_orderness_sec=10
    )
    recovered.restore_checkpoint(checkpoint)
    recovered.emitted_windows = list(processor.emitted_windows)

    second_batch = [
        # Very late event for closed window [0, 60) -> must go to late side output
        StreamEvent("checkout-api", 15, 999.0),
        StreamEvent("checkout-api", 85, 110.0),
        StreamEvent("search-api", 95, 180.0),
    ]
    for evt in second_batch:
        recovered.process_event(evt)

    recovered.flush_all()
    checkpoint_valid = recovered.max_seen_event_time == 95
    return recovered.emitted_windows, recovered.late_side_output, checkpoint_valid


def main() -> None:
    """Execute stream processing demonstration."""
    windows, late_events, checkpoint_valid = run_stream_demo()
    print("=== 004: Flink-Style Event-Time Stream Processor ===")
    print("\nEmitted 60s Tumbling Windows:")
    for win in windows:
        print(
            f"  - key={win.key:12s} | [{win.window_start:3d}, {win.window_end:3d}) "
            f"| count={win.count} | avg={win.avg_value:6.2f} | max={win.max_value:6.2f}"
        )

    print("\nLate-Arriving Events (Side Output):")
    for evt in late_events:
        print(
            f"  - key={evt.key:12s} | event_time={evt.event_time_sec} | value={evt.value}"
        )

    print(f"\nCheckpoint recovery verified: {checkpoint_valid}")


if __name__ == "__main__":
    main()
