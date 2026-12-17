-- Operational OLTP source schema prepared for safe incremental extraction & CDC.

CREATE TABLE IF NOT EXISTS tenants (
    tenant_id TEXT PRIMARY KEY,
    plan_tier TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    order_id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents >= 0),
    status TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enable full before/after row images for logical replication (Debezium CDC).
ALTER TABLE tenants REPLICA IDENTITY FULL;
ALTER TABLE orders REPLICA IDENTITY FULL;

-- Support high-watermark incremental polling without sequential table scans.
CREATE INDEX IF NOT EXISTS idx_orders_updated_at ON orders (updated_at, order_id);

INSERT INTO tenants (tenant_id, plan_tier) VALUES
    ('tenant-alpha', 'enterprise'),
    ('tenant-beta', 'pro'),
    ('tenant-gamma', 'starter')
ON CONFLICT (tenant_id) DO NOTHING;

INSERT INTO orders (tenant_id, amount_cents, status) VALUES
    ('tenant-alpha', 19900, 'paid'),
    ('tenant-beta', 4900, 'paid'),
    ('tenant-gamma', 9900, 'pending');
