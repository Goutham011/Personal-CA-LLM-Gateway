# Architecture: Personal CA LLM Gateway

## High-Level Data Flow

```
Client/App                        Gateway Service                       Provider API Pool
---------                           --------------                       -----------------
POST /v1/chat                      ┌─ Router (prompt/session)           Groq Free Tier
                                   │   ├─ Route Decision (<2ms)        Cerebras Free
                                   │   └─ Session-Sticky Cache         Gemini Flash (Free)
                                   │
                                   ├─ Circuit Breaker Manager          Together Free Tier
                                   │   CLOSED ──(429/timeout)──> OPEN ──> HALF-OPEN
                                   │
                                   ├─ Provider Abstraction Layer       OpenAI-Compatible
                                   │   ├─ Primary Provider Attempt
                                   │   ├─ Retry w/ Exponential Backoff   OpenAI Free Tier
                                   │   └─ Fallback Chain                 DeepSeek
                                   │
                                   ├─ Cost & Token Calculator            Any Model
                                   │   usage.total_tokens + pricing.yml
                                   │
                                   ├─ Session Cache (in-mem)             Models change, but session sticks
                                   │   key: session_id → (model, provider, ts)
                                   │
                                   └─ Telemetry Logger (aiosqlite)       Logs Table
                                        ┌─ request_id, session_id, model, provider, route_reason
                                        ├─ tokens_in, tokens_out, cost_usd, latency_ms
                                        ├─ circuit_state_before, circuit_state_after
                                        ├─ success, cached, error_type
                                        └─ response_json
```

---

## Component Breakdown

### 1. FastAPI Gateway (app/main.py)

| Route | Method | Purpose |
|---|---|---|
| `/v1/chat` | POST | Primary entrypoint. Payload includes `prompt`, optional `session_id`, `tools=[]`. Returns model answer with full telemetry. |
| `/v1/router/debug` | GET | Dump latest 10 route decisions for inspection. |
| `/v1/circuitbreakers` | GET | JSON of current breaker states across providers/pools. |

### 2. Router (app/router.py)

Function signature:

```python
def route(prompt: str, tools: list[str], session_id: str | None) -> dict:
    return {
        "pool": "cheap" | "strong",
        "reason": "keyword:loan",
        "routing_latency_ms": 0.7
    }
```

**Heuristics:**
- Tokenize prompt → count words.
- Keyword triggers: `tax`, `loan`, `SIP`, `EMI`, `HUF`, `Section`, `depreciation`, `wealth`, `40AD`, `80EEB`.
- Code block detection → hard rule for `strong`.
- Session check: if `session_id` exists in `session_cache`, return cached route (session-sticky).
- Cost target: aim for `<0.01% of request latency` spent in routing logic.

### 3. Circuit Breaker State Machine (app/circuit_breaker.py)

State diagram:
```
           success            error_count >= threshold
      ┌─────────────┐  ───────────────────────────────┐
      │   CLOSED    │                                 ▼
      └──────┬──────┘                          ┌────────┐
             │    error                         │  OPEN  │
             ├─────────────── 429 OR 5xx ───────┘        │
      success│                               success  fail
    (back to CLOSED)                    after cooldown  │
             │                                         │
      error_count < threshold ────────────────────────┘
             │
             ▼
       HALF-OPEN
      (trial request; on success → CLOSED, on fail → OPEN)
```

- Threshold: 3 consecutive failures.
- Cooldown: 60 seconds.
- Thread-safe using `asyncio.Lock`.

### 4. Provider Abstraction (app/providers/)

#### `BaseProvider` (App Interface)
```python
class BaseProvider:
    async def generate(self, messages: list, stream=False) -> dict
    async def get_usage(self, response) -> dict
    def cost(self, input_t: int, output_t: int) -> float
```

#### `OpenAICompatible` (Generic)
Wraps `httpx.AsyncClient` against `/v1/chat/completions`. Accepts OpenAI-style payload to unify calls across Groq, Cerebras, Gemini (via OpenAI-compatible proxy).

#### `MockProvider` (Testing)
Returns deterministic responses from fixtures for repeatable pytest runs. No API calls.

### 5. Cost & Token Tracker (app/billing.py)

Configuration:

```yaml
# config/pricing.yml
groq:
  model_pricing_per_1k:
    llama-3.1-8b-instant: 0.0005
    llama-3.3-70b-versatile: 0.0015
cerebras:
  model_pricing_per_1k:
    llama-3.1-8b: 0.0003
    llama-3.3-70b: 0.002
# ...etc
```

Token fallback chain:
1. Extract `response.usage.total_tokens` if present.
2. Use `tiktoken` for OpenAI-compatible tokens.
3. Fallback: rough estimate (1 token ≈ 4 chars in English, 1.5 in mixed).

### 6. Session-Sticky Cache (internal/session_store.py)

Simple in-memory `dict` with TTL:

```python
session_store: dict[str, dict] = {
    "uuid123": {
        "model_selected": "groq-llama-3.3-70b-versatile",
        "pool": "strong",
        "selected_at": 1720000000,
        "expires_at": 172003600  # 1h ttl
    }
}
```

### 7. SQLite Logging (app/db.py)

Table schema (`logs` table):

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | Auto-increment |
| ts | TIMESTAMP | `DEFAULT CURRENT_TIMESTAMP` |
| session_id | TEXT | Nullable, links multi-step traces |
| prompt | TEXT | Original prompt string |
| model | TEXT | Selected model name |
| provider | TEXT | Provider name (groq, cerebras, ...) |
| pool | TEXT | cheap \| strong |
| route_reason | TEXT | Router decision explanation |
| routing_latency_ms | REAL | Time spent in router |
| provider_call_latency_ms | REAL | Time waiting for provider response |
| tokens_in | INTEGER | Prompt tokens (counted after provider call, from usage) |
| tokens_out | INTEGER | Completion tokens |
| total_cost_usd | REAL | `tokens * pricing` |
| circuit_state_before | TEXT | CLOSED \| OPEN \| HALF-OPEN |
| circuit_state_after | TEXT | Final state after request |
| success | BOOLEAN | True if answer received without error |
| cached | BOOLEAN | Hit the in-memory response cache |
| error_type | TEXT | 400, 429, 500, timeout, None |
| response_json | TEXT | Raw provider response (optional) |

---

## Tech Stack Decisions

| Layer | Choice | Rationale |
|---|---|---|
| API Framework | **FastAPI + Async** | Non-blocking I/O for high concurrency; automatic OpenAPI docs |
| HTTP Client | **httpx AsyncClient** | Supports connection pooling, time-outs, retries |
| DB / Persistence | **SQLite + aiosqlite** | Zero setup, ACID compliance, async-friendly |
| Cache | **in-memory dict** | Fast TTL-based session stickiness; Redis deferred |
| Testing | **pytest-asyncio** | Clean async test fixtures |
| Configuration | **Pydantic Settings + YAML pricing table** | Type-safe env loading, dynamic pricing updates |
| Rate-Limit / Circuit Breaker | **Custom state machine** | Full control for portfolio presentation |

---

## Personal CA Agent Tools (app/tools/)

1. `tax_calculator.py` — Returns yearly tax liability, comparison of Old vs New regime.
2. `sip_emi_calculator.py` — Compares EMI cost vs SIP corpus growth using compound interest formula.
3. `tax_code_lookup.py` — Returns official text of Income Tax Act sections (static JSON KB).
