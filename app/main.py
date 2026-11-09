import time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.models import ChatRequest, ChatResponse
from app.router import route, SESSION_CACHE
from app.provider_factory import get_cheap_pool, get_strong_pool
from app.fallback import call_with_fallback
from app.pricing import get_price
from app.db import init_db, log_request
from app.circuit_breaker import CircuitBreaker

app = FastAPI()
init_db()

# Initialize pools at module load (not during startup, for test client)
cheap_pool = get_cheap_pool()
strong_pool = get_strong_pool()

@app.post("/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    start = time.perf_counter()
    SESSION_CACHE.clear()

    route_info = route(req.prompt, req.tools, req.session_id)
    pool = route_info["pool"]
    reason = route_info["reason"]
    routing_latency = route_info["routing_latency_ms"]

    providers = strong_pool if pool == "strong" else cheap_pool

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
