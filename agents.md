# Agent Architecture: Personal CA Assistant & Evaluation Harness

## Agent Ecosystem Overview

```
┌──────────────────────────────────┐
│   Client or Eval Orchestrator    │
│  (asks questions, runs exams)    │
└─────────────┬────────────────────┘
              │
              ▼
┌──────────────────────────────────┐
│   Personal CA Agent (Eval)       │
│   Runs the 30-task benchmark     │
│   Uses 3 knowledge tools         │
└─────────────┬────────────────────┘
              │
              ▼
┌──────────────────────────────────┐
│   Gateway (LLM Service)          │
│   Handles: routing, billing,      │
│   circuit breaker, logging        │
└─────────────┬────────────────────┘
              │
              ▼
┌──────────────────────────────────┐
│   Provider Pool                  │
│   (Groq, Cerebras, Gemini, ...)  │
│   Cheap & Strong Tiers          │
└──────────────────────────────────┘
```

---

## 1. Agent Roles Defined

### Role A: Router Agent (Rule Engine, Not LLM)

**Purpose:** Fast, deterministic decision making before any provider call.

**Input:** `{prompt: str, tools: list[str], session_id: str | None}`

**Output:** `{pool: "cheap":"strong", reason: str, routing_latency_ms: float}`

**Implementation:**
```python
# app/router.py
COMPLEX_KEYWORDS = {"wealth", "plan", "strategy", "depreciation", 
                    "section", "HUF", "80EEB", "44ADA", "loan", "EMI"}
MULTI_TOOL_INDICATORS = {"compare", "versus", "vs", "between", "alternative"}

def route(prompt: str, tools: list, session_id: str | None) -> dict:
    start = time.perf_counter()
    if session_id and session_id in SESSION_CACHE:
        route = SESSION_CACHE[session_id]
        return {**route, "routing_latency_ms": (time.perf_counter() - start) * 1000}

    has_code = "```" in prompt
    has_complex_keyword = any(kw in prompt.lower() for kw in COMPLEX_KEYWORDS)
    has_multi_tool = any(kw in prompt.lower() for kw in MULTI_TOOL_INDICATORS)
    
    if has_code or has_complex_keyword or has_multi_tool:
        pool, reason = "strong", "keyword:complex"
    else:
        pool, reason = "cheap", "simple_math_or_lookup"
    
    result = {"pool": pool, "reason": reason, "routing_latency_ms": (time.perf_counter() - start) * 1000}
    SESSION_CACHE[session_id] = result if session_id else None
    return result
```

**Telemetry:** `route_reason` and `routing_latency_ms` logged per request.

---

### Role B: Gateway Agent (Orchestrator)

**Purpose:** Abstract away provider failures and enforce session logic.

**Flow:**
1. Receive request from Personal CA Agent.
2. Invoke Router Agent → get pool, reason, cost estimate.
3. **Session-Sticky Lookup:** Check if session already assigned a model; if yes, reuse (prevents mid-trace model changes).
4. **Circuit State Check:** If provider is `OPEN`, skip directly to fallback.
5. Attempt provider call in order (primary → retry → fallback).
6. On non-retryable error (400, 401, 403): fail fast, no retry.
7. On retryable error (429, 5xx, timeout): exponential backoff (1s, 2s, 4s).
8. Log complete telemetry to SQLite.
9. Return response to Personal CA Agent.

---

### Role C: Personal CA Agent (Eval Subject)

**Purpose:** Simulated user who asks financial/tax questions and uses tools to reason.

**Loop:**
```
for task in EVAL_TASK_SET:
    step_count = 0
    plan = llm_plan(prompt)
    while plan_needs_more_information or plan_has_tool_calls:
        tool_calls = extract_tool_calls(plan)
        tool_results = []
        for call in tool_calls:
            result = gateway.chat(prompt=call, tools=[])
            tool_results.append(result)
        plan = llm_reason(tool_results + context)
        step_count += 1
    final_answer = llm_finalize(plan)
    submit_answer(task_id, final_answer, step_count)
