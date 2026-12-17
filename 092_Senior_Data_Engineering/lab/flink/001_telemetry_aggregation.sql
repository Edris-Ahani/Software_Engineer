-- Apache Flink SQL real-time streaming aggregation job.
-- Reads JSON telemetry events from Redpanda (Kafka-compatible), enforces a
-- 10-second bounded out-of-orderness watermark, and emits 1-minute tumbling
-- window aggregates to a downstream Kafka topic.

CREATE TABLE telemetry_raw (
    event_id STRING,
    tenant_id STRING,
    service STRING,
    metric STRING,
    `value` DOUBLE,
    status_code INT,
    event_time TIMESTAMP_LTZ(3),
    WATERMARK FOR event_time AS event_time - INTERVAL '10' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = 'telemetry.raw',
    'properties.bootstrap.servers' = 'redpanda:9092',
    'properties.group.id' = 'flink-telemetry-aggregator',
    'scan.startup.mode' = 'earliest-offset',
    'format' = 'json',
    'json.timestamp-format.standard' = 'ISO-8601'
);

CREATE TABLE telemetry_1m_aggregates (
    tenant_id STRING,
    service STRING,
    window_start TIMESTAMP_LTZ(3),
    window_end TIMESTAMP_LTZ(3),
    event_count BIGINT,
    avg_latency_ms DOUBLE,
    max_latency_ms DOUBLE,
    errors_5xx BIGINT
) WITH (
    'connector' = 'kafka',
    'topic' = 'telemetry.agg.1m',
    'properties.bootstrap.servers' = 'redpanda:9092',
    'format' = 'json'
);

INSERT INTO telemetry_1m_aggregates
SELECT
    tenant_id,
    service,
    window_start,
    window_end,
    COUNT(*) AS event_count,
    AVG(`value`) AS avg_latency_ms,
    MAX(`value`) AS max_latency_ms,
    SUM(CASE WHEN status_code >= 500 THEN 1 ELSE 0 END) AS errors_5xx
FROM TABLE(
    TUMBLE(TABLE telemetry_raw, DESCRIPTOR(event_time), INTERVAL '1' MINUTE)
)
GROUP BY tenant_id, service, window_start, window_end;
