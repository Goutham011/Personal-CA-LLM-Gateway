import os
import time
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from app.models import ChatRequest, ChatResponse
from app.router import route, SESSION_CACHE
from app.provider_factory import get_cheap_pool, get_strong_pool
from app.fallback import call_with_fallback
from app.pricing import get_price
from app.db import init_db, log_request
from app.metrics import (
    requests_total, latency_seconds, cost_usd_total,
    circuit_breaker_state, cache_hits, cache_misses,
    routing_latency_seconds
)

app = FastAPI(title="Personal CA LLM Gateway")
init_db()

# Initialize provider pools at module load
cheap_pool = get_cheap_pool()
strong_pool = get_strong_pool()

# Update circuit breaker metrics on startup
for p in cheap_pool + strong_pool:
    state_map = {"closed": 0, "half_open": 1, "open": 2}
    circuit_breaker_state.labels(provider=p.name).set(
        state_map.get(p.circuit_breaker.state.value, 0)
    )

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ca-gateway"}

@app.get("/metrics")
async def metrics():
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/v1/circuit-breakers")
async def get_circuit_breakers():
    state = {"providers": {}}
    for p in cheap_pool + strong_pool:
        state["providers"][p.name] = {
            "state": p.circuit_breaker.state.value,
            "failures": p.circuit_breaker.failures,
            "allow_request": p.circuit_breaker.allow_request(),
        }
    return state

@app.post("/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    start = time.perf_counter()
    SESSION_CACHE.clear()

    route_info = route(req.prompt, req.tools, req.session_id)
    pool = route_info["pool"]
    reason = route_info["reason"]
    routing_latency = route_info["routing_latency_ms"]

    providers = strong_pool if pool == "strong" else cheap_pool
    primary = providers[0]

    # Record routing latency
    routing_latency_seconds.labels(pool=pool).observe(routing_latency / 1000.0)

    gen_start = time.perf_counter()
    gen_result = None
    gen_latency = 0.0
    success = False
    error_type = None

    try:
        resp = await call_with_fallback(providers, [{"role": "user", "content": req.prompt}])
        gen_result = resp
        success = True
    except Exception as e:
        error_type = type(e).__name__
        gen_result = None

    gen_latency = (time.perf_counter() - gen_start) * 1000
    total_latency = gen_latency + routing_latency

    if success and gen_result:
        tokens_in = gen_result["usage"]["prompt_tokens"]
        tokens_out = gen_result["usage"]["completion_tokens"]
        model_used = gen_result["model"]
        provider_name = gen_result["provider"]
        cost = get_price(provider_name, model_used) * (tokens_in + tokens_out) / 1000.0

        # Record metrics
        requests_total.labels(
            model=model_used, provider=provider_name, pool=pool, success="true"
        ).inc()
        latency_seconds.labels(model=model_used, pool=pool).observe(total_latency / 1000.0)
        cost_usd_total.labels(pool=pool).inc(cost)

        response_obj = ChatResponse(
            answer=gen_result["choices"][0]["message"]["content"],
            model_used=model_used,
            provider=provider_name,
            pool=pool,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=total_latency,
            cost_usd=cost,
            route_reason=reason,
            cached=False,
            success=True,
        )
    else:
        requests_total.labels(
            model="error", provider="error", pool=pool, success="false"
        ).inc()
        latency_seconds.labels(model="error", pool=pool).observe(total_latency / 1000.0)

        response_obj = ChatResponse(
            answer="",
            model_used="error",
            provider="error",
            pool=pool,
            tokens_in=0,
            tokens_out=0,
            latency_ms=total_latency,
            cost_usd=0.0,
            route_reason=f"{reason}, error={error_type}",
            cached=False,
            success=False,
        )

    log_request({
        "session_id": req.session_id,
        "prompt": req.prompt,
        "model": response_obj.model_used,
        "provider": response_obj.provider,
        "pool": pool,
        "route_reason": reason,
        "routing_latency_ms": routing_latency,
        "provider_call_latency_ms": gen_latency,
        "tokens_in": response_obj.tokens_in,
        "tokens_out": response_obj.tokens_out,
        "total_cost_usd": response_obj.cost_usd,
        "circuit_state_before": "N/A",
        "circuit_state_after": "N/A",
        "success": success,
        "cached": False,
        "error_type": error_type,
        "response_json": str(gen_result)[:500] if gen_result else None,
    })

    return response_obj
