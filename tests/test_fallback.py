import pytest
from unittest.mock import AsyncMock, patch
from app.providers import MockProvider
from app.fallback import call_with_fallback

@pytest.mark.asyncio
async def test_fallback_first_provider_succeeds():
    p1 = MockProvider(name="p1", should_fail=False)
    result = await call_with_fallback([p1], [])
    assert result["provider"] == "p1"

@pytest.mark.asyncio
async def test_fallback_fails_to_second():
    p1 = MockProvider(name="p1", should_fail=True, fail_code=500)
    p2 = MockProvider(name="p2", should_fail=False)
    result = await call_with_fallback([p1, p2], [])
    assert result["provider"] == "p2"

@pytest.mark.asyncio
async def test_all_providers_fail():
    p1 = MockProvider(name="p1", should_fail=True, fail_code=500)
    p2 = MockProvider(name="p2", should_fail=True, fail_code=503)
    import asyncio
    with pytest.raises(RuntimeError):
        await call_with_fallback([p1, p2], [], max_retries=1)