```

**Tools (3):**
| Tool | Function Signature | Use Case |
|---|---|---|
| `tax_calculator` | `(income: int, regime: str, deductions: dict) -> dict` | Compute tax liabilities |
| `sip_emi_calculator` | `(principal: int, rate: float, tenure_months: int, sip_return: float) -> dict` | Compare EMI vs SIP |
| `tax_code_lookup` | `(section: int | str) -> dict` | Retrieve official tax section text |

---

### Role D: Evaluation Scoring Agent

**Purpose:** Score the Personal CA Agent across 4 dimensions.

---

## 2. 30-Task Benchmark Taxonomy

| Bucket | Count | Task Characteristics | Scoring Method | Target Route |
|---|---|---|---|---|
| **Easy Direct** | 8 | Straightforward tax math, deductions | Deterministic (exact match / regex) | Cheap Pool |
| **Knowledge Lookup** | 8 | Tax section queries, rule descriptions | Hybrid (regex + key-fact match) | Cheap / Strong |
| **Multi-Tool Calculation** | 10 | Loan vs SIP comparison, tax planning with multiple steps | Deterministic (math check) + tool call verification | Strong Pool |
| **Tricky / Ambiguous** | 4 | Complex wealth strategies, HUF setup, vehicle depreciation tricks | LLM Judge with strict rubric | Strong Pool |

---

## 3. Scoring Dimensions

### Dimension 1: Answer Correctness

- **Easy / Multi-Tool:** Exact numeric match (±1% tolerance for currency).
- **Knowledge Lookup:** Regex pattern match on required facts (e.g., "Section 80EEB allows ₹1.5L depreciation deduction for EVs").
- **Tricky:** LLM judge with prompt:
  > "Compare the candidate answer to the reference answer. Score 0–1. Be strict about missed tax sections and incorrect legality claims. Do NOT give points for verbosity or confidence."

### Dimension 2: Tool Selection

| Metric | Calculation |
|---|---|
| Tool Recall | `len(tools_used_correctly) / len(expected_tools)` |
| Tool Precision | `len(tools_used_correctly) / len(tools_called)` |
| Final Tool F1 Score | Harmonic mean of Recall & Precision |

- Tool calls recorded in SQLite (via `tool_calls` JSON field in `response_json`).

### Dimension 3: Step Efficiency

```python
efficiency = max(0, 1 - (actual_steps - optimal_steps) / optimal_steps)
```

If optimal plan is 3 steps and agent takes 5, efficiency = 0.33.

### Dimension 4: Cost Effectiveness (PostHoc Analysis)

```
policy_cost = sum(logs.total_cost_usd)
policy_pass_rate = sum(answer_score > 0.7) / total_tasks
```

Generate scatter plot: Cost ($) vs Pass Rate (%) across 3 policies.

---

## 4. Task File Format (evals/tasks.json)

```json
[
  {
    "task_id": "ca-001",
    "bucket": "Easy Direct",
    "prompt": "Calculate tax for ₹14L salary under New Regime with ₹1.5L 80C and ₹12k 80D deductions.",
    "expected_answer": {"tax_inr": 98400, "regime_comparison": {"new": 98400, "old": 113400}},
    "expected_tools": [],
    "optimal_steps": 1
  },
  {
    "task_id": "ca-012",
    "bucket": "Multi-Tool Calculation",
    "prompt": "Bike ₹2.5L, 12% loan 3yrs. Compare net cost after 5 yr with no loan vs taking loan and investing 50% EMI in SIP @7.5% p.a.",
    "expected_tools": ["sip_emi_calculator"],
    "optimal_steps": 2,
    "reference_answer_note": "Calculate EMI, SIP corpus after 5 yr, net outflow with vs without loan."
  }
]
```

---

## 5. Running the Evaluation

```bash
# Run Personal CA Agent against all 30 tasks using a given policy
python -m evals.run --policy always-strong
python -m evals.run --policy always-cheap
python -m evs.run --policy router

# Aggregate results into CSV report
python -m evals.report --output results.csv
# Output columns: policy, task_id, answer_score, tool_score, step_efficiency, total_cost_usd, route_reason, success
```

The report enables the final **cost vs pass-rate comparison chart** for your portfolio README.

---

## 6. Code Quality & Engineering Standards

These standards govern all code written in this project. They apply to every file, every function, every comment.

### 6.1 Dead Code Elimination
- Remove unused imports, unused variables, and unreferenced functions.
- Before deleting code, verify it is not referenced by tests, documentation, or other modules.
- Flag unused parameters with a comment if they are reserved for future use.

### 6.2 Duplication Reduction
- Extract shared logic into reusable helper functions or modules.
- Avoid copy-pasting retry logic, error classification, or pricing lookups.
- If the same logic appears in more than one place, refactor it into a single source of truth.

### 6.3 Minimal Abstractions
- Do not over-engineer abstractions.
- Prefer concrete, focused functions over generic base classes unless a clear interface contract is needed.
- If a class has only one method, consider a plain function instead.

### 6.4 Algorithmic Efficiency
- Use efficient data structures: sets for membership tests, dicts for lookups.
- Avoid nested loops where a single pass or hash lookup suffices.
- Cache expensive computations (e.g., token counts, pricing lookups).
- Measure before optimizing; do not micro-optimize without a measurable bottleneck.

### 6.5 Function Focus
- Each function should do one thing and do it well.
- Keep functions short; extract helper logic into separate functions.
- Avoid functions with more than 3-4 parameters; use data classes or dicts for grouped arguments.

### 6.6 Backward Compatibility
- Preserve existing public APIs and behaviors unless a breaking change is explicitly approved.
- When refactoring, update tests to match the new behavior.

### 6.7 Verification Before Deletion
- Do not delete code unless its redundancy or lack of use is verified.
- Use grep or static analysis to confirm no references exist.

### 6.8 Test After Changes
- Run relevant tests after every significant change.
- Add tests for new logic; do not rely on manual verification.
- Use pytest with mocked providers to keep tests fast and offline.

### 6.9 Readability Over Brevity
- Do not sacrifice readability for fewer lines of code.
- Use descriptive variable and function names.
- Add comments only where the intent is not obvious from the code itself.

### 6.10 Controlled Language (STE100)
- All comments, documentation, error messages, and natural-language text follow Simplified Technical English (STE100) rules.
- Use active voice, plain language, and consistent terminology.
- Avoid jargon, ambiguity, and hedged phrasing.
- Error messages must be actionable and specific.
