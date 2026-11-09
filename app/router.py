import time
from typing import Dict, Optional

COMPLEX_KEYWORDS = {"wealth", "plan", "strategy", "depreciation", 
                    "section", "HUF", "80EEB", "44ADA", "loan", "EMI"}

MULTI_TOOL_INDICATORS = {"compare", "versus", "vs", "between", "alternative"}

SESSION_CACHE: Dict[str, Dict] = {}

def route(prompt: str, tools: list, session_id: Optional[str]) -> Dict:
    start = time.perf_counter()
    if session_id and session_id in SESSION_CACHE:
        route = SESSION_CACHE[session_id]
        route["routing_latency_ms"] = (time.perf_counter() - start) * 1000
        return route

    has_code = "```" in prompt
    has_complex = any(kw in prompt.lower() for kw in COMPLEX_KEYWORDS)
    has_multi = any(kw in prompt.lower() for kw in MULTI_TOOL_INDICATORS)

    if has_code or has_complex or has_multi:
        pool, reason = "strong", "keyword:complex"
    else:
        pool, reason = "cheap", "simple_math_or_lookup"

    latency = (time.perf_counter() - start) * 1000
    result = {"pool": pool, "reason": reason, "routing_latency_ms": latency}
    
    if session_id:
        SESSION_CACHE[session_id] = result
    
    return result
