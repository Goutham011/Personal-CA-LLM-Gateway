import asyncio
from typing import List, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.providers import BaseProvider

async def call_with_fallback(
    providers: List["BaseProvider"],
    messages: List[Dict],
    model: Optional[str] = None,
    max_retries: int = 3,
    backoff_base: float = 1.0,
) -> dict:
    errors = []
    for attempt in range(max_retries):
        for provider in providers:
            if not provider.circuit_breaker.allow_request():
                continue
            try:
                return await provider.generate(messages, model)
            except Exception as exc:
                errors.append((provider.name, str(exc)))
    raise RuntimeError(f"All providers failed: {errors}")
