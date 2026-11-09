import asyncio
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import httpx

from app.errors import RetryableError, NonRetryableError
from app.circuit_breaker import CircuitBreaker

def _default_pricing(provider_name: str) -> float:
    pricing_map = {
        "mock": 0.0,
        "mock-cheap": 0.0,
        "mock-strong": 0.0,
    }
    return pricing_map.get(provider_name, 0.001)

class BaseProvider(ABC):
    def __init__(self, name: str, default_model: str):
        self.name = name
        self.default_model = default_model
        self.circuit_breaker = CircuitBreaker()
        self._pricing = {name: 0.001}  # default

    @abstractmethod
    async def generate(self, messages: List[Dict], model: Optional[str] = None) -> Dict:
        pass

    def cost(self, input_tokens: int, output_tokens: int, model: Optional[str] = None) -> float:
        model_name = model or self.default_model
        return ((input_tokens + output_tokens) / 1000.0) * self._pricing.get(model_name, 0.001)

class MockProvider(BaseProvider):
    def __init__(self, name="mock", default_model="mock-model", should_fail=False, fail_code=500):
        super().__init__(name, default_model)
        self._pricing = {name: 0.0, default_model: 0.0}
        self.should_fail = should_fail
        self.fail_code = fail_code
        self.call_count = 0

    async def generate(self, messages: List[Dict], model: Optional[str] = None) -> Dict:
        self.call_count += 1
        if not self.circuit_breaker.allow_request():
            raise RetryableError(f"Circuit breaker is OPEN for provider {self.name}")

        if self.should_fail:
            self.circuit_breaker.record_failure()
            if self.fail_code in (400, 401, 403):
                raise NonRetryableError(f"HTTP {self.fail_code} Non-retryable error")
            else:
                raise RetryableError(f"HTTP {self.fail_code} Retryable error")

        self.circuit_breaker.record_success()
        return {
            "choices": [{"message": {"content": f"Mock response from {self.name} model {model or self.default_model}"}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 6},
            "model": model or self.default_model,
            "provider": self.name,
        }

class OpenAICompatibleProvider(BaseProvider):
    def __init__(self, name: str, base_url: str, api_key: str, default_model: str, pricing: Dict[str, float] = None):
        super().__init__(name, default_model)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._pricing = pricing or {}

    async def generate(self, messages: List[Dict], model: Optional[str] = None) -> Dict:
        if not self.circuit_breaker.allow_request():
            raise RetryableError(f"Circuit breaker is OPEN for provider {self.name}")

        selected_model = model or self.default_model
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": selected_model,
            "messages": messages,
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.post(url, headers=headers, json=payload)
            except httpx.RequestError as exc:
                self.circuit_breaker.record_failure()
                raise RetryableError(f"Network failure calling {self.name}: {exc}")

        if response.status_code == 200:
            self.circuit_breaker.record_success()
            data = response.json()
            data["provider"] = self.name
            return data

        self.circuit_breaker.record_failure()
        if response.status_code in (400, 401, 403):
            raise NonRetryableError(f"HTTP {response.status_code} from {self.name}: {response.text}")
        else:
            raise RetryableError(f"HTTP {response.status_code} from {self.name}: {response.text}")
