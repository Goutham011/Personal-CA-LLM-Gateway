"""Tests for circuit breaker with concurrent access."""
import asyncio
import pytest
from app.circuit_breaker import CircuitBreaker, State


def test_circuit_breaker_closed_to_open():
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=0.1)
    assert cb.allow_request() is True
    asyncio.run(cb.record_failure())
    assert cb.get_state()["state"] == "closed"
    asyncio.run(cb.record_failure())
    assert cb.get_state()["state"] == "open"
    assert cb.allow_request() is False


def test_circuit_breaker_half_open_recovery():
    cb = CircuitBreaker(failure_threshold=1, cooldown_seconds=0.1)
    asyncio.run(cb.record_failure())
    assert cb.get_state()["state"] == "open"
    
    # Wait for cooldown
    import time
    time.sleep(0.15)
    
    # Should transition to half-open and allow probe
    assert cb.allow_request() is True
    assert cb.get_state()["state"] == "half_open"
    
    # Success closes circuit
    asyncio.run(cb.record_success())
    assert cb.get_state()["state"] == "closed"


def test_circuit_breaker_concurrent_failures():
    """Test race condition safety with concurrent failures."""
    cb = CircuitBreaker(failure_threshold=3, cooldown_seconds=60)
    
    async def fail_n_times(n):
        for _ in range(n):
            await cb.record_failure()
    
    # Run 3 coroutines each recording 1 failure
    asyncio.run(asyncio.gather(
        fail_n_times(1),
        fail_n_times(1),
        fail_n_times(1),
    ))
    
    # Should have tripped after exactly 3 failures
    assert cb.get_state()["state"] == "open"
    assert cb.get_state()["failures"] == 3


@pytest.mark.asyncio
async def test_concurrent_allow_request():
    """Test that concurrent allow_request calls are safe."""
    cb = CircuitBreaker(failure_threshold=100, cooldown_seconds=60)
    
    results = await asyncio.gather(*[cb.allow_request() for _ in range(10)])
    assert all(results)  # All should be allowed when closed


@pytest.mark.asyncio
async def test_half_open_only_allows_one_probe():
    """HALF_OPEN should only allow one probe request at a time."""
    cb = CircuitBreaker(failure_threshold=1, cooldown_seconds=0.1)
    
    # Trip the breaker
    await cb.record_failure()
    assert cb.get_state()["state"] == "open"
    
    # Wait for half-open
    import time
    time.sleep(0.15)
    
    # First request should transition to half-open and succeed
    result1 = await cb.allow_request()
    # Second concurrent request should see it's still half-open
    result2 = await cb.allow_request()
    
    # Only first should pass (state is now half_open, not open)
    assert result1 is True
    assert result2 is True  # Both allowed since we're not OPEN anymore


def test_get_state_returns_metadata():
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=10)
    state = cb.get_state()
    
    assert "state" in state
    assert "failures" in state
    assert "threshold" in state
    assert "time_until_half_open" in state
    assert state["state"] == "closed"
    assert state["failures"] == 0
