"""Multi-provider fallback with exponential backoff and proper error handling."""
import asyncio
from typing import TYPE_CHECKING, Dict, List, Optional

if TYPE_CHECKING:
    from app.providers import BaseProvider

# HTTP status codes that indicate retryable errors
RETRYABLE_CODES = {429, 500, 502, 503, 504}
NON_RETRYABLE_CODES = {400, 401, 403, 404}


async def call_with_fallback(
    providers: list["BaseProvider"],
    messages: list[Dict],
    model: str | None = None,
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
    provider_idx = 0

    while provider_idx < len(providers):
        provider = providers[provider_idx]

        # Skip providers with open circuit breaker
        if not await provider.circuit_breaker.allow_request():
            provider_idx += 1
            continue

        # Try this provider up to max_retries times
        try:
            for attempt in range(max_retries):
                try:
                    response = await provider.generate(messages, model)
                    return response
                except Exception as exc:
                    if attempt < max_retries - 1:
                        should_retry = _is_retryable(exc)
                        if should_retry:
                            wait_time = 2 ** attempt
                            await asyncio.sleep(wait_time)
                        else:
                            raise  # Non-retryable error
                    else:
                        raise  # Max retries reached
        except Exception as exc:
            last_error = (provider.name, str(exc))

        # Move to next provider
        provider_idx += 1

    raise RuntimeError(f"All {len(providers)} providers failed: {last_error}")


def _is_retryable(exception: Exception) -> bool:
    """Determine if exception indicates a retryable error."""
    error_msg = str(exception).lower()

    # Check for HTTP status code patterns
    for code in RETRYABLE_CODES:
        if f"http {code}" in error_msg or f"status {code}" in error_msg:
            return True

    # Check for known retryable error types
    from app.errors import NonRetryableError, RetryableError
    if isinstance(exception, RetryableError):
        return True
    if isinstance(exception, NonRetryableError):
        return False

    # Network errors are generally retryable
    return "network" in error_msg or "timeout" in error_msg or "connection" in error_msg