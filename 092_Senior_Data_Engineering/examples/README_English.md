# Runnable Python Examples (Zero External Dependencies)

[Persian](./README_Persian.md) · [Course Handbook](../README_English.md) · [Execution Guide](../RUNNING_English.md)

All seven examples in this directory run with **Python 3.10+ standard library only** so you can study core Senior Data Engineering internals locally without waiting for containers or external packages. For the full multi-service Redpanda + Flink + ClickHouse + PostgreSQL + Prometheus + Grafana stack, see [Local Streaming Lab](../lab/README_English.md).

## Working Directory

Run all commands from `092_Senior_Data_Engineering/`.

## Example Index

| File | Concept Covered | Input | Expected Output |
| :--- | :--- | :--- | :--- |
| `001_etl_pipeline_and_data_quality.py` | Lazy generator ETL, schema/domain validation, deduplication, DLQ quarantine, reconciliation | `examples/data/sample_telemetry_events.jsonl` | 14 lines read, 10 valid unique, 1 duplicate, 3 quarantined, `Reconciled: True` |
| `002_analytical_sql_sqlite_lab.py` | `ROW_NUMBER` dedup, 3-day moving average, `LAG` sessionization, SCD Type 2, `EXPLAIN QUERY PLAN` | In-memory seeded SQLite tables | Deduplicated orders, moving averages, 3 derived sessions, SCD2 point-in-time row, index usage |
| `003_partitioned_event_stream_sim.py` | Kafka-style partitioned log, hot-key skew vs salting, consumer group offsets, lag, idempotent replay | 100 synthetic skewed events | Partition counts before/after salting, `Lag after full drain: 0`, 100 applied, 100 duplicates skipped |
| `004_flink_style_stream_processor.py` | Event-time tumbling windows, bounded out-of-orderness watermarks, late side output, checkpoint restore | Out-of-order event stream | 4 closed 60s windows, 1 late event routed to side output, `Checkpoint recovery verified: True` |
| `005_columnar_olap_vs_row_oltp.py` | ClickHouse MergeTree concepts: columnar projection, 8192-row sparse granule index, Delta+zlib compression | 50,000 sorted synthetic rows | Compression ratio (>10x vs JSON) and sparse granule pruning count |
| `006_schema_evolution_and_binary_encoding.py` | Schema Registry BACKWARD/FORWARD compatibility rules & 5-byte wire header + varint binary framing | Schema v1/v2/v3 + 1,000 events | v1->v2 compatible, v2->v3 rejected with reasons, >80% wire size reduction vs JSON |
| `007_prometheus_metrics_and_lag_monitor.py` | Prometheus text exposition (Counter/Gauge/Histogram) & streaming lag/backpressure/DLQ SLO alerting | Simulated 3-partition pipeline snapshot | Valid Prometheus `/metrics` text + 3 fired alerts (`KafkaConsumerLagHigh`, `FlinkBackpressureSustained`, `DataQualityDLQSpike`) |

## Run Commands

### Windows (`cmd /c`)

```bat
cmd /c python examples\001_etl_pipeline_and_data_quality.py
cmd /c python examples\002_analytical_sql_sqlite_lab.py
cmd /c python examples\003_partitioned_event_stream_sim.py
cmd /c python examples\004_flink_style_stream_processor.py
cmd /c python examples\005_columnar_olap_vs_row_oltp.py
cmd /c python examples\006_schema_evolution_and_binary_encoding.py
cmd /c python examples\007_prometheus_metrics_and_lag_monitor.py
cmd /c python -m unittest discover -s tests -v
```

### Linux / macOS

```bash
python3 examples/001_etl_pipeline_and_data_quality.py
python3 -m unittest discover -s tests -v
```

## Important Limitations

- These scripts are single-process educational simulations designed to make internal algorithms transparent and testable offline.
- They do not replace distributed network replication, JVM/RocksDB state tuning, or real multi-node disk I/O profiling. Use the Docker Compose lab in `../lab/` for real service behavior.
