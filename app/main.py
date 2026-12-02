"""FastAPI gateway with telemetry, metrics, and graceful error handling."""
import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path

# Load environment variables before importing other modules
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, use system env vars

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from app.models import ChatRequest, ChatResponse
from app.router import route, clear_sessions, get_session_count
from app.provider_factory import get_cheap_pool, get_strong_pool
from app.fallback import call_with_fallback
from app.pricing import get_price
from app.db import init_db, log_request

# Path to the web UI HTML file
WEBUI_PATH = Path(__file__).parent.parent / "webui" / "index.html"

# Initialize provider pools at module load
cheap_pool = get_cheap_pool()
strong_pool = get_strong_pool()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup resources."""
    await init_db()
    yield


app = FastAPI(title="Personal CA LLM Gateway", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def webui():
    """Serve the web UI at root endpoint."""
    if WEBUI_PATH.exists():
        return WEBUI_PATH.read_text()
    return HTMLResponse(content="<h1>Web UI not found</h1>", status_code=404)


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "ca-gateway",
        "sessions_active": get_session_count(),
        "providers_cheap": len(cheap_pool),
        "providers_strong": len(strong_pool),
    }


@app.get("/v1/router/debug")
async def router_debug():
    """Expose recent routing decisions for inspection."""
    import app.router as router_module
    active_sessions = []
    for sid, entry in router_module._SESSION_CACHE.items():
        if not entry.is_expired():
            active_sessions.append({
                "session_id": sid,
                "pool": entry.pool,
                "reason": entry.reason,
            })
    
    return {
        "active_sessions": len(active_sessions),
        "recent_routes": active_sessions[-10:],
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
    try:
        from app.db import get_logs as _get_logs
        logs = await _get_logs(limit=limit, offset=offset)
        return {"count": len(logs), "limit": limit, "offset": offset, "logs": logs}
    except Exception as e:
        return {"error": str(e), "count": 0, "logs": []}


@app.post("/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Main chat endpoint with full telemetry."""
    # Clear expired sessions periodically
    cleared = await clear_sessions(expire_only=True)
    if cleared > 0:
        print(f"Cleared {cleared} expired sessions")
    
    # Route decision (synchronous)
    route_info = route(req.prompt, req.tools, req.session_id)
    pool = route_info["pool"]
    reason = route_info["reason"]
    routing_latency = route_info["routing_latency_ms"]
    
    # Select providers based on pool
    providers = strong_pool if pool == "strong" else cheap_pool
    
    # Call providers with fallback
    gen_start = time.perf_counter()
    gen_result = None
    gen_latency = 0.0
    success = False
    error_type = None
    provider_name = "error"
    model_used = "error"
    
    try:
        resp = await call_with_fallback(
            providers,
            [{"role": "user", "content": req.prompt}],
        )
        gen_result = resp
        success = True
        provider_name = resp["provider"]
        model_used = resp["model"]
    except Exception as e:
        error_type = type(e).__name__
        gen_result = None
    
    gen_latency = (time.perf_counter() - gen_start) * 1000
    total_latency = gen_latency + routing_latency
    
    # Calculate tokens and cost
    if success and gen_result:
        # Handle various token usages from different providers
        usage = gen_result.get("usage", {})
        tokens_in = usage.get("prompt_tokens", usage.get("total_tokens", 0) - usage.get("completion_tokens", 0))
        tokens_out = usage.get("completion_tokens", 0)
        cost = get_price(provider_name, model_used) * (tokens_in + tokens_out) / 1000.0
    else:
        tokens_in = 0
        tokens_out = 0
        cost = 0.0
    
    # Build response
    response_obj = ChatResponse(
        answer=gen_result["choices"][0]["message"]["content"] if success else "",
        model_used=model_used,
        provider=provider_name,
        pool=pool,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        latency_ms=total_latency,
        cost_usd=cost,
        route_reason=reason,
        cached=False,
        success=success,
    )
    
    # Log to database (fire-and-forget to avoid blocking response)
    asyncio.create_task(log_request({
        "session_id": req.session_id,
        "prompt": req.prompt,
        "model": model_used,
        "provider": provider_name,
        "pool": pool,
        "route_reason": reason,
        "routing_latency_ms": routing_latency,
        "provider_call_latency_ms": gen_latency,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "total_cost_usd": cost,
        "circuit_state_before": "N/A",
        "circuit_state_after": "N/A",
        "success": success,
        "cached": False,
        "error_type": error_type,
        "response_json": str(gen_result)[:500] if gen_result else None,
    }))
    
    return response_obj
