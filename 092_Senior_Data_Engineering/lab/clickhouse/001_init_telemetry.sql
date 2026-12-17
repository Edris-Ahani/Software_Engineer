-- ClickHouse analytical schema for real-time telemetry ingestion and rollups.
CREATE DATABASE IF NOT EXISTS analytics;

-- 1. Raw telemetry fact table using MergeTree with time-series codecs and TTL.
CREATE TABLE IF NOT EXISTS analytics.telemetry_events
(
    event_id String CODEC(ZSTD(1)),
    tenant_id LowCardinality(String),
    service LowCardinality(String),
    metric LowCardinality(String),
    value Float64 CODEC(Gorilla, ZSTD(1)),
    status_code UInt16 CODEC(T64, ZSTD(1)),
    event_time DateTime64(3, 'UTC') CODEC(DoubleDelta, ZSTD(1)),
    ingested_at DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_time)
ORDER BY (tenant_id, service, metric, event_time)
TTL toDateTime(event_time) + INTERVAL 90 DAY DELETE
SETTINGS index_granularity = 8192;

-- 2. Pre-aggregated 1-minute rollup target using AggregatingMergeTree.
CREATE TABLE IF NOT EXISTS analytics.telemetry_1m_rollup
(
    tenant_id LowCardinality(String),
    service LowCardinality(String),
    bucket_1m DateTime('UTC'),
    event_count AggregateFunction(count, UInt64),
    avg_latency AggregateFunction(avg, Float64),
    p95_latency AggregateFunction(quantile(0.95), Float64),
    errors_5xx AggregateFunction(sum, UInt64)
)
ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(bucket_1m)
ORDER BY (tenant_id, service, bucket_1m);

-- 3. Incremental Materialized View automatically updating rollups on every insert.
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_telemetry_1m_rollup
TO analytics.telemetry_1m_rollup
AS
SELECT
    tenant_id,
    service,
    toStartOfMinute(event_time) AS bucket_1m,
    countState(toUInt64(1)) AS event_count,
    avgState(value) AS avg_latency,
    quantileState(0.95)(value) AS p95_latency,
    sumState(toUInt64(if(status_code >= 500, 1, 0))) AS errors_5xx
FROM analytics.telemetry_events
GROUP BY tenant_id, service, bucket_1m;

-- 4. Optional Kafka engine table subscribing directly to Redpanda telemetry.raw.
CREATE TABLE IF NOT EXISTS analytics.kafka_telemetry_raw
(
    event_id String,
    tenant_id String,
    service String,
    metric String,
    value Float64,
    status_code UInt16,
    event_time DateTime64(3, 'UTC')
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = 'redpanda:9092',
    kafka_topic_list = 'telemetry.raw',
    kafka_group_name = 'clickhouse_telemetry_ingest',
    kafka_format = 'JSONEachRow',
    kafka_num_consumers = 1,
    kafka_max_block_size = 65536;

CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_kafka_to_telemetry
TO analytics.telemetry_events
AS
SELECT
    event_id,
    tenant_id,
    service,
    metric,
    value,
    status_code,
    event_time
FROM analytics.kafka_telemetry_raw;
