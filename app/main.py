"""FastAPI gateway with telemetry, metrics, and graceful error handling."""
import time
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from app.models import ChatRequest, ChatResponse
from app.router import route, clear_sessions, get_session_count
from app.provider_factory import get_cheap_pool, get_strong_pool
from app.fallback import call_with_fallback
from app.pricing import get_price
from app.db import init_db, log_request, get_logs
from app.metrics import (
    requests_total, latency_seconds, cost_usd_total,
    circuit_breaker_state, cache_hits, cache_misses,
    routing_latency_seconds
)

app = FastAPI(title="Personal CA LLM Gateway")

# Initialize provider pools
cheap_pool = get_cheap_pool()
strong_pool = get_strong_pool()


@app.on_event("startup")
async def startup():
    """Initialize database on startup."""
    await init_db()


@app.on_event("shutdown")
async def shutdown():
    """Cleanup resources on shutdown."""
    from app.providers import _close_clients
    await _close_clients()


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "ca-gateway",
        "sessions_active": get_session_count(),
        "providers_cheap": len(cheap_pool),
        "providers_strong": len(strong_pool),
    }


@app.get("/metrics")
async def metrics():
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/v1/router/debug")
async def router_debug():
    """Expose recent routing decisions for inspection."""
    return {
        "active_sessions": get_session_count(),
        "session_cache_size": len([s for s in __import__('app.router', fromlist=['_SESSION_CACHE'])._SESSION_CACHE.values() if not s.is_expired()]),
        "message": "Session cache contains active routing decisions with TTL"
    }


@app.get("/v1/circuit-breakers")
async def get_circuit_breakers():
    """Return current circuit breaker state for all providers."""
    state = {"providers": {}, "summary": {"total": 0, "closed": 0, "open": 0, "half_open": 0}}

    for p in cheap_pool + strong_pool:
        cb_state = p.circuit_breaker.get_state()
        state["providers"][p.name] = cb_state
        state["summary"]["total"] += 1
        state["summary"][cb_state["state"]] = state["summary"].get(cb_state["state"], 0) + 1

    return state


@app.get("/v1/logs")
async def list_logs(limit: int = 50, offset: int = 0):
    """Retrieve recent telemetry logs."""
    logs = await get_logs(limit=limit, offset=offset)
    return {
        "count": len(logs),
        "limit": limit,
        "offset": offset,
        "logs": logs,
    }


@app.post("/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Main chat endpoint with full telemetry."""
    # Clear expired sessions periodically
    clear_sessions(except_session=req.session_id)

    start = time.perf_counter()

    # Route decision
    route_info = await route(req.prompt, req.tools, req.session_id)
    pool = route_info["pool"]
    reason = route_info["reason"]
    routing_latency = route_info["routing_latency_ms"]

    # Select providers based on pool
    providers = strong_pool if pool == "strong" else cheap_pool

    # Record routing metrics
    routing_latency_seconds.labels(pool=pool).observe(routing_latency / 1000.0)

    # Call providers with fallback
    gen_start = time.perf_counter()
    gen_result = None
    gen_latency = 0.0
    success = False
    error_type = None

    try:
        resp = await call_with_fallback(
            providers,
            [{"role": "user", "content": req.prompt}],
        )
        gen_result = resp
        success = True
    except Exception as e:
        error_type = type(e).__name__
        gen_result = None

    gen_latency = (time.perf_counter() - gen_start) * 1000
    total_latency = gen_latency + routing_latency

    # Build response
    if success and gen_result:
        tokens_in = gen_result["usage"]["prompt_tokens"]
        tokens_out = gen_result["usage"]["completion_tokens"]
        model_used = gen_result["model"]
        provider_name = gen_result["provider"]
        cost = get_price(provider_name, model_used) * (tokens_in + tokens_out) / 1000.0

        # Update metrics
        requests_total.labels(model=model_used, provider=provider_name, pool=pool, success="true").inc()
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
        requests_total.labels(model="error", provider="error", pool=pool, success="false").inc()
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

    # Log to database (fire-and-forget to avoid blocking)
    asyncio.create_task(log_request({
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
    }))

    return response_obj
