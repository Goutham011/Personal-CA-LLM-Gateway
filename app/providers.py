"""Provider implementations with connection pooling and proper error handling."""
import asyncio
from abc import ABC, abstractmethod
import httpx
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Dict, List, Optional

from app.circuit_breaker import CircuitBreaker
from app.errors import NonRetryableError, RetryableError

# Shared client pool to avoid per-request overhead
_provider_clients: dict[str, httpx.AsyncClient] = {}


def _get_client(base_url: str) -> httpx.AsyncClient:
    """Get or create shared HTTP client for provider."""
    if base_url not in _provider_clients:
        _provider_clients[base_url] = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(30.0, connect=10.0),
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )
    return _provider_clients[base_url]


async def _close_clients():
    """Close all provider clients on shutdown."""
    for client in _provider_clients.values():
        await client.aclose()
    _provider_clients.clear()


class BaseProvider(ABC):
    """Base class for LLM providers."""

    def __init__(self, name: str, default_model: str, pricing: dict[str, float] | None = None):
        self.name = name
        self.default_model = default_model
        self.circuit_breaker = CircuitBreaker()
        self._pricing = pricing or {default_model: 0.001}

    @abstractmethod
    async def generate(self, messages: list[dict], model: str | None = None) -> dict:
        pass

    def cost(self, input_tokens: int, output_tokens: int, model: str | None = None) -> float:
        """Calculate cost based on token usage and pricing table."""
        model_name = model or self.default_model
        rate = self._pricing.get(model_name, 0.001)
        total_tokens = input_tokens + output_tokens
        return (total_tokens / 1000.0) * rate


class MockProvider(BaseProvider):
    """Mock provider for testing without real API calls."""

    def __init__(
        self,
        name: str = "mock",
        default_model: str = "mock-model",
        should_fail: bool = False,
        fail_code: int = 500,
    ):
        super().__init__(name, default_model, {name: 0.0, default_model: 0.0})
        self.should_fail = should_fail
        self.fail_code = fail_code
        self.call_count = 0

    async def generate(self, messages: list[dict], model: str | None = None) -> dict:
        self.call_count += 1

        if not await self.circuit_breaker.allow_request():
            raise RetryableError(f"Circuit breaker OPEN for {self.name}")

        if self.should_fail:
            await asyncio.sleep(0.01)  # Simulate network delay
            await self.circuit_breaker.record_failure()
            error_class = NonRetryableError if self.fail_code in (400, 401, 403) else RetryableError
            raise error_class(f"HTTP {self.fail_code}: Simulated error from {self.name}")

        await asyncio.sleep(0.01)  # Simulate latency
        await self.circuit_breaker.record_success()

        return {
            "choices": [{"message": {"content": f"Mock response from {self.name}"}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 6},
            "model": model or self.default_model,
            "provider": self.name,
        }


class OpenAICompatibleProvider(BaseProvider):
    """Provider using OpenAI-compatible API format."""

    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        default_model: str,
        pricing: dict[str, float] | None = None,
        header_type: str = "bearer",  # "bearer" or "x-api-key"
    ):
        super().__init__(name, default_model, pricing)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.header_type = header_type

    async def generate(self, messages: list[dict], model: str | None = None) -> dict:
        if not await self.circuit_breaker.allow_request():
            raise RetryableError(f"Circuit breaker OPEN for {self.name}")

        selected_model = model or self.default_model
        client = _get_client(self.base_url)

        if self.header_type == "x-api-key":
            headers = {
                "x-api-key": self.api_key,
                "Content-Type": "application/json",
            }
        else:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
        payload = {"model": selected_model, "messages": messages}

        try:
            response = await client.post("/chat/completions", headers=headers, json=payload)
        except httpx.RequestError as exc:
            await self.circuit_breaker.record_failure()
            raise RetryableError(f"Network error from {self.name}: {exc}")

        if response.status_code == 200:
            await self.circuit_breaker.record_success()
            data = response.json()
            data["provider"] = self.name
            return data

        await self.circuit_breaker.record_failure()

        # Classify by status code
        if response.status_code in (400, 401, 403, 404):
            raise NonRetryableError(
                f"HTTP {response.status_code} from {self.name}: {response.text[:200]}"
            )
        elif response.status_code == 429:
            # Parse retry-after header if present
            retry_after = response.headers.get("retry-after", "1")
            raise RetryableError(
                f"Rate limited ({response.status_code}) from {self.name}. "
                f"Retry after {retry_after}s"
            )
        else:
            raise RetryableError(
                f"HTTP {response.status_code} from {self.name}: {response.text[:200]}"
            )