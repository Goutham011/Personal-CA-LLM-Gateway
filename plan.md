# AI-Project: Multi-Provider LLM Gateway + Auto-Routing + Agent Evals

> A resilient, self-healing LLM Gateway with dynamic free-tier failover, multi-provider auto-routing, circuit breaker telemetry, and deterministic agent evaluation for Personal CA & Wealth Optimization.

## 1. Core Architecture Overview

A backend infrastructure service sitting between client applications (or agents) and multiple LLM provider APIs:

1. **Client Request:** Sends a prompt/trace payload to `POST /v1/chat` (FastAPI async).
2. **Auto-Router:** Analyzes prompt complexity and session context (`session_id`), routing to either the **Cheap Pool** (fast, low-cost) or **Strong Pool** (high-reasoning). Logs `route_reason` and `routing_latency_ms`.
3. **Multi-Provider Failover & Circuit Breaker:** Attempts primary provider for the designated pool (e.g., Groq, Gemini, Cerebras, Together, OpenAI).
   - Classifies errors into **Retryable** (500, 502, 503, 504, 429, timeout) vs **Non-Retryable** (400, 401, 403).
   - If 429/quota or 5xx occurs: retries with backoff -> trips Circuit Breaker (`CLOSED` -> `OPEN` -> `HALF-OPEN`) -> falls back to next available provider in the same tier pool.
4. **Session-Sticky Routing:** Multi-step agent loops reuse the established model tier for a given `session_id` to prevent formatting or capability mismatches mid-trace.
5. **LLMOps Logging (SQLite via aiosqlite):** Logs per-request telemetry: `session_id`, `model`, `provider`, `route_reason`, `routing_latency_ms`, `tokens_in`, `tokens_out`, `total_cost_usd`, `circuit_state`, `success`.
6. **Agent & Evals (Personal CA Exam):** 30–40 tasks spanning 4 task buckets. Scores agent behavior across **Answer Correctness** (regex/math + LLM rubric), **Tool Selection**, and **Step Efficiency**.

---

## 2. Multi-Provider Pool Strategy

Multi-provider free tier rotation ensures zero downtime even when single provider rate limits (429) hit:

| Pool Tier | Primary Provider | Fallback Provider 1 | Fallback Provider 2 | Model Examples |
|---|---|---|---|---|
| **Cheap / Fast** | Groq Free Tier | Cerebras / Gemini Flash | Together / Mistral Small | `llama-3.1-8b-instant`, `gemini-2.5-flash`, `mistral-7b` |
| **Strong / Reasoning** | Groq 70B | Gemini Pro / OpenAI | DeepSeek / Together 70B | `llama-3.3-70b-versatile`, `gemini-2.5-pro`, `gpt-4o` |

---

## 3. Eval Domain: Personal Chartered Accountant (CA)

The eval benchmark tests financial, tax, and wealth planning intelligence across 4 task buckets:

| Task Bucket | Description | Example Question | Target Route | Scoring Method |
|---|---|---|---|---|
| **1. Easy Direct** | Simple tax slab math & salary deductions | "Calculate tax for ₹12L under Old vs New regime with ₹1.5L 80C." | Cheap Pool | Deterministic (Regex / Exact Match) |
| **2. Knowledge Lookup** | Section-specific tax rules & exemptions | "What are the eligibility rules and limits for Section 44ADA for freelancers?" | Cheap / Strong | Hybrid (Regex + Key Facts Match) |
| **3. Multi-Tool Calc** | Loan vs SIP net return optimization | "Buy ₹2.5L bike via 12% loan vs drawing SIP returning 15%. Net outcome?" | Strong Pool | Deterministic Math + Tool Call Verification |
| **4. Tricky / Ambiguous** | HUF creation, vehicle depreciation, tax avoidance | "How can a ₹25L freelance dev legally minimize tax under 5% using HUF & 80EEB?" | Strong Pool | LLM Judge with Strict Rubric |

---

## 4. Build Plan (5 Phases)

### Phase 1: Core Gateway & Telemetry (FastAPI + SQLite + Mock Provider)
- `POST /v1/chat` endpoint handling standard JSON payloads.
- Provider abstraction layer (`BaseProvider`, `MockProvider`, `OpenAICompatibleProvider`).
- Async SQLite database logging (`aiosqlite`) with schema for tokens, latency, cost, and routing overhead.
- Token counting from payload usage + `tiktoken` fallback.
- Pricing configuration matrix (`config/pricing.py`).
- **Deliverable:** Fully tested offline gateway with 100% mock coverage (`pytest`).

### Phase 2: Reliability, Circuit Breaker & Multi-Provider Failover
- Error classification logic: Retryable vs Non-Retryable.
- Exponential backoff retry engine for 429s / timeouts.
- Circuit Breaker State Machine (`CLOSED`, `OPEN`, `HALF-OPEN`) per provider.
- Dynamic fallback chain between multi-provider free tiers.
- In-memory response caching (normalized prompt hashing).
- **Deliverable:** Gateway that survives provider downtime & 429 quota exhaustion seamlessly.

### Phase 3: Auto-Router & Session-Sticky Tracing
- Heuristic + Rule-based decision engine `route(prompt, session_id) -> (pool, provider, model, reason)`.
- Complexity heuristics: prompt length, financial/code keywords, multi-step flag.
- Session-sticky routing context storage.
- Telemetry: `routing_latency_ms` tracking (<2ms overhead goal).
- **Deliverable:** Observable, session-aware auto-router with low-latency execution.

### Phase 4: Personal CA Agent & Evaluation Harness
- Personal CA Agent with 3 custom tools:
  1. `tax_calculator` (Regime math)
  2. `sip_emi_calculator` (Investment & EMI comparison)
  3. `tax_code_lookup` (Section retrieval)
- 30-task benchmark dataset (`evals/tasks.json`) categorized into 4 taxonomy buckets.
- Eval engine scoring **Answer**, **Tool Selection**, and **Step Efficiency**.
- Strict LLM judge prompt for qualitative rubrics.
- **Deliverable:** Automated eval test suite outputting detailed CSV/JSON reports.

### Phase 5: 3-Policy Benchmark & Portfolio Deliverable
- Run 30-task CA exam across 3 execution policies:
  1. `always-cheap`
  2. `always-strong`
  3. `auto-router`
- Generate comparison telemetry: Pass Rate %, Total Cost ($), Avg Latency (s).
- Write comprehensive `README.md` with system architecture diagrams and proof of cost reduction vs quality retention.

---

## 5. Resume Headline Target

> Developed a self-healing LLM gateway with session-sticky auto-routing, circuit breaker failover, and a multi-provider free-tier pool; auto-routing reduced LLM cost by **X%** while maintaining agent eval pass rates within **Y points** of `always-strong` models across a 30-task Personal CA financial benchmark.
