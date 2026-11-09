-- PostgreSQL initialization script
CREATE TABLE IF NOT EXISTS logs (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ DEFAULT NOW(),
    session_id TEXT,
    prompt TEXT,
    model TEXT,
    provider TEXT,
    pool TEXT,
    route_reason TEXT,
    routing_latency_ms REAL,
    provider_call_latency_ms REAL,
    tokens_in INTEGER,
    tokens_out INTEGER,
    total_cost_usd REAL,
    circuit_state_before TEXT,
    circuit_state_after TEXT,
    success BOOLEAN,
    cached BOOLEAN,
    error_type TEXT,
    response_json JSONB
);

CREATE INDEX IF NOT EXISTS idx_logs_ts ON logs(ts DESC);
CREATE INDEX IF NOT EXISTS idx_logs_session ON logs(session_id);
CREATE INDEX IF NOT EXISTS idx_logs_pool ON logs(pool);
CREATE INDEX IF NOT EXISTS idx_logs_model ON logs(model);
