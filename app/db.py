"""Async wrapper around synchronous SQLite for telemetry logging."""
import asyncio
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional, Generator

DB_PATH = Path("/Users/gouthamsai/opencode_1/AI-Project/gateway_logs.db")

_schema = """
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
);

CREATE INDEX IF NOT EXISTS idx_logs_ts ON logs(ts DESC);
CREATE INDEX IF NOT EXISTS idx_logs_session ON logs(session_id);
CREATE INDEX IF NOT EXISTS idx_logs_pool ON logs(pool);
CREATE INDEX IF NOT EXISTS idx_logs_model ON logs(model);
"""


@contextmanager
def _get_sync_conn() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    try:
        yield conn
    finally:
        conn.close()


async def init_db():
    """Initialize database schema in background thread."""
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _sync_init_db)


def _sync_init_db():
    with _get_sync_conn() as conn:
        conn.executescript(_schema)
        conn.commit()


async def log_request(data: dict) -> bool:
    """Log request telemetry asynchronously using executor."""
    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _sync_log, data)
        return True
    except Exception as e:
        print(f"[WARNING] Failed to log request: {e}")
        return False


def _sync_log(data: dict):
    with _get_sync_conn() as conn:
        conn.execute(
            """INSERT INTO logs (
                session_id, prompt, model, provider, pool, route_reason,
                routing_latency_ms, provider_call_latency_ms, tokens_in, tokens_out,
                total_cost_usd, circuit_state_before, circuit_state_after,
                success, cached, error_type, response_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data.get("session_id"), data.get("prompt"), data.get("model"),
                data.get("provider"), data.get("pool"), data.get("route_reason"),
                data.get("routing_latency_ms"), data.get("provider_call_latency_ms"),
                data.get("tokens_in"), data.get("tokens_out"), data.get("total_cost_usd"),
                data.get("circuit_state_before"), data.get("circuit_state_after"),
                data.get("success"), data.get("cached"), data.get("error_type"),
                str(data.get("response_json"))[:1000] if data.get("response_json") else None,
            ),
        )
        conn.commit()


async def get_logs(limit: int = 100, offset: int = 0) -> list:
    """Retrieve recent logs asynchronously."""
    try:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_get_logs, limit, offset)
    except Exception as e:
        print(f"[ERROR] Failed to retrieve logs: {e}")
        return []


def _sync_get_logs(limit: int, offset: int) -> list:
    with _get_sync_conn() as conn:
        cursor = conn.execute(
            "SELECT * FROM logs ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
        rows = cursor.fetchall()
        if not rows:
            return []
        
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in rows]


async def get_log_count() -> int:
    """Get total number of logged requests."""
    try:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_get_count)
    except Exception:
        return 0


def _sync_get_count() -> int:
    with _get_sync_conn() as conn:
        cursor = conn.execute("SELECT COUNT(*) FROM logs")
        return cursor.fetchone()[0]
