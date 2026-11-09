import sqlite3
from contextlib import contextmanager
from typing import Generator, Optional

DB_PATH = "/Users/gouthamsai/opencode_1/AI-Project/gateway_logs.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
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
            response_json TEXT
        )
    """)
    conn.commit()
    conn.close()

@contextmanager
def get_conn() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(DB_PATH)
    try:
        yield conn
    finally:
        conn.close()

def log_request(data: dict):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO logs (
                session_id, prompt, model, provider, pool, route_reason,
                routing_latency_ms, provider_call_latency_ms, tokens_in, tokens_out,
                total_cost_usd, circuit_state_before, circuit_state_after,
                success, cached, error_type, response_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("session_id"), data.get("prompt"), data.get("model"),
            data.get("provider"), data.get("pool"), data.get("route_reason"),
            data.get("routing_latency_ms"), data.get("provider_call_latency_ms"),
            data.get("tokens_in"), data.get("tokens_out"), data.get("total_cost_usd"),
            data.get("circuit_state_before"), data.get("circuit_state_after"),
            data.get("success"), data.get("cached"), data.get("error_type"),
            data.get("response_json")
        ))
        conn.commit()

def get_logs(limit: int = 100) -> list:
    with get_conn() as conn:
        cur = conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(zip([col[0] for col in conn.description], row)) for row in cur.fetchall()]
