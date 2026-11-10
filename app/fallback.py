"""Multi-provider fallback with exponential backoff and proper error handling."""
import asyncio
from typing import List, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.providers import BaseProvider

# HTTP status codes that indicate retryable errors
RETRYABLE_CODES = {429, 500, 502, 503, 504}
NON_RETRYABLE_CODES = {400, 401, 403}


async def call_with_fallback(
    providers: List["BaseProvider"],
    messages: List[Dict],
    model: Optional[str] = None,
    max_retries: int = 3,
) -> dict:
    """
    Try providers in order with exponential backoff on failure.

    Args:
        providers: Ordered list of providers to try (primary first)
        messages: Chat completion messages
        model: Optional model override
        max_retries: Max retries per provider before moving to next

    Returns:
        Provider response dict

    Raises:
        RuntimeError: If all providers exhausted after all retries
    """
    last_error = None

    for attempt in range(max_retries):
        for provider in providers:
            # Skip providers with open circuit breaker
            if not provider.circuit_breaker.allow_request():
                continue

            try:
                response = await provider.generate(messages, model)
                return response
            except Exception as exc:
                last_error = (provider.name, str(exc))

                # Check if error is retryable
                should_retry = _is_retryable(exc)

                if should_retry and attempt < max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s...
                    wait_time = 2 ** attempt
                    await asyncio.sleep(wait_time)
                # Else: move to next provider or exit loop
                break  # Exit inner loop to try next provider

    raise RuntimeError(f"All {len(providers)} providers failed: {last_error}")


def _is_retryable(exception: Exception) -> bool:
    """Determine if exception indicates a retryable error."""
    error_msg = str(exception).lower()

    # Check for HTTP status code patterns
    for code in RETRYABLE_CODES:
        if f"http {code}" in error_msg or f"status {code}" in error_msg:
            return True

    # Check for known retryable error types
    from app.errors import RetryableError, NonRetryableError
    if isinstance(exception, RetryableError):
        return True
    if isinstance(exception, NonRetryableError):
        return False

    # Network errors are generally retryable
    if "network" in error_msg or "timeout" in error_msg or "connection" in error_msg:
        return True

    # Default to non-retryable for unknown errors
    return False
