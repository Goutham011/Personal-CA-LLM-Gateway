"""Auto-router with session stickiness and prompt validation."""
import re
import threading
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Dict, List, Optional, Tuple

# Keyword sets for classification (all lowercase for matching)
COMPLEX_KEYWORDS = {
    "wealth", "plan", "strategy", "depreciation", "section",
    "huf", "80eet", "44ada", "loan", "emi", "tax planning",
    "avoidance", "capital gains", "ltcg", "stcg", "deduction",
    "exemption", "presumptive", "advance tax", "tds", "gst",
    "input credit"
}

MULTI_TOOL_INDICATORS = {"compare", "versus", "vs", "between", "alternative"}

CODE_PATTERNS = [
    r"\`\`\`",           # Code blocks
    r"\b(function|const|let|var|class|import)\b",  # JS/TS keywords
    r"\b(def |return |print\()",  # Python patterns
]

SESSION_TTL_SECONDS = 3600  # 1 hour session expiry


class SessionEntry:
    """Tracks a session's routing decision with TTL."""

    def __init__(self, pool: str, reason: str):
        self.pool = pool
        self.reason = reason
        self.created_at = time.time()

    def is_expired(self) -> bool:
        return time.time() - self.created_at > SESSION_TTL_SECONDS


# In-memory session store with thread-safe locking
_SESSION_CACHE: dict[str, SessionEntry] = {}
_CACHE_LOCK = threading.Lock()


def route(prompt: str, tools: list, session_id: str | None = None) -> dict:
    """
    Determine which model tier should handle this request.

    Returns dict with:
        pool: 'cheap' or 'strong'
        reason: Human-readable explanation
        routing_latency_ms: Time spent in router (<2ms target)
    """
    start = time.perf_counter()

    # Check session stickiness first
    if session_id:
        with _CACHE_LOCK:
            session = _SESSION_CACHE.get(session_id)
            if session and not session.is_expired():
                latency = (time.perf_counter() - start) * 1000
                return {
                    "pool": session.pool,
                    "reason": f"session-sticky:{session.reason}",
                    "routing_latency_ms": round(latency, 3),
                }

    # Classify prompt
    pool, reason = _classify_prompt(prompt, tools)

    latency = (time.perf_counter() - start) * 1000

    result = {
        "pool": pool,
        "reason": reason,
        "routing_latency_ms": round(latency, 3),
    }

    # Store session if provided
    if session_id:
        with _CACHE_LOCK:
            _SESSION_CACHE[session_id] = SessionEntry(pool, reason)

    return result


def _classify_prompt(prompt: str, tools: list) -> tuple[str, str]:
    """Classify prompt complexity into cheap or strong tier."""
    reasons = []
    lower_prompt = prompt.lower()

    # Rule 1: Explicit tool requirement overrides everything
    if tools:
        reasons.append(f"tools-required:{len(tools)}")
        return "strong", ",".join(reasons)

    # Rule 2: Code presence -> strong
    for pattern in CODE_PATTERNS:
        if re.search(pattern, prompt):
            reasons.append("code-detected")
            break

    # Rule 3: Keyword matching
    complex_found = any(kw in lower_prompt for kw in COMPLEX_KEYWORDS)
    if complex_found:
        matched = [kw for kw in COMPLEX_KEYWORDS if kw in lower_prompt]
        reasons.append(f"keywords:{','.join(matched[:3])}")

    multi_tool = any(kw in lower_prompt for kw in MULTI_TOOL_INDICATORS)
    if multi_tool:
        reasons.append("multi-option-analysis")

    # Rule 4: Length-based heuristic (>500 chars often complex)
    if len(prompt) > 500:
        reasons.append(f"long-prompt:{len(prompt)}chars")

    # Decision
    if reasons:
        return "strong", ",".join(reasons)
    else:
        return "cheap", "simple-direct-question"


def clear_sessions(expire_only: bool = False):
    """Clear expired sessions and optionally all sessions."""
    with _CACHE_LOCK:
        to_remove = []
        for sid, entry in _SESSION_CACHE.items():
            if expire_only:
                if entry.is_expired():
                    to_remove.append(sid)
            else:
                to_remove.append(sid)

        for sid in to_remove:
            del _SESSION_CACHE[sid]

    return len(to_remove)


def get_session_count() -> int:
    """Get active session count."""
    with _CACHE_LOCK:
        return len([s for s in _SESSION_CACHE.values() if not s.is_expired()])
