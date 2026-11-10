"""Tests for fallback chain with proper mocking."""
from app.providers import MockProvider
from app.fallback import call_with_fallback


def test_fallback_first_provider_succeeds():
    p1 = MockProvider(name="p1", should_fail=False)
    import asyncio
    result = asyncio.run(call_with_fallback([p1], []))
    assert result["provider"] == "p1"


def test_fallback_fails_to_second():
    p1 = MockProvider(name="p1", should_fail=True, fail_code=500)
    p2 = MockProvider(name="p2", should_fail=False)
    import asyncio
    result = asyncio.run(call_with_fallback([p1, p2], []))
    assert result["provider"] == "p2"


def test_all_providers_fail():
    p1 = MockProvider(name="p1", should_fail=True, fail_code=500)
    p2 = MockProvider(name="p2", should_fail=True, fail_code=503)
    import asyncio
    try:
        asyncio.run(call_with_fallback([p1, p2], [], max_retries=1))
        assert False, "Should have raised RuntimeError"
    except RuntimeError:
        pass
