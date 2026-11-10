"""Structured error classes for gateway operations."""


class GatewayError(Exception):
    """Base exception for all gateway errors."""


class RetryableError(GatewayError):
    """
    Error that can be retried (transient failure).

    Examples: rate limits (429), server errors (5xx), timeouts, network failures.
    """


class NonRetryableError(GatewayError):
    """
    Error that cannot be fixed by retrying (permanent failure).

    Examples: invalid input (400), auth failures (401/403), malformed requests.
    """


class ProviderUnavailableError(GatewayError):
    """All providers in pool are unavailable."""


class RouterError(GatewayError):
    """Routing decision failed."""
