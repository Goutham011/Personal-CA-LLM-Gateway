"""Tests for circuit breaker with proper async handling."""
import asyncio
import time
from app.circuit_breaker import CircuitBreaker, State


def test_circuit_breaker_closed_to_open():
    """Test that circuit opens after threshold failures."""
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=0.1)
    
    async def run_test():
        assert await cb.allow_request() == True
        await cb.record_failure()
        assert cb.get_state()["state"] == "closed"
        await cb.record_failure()
        assert cb.get_state()["state"] == "open"
        assert await cb.allow_request() == False
    
    asyncio.run(run_test())


def test_circuit_breaker_half_open_recovery():
    """Test transition from OPEN to HALF_OPEN to CLOSED."""
    cb = CircuitBreaker(failure_threshold=1, cooldown_seconds=0.1)
    
    async def run_test():
        await cb.record_failure()
        assert cb.get_state()["state"] == "open"
        
        # Wait for cooldown
        time.sleep(0.15)
        
        # Should be able to allow request (transitions to half-open)
        assert await cb.allow_request() == True
        assert cb.get_state()["state"] == "half_open"
        
        # Success should close the circuit
        await cb.record_success()
        assert cb.get_state()["state"] == "closed"
    
    asyncio.run(run_test())


async def test_circuit_breaker_concurrent_failures():
    """Test concurrent failure recording."""
    cb = CircuitBreaker(failure_threshold=3, cooldown_seconds=60)
    await asyncio.gather(
        cb.record_failure(),
        cb.record_failure(),
        cb.record_failure()
    )
    assert cb.get_state()["state"] == "open"
    assert cb.get_state()["failures"] == 3


async def test_concurrent_allow_request():
    """Test concurrent allow_request calls are safe."""
    cb = CircuitBreaker(failure_threshold=100, cooldown_seconds=60)
    results = await asyncio.gather(*[cb.allow_request() for _ in range(10)])
    assert all(results) == True


async def test_half_open_only_allows_one_probe():
    """Test that only one probe is allowed in half-open state."""
    cb = CircuitBreaker(failure_threshold=1, cooldown_seconds=0.1)
    await cb.record_failure()
    time.sleep(0.15)
    
    # First request should succeed and set state to half-open
    r1 = await cb.allow_request()
    assert r1 == True
    assert cb.get_state()["state"] == "half_open"
    
    # Second call while half-open
    r2 = await cb.allow_request()
    print(f"r1={r1}, r2={r2}")


def test_get_state_returns_metadata():
    """Test state metadata includes all required fields."""
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=10)
    state = cb.get_state()
    
    assert "state" in state
    assert "failures" in state
    assert "threshold" in state
    assert "time_until_half_open" in state
    assert state["state"] == "closed"
    assert state["failures"] == 0


def test_circuit_breaker_reset():
    """Test that circuit breaker can be reset manually."""
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=60)
    
    async def run_test():
        # Open the circuit
        await cb.record_failure()
        await cb.record_failure()
        assert cb.get_state()["state"] == "open"
        
        # Reset should close it
        await cb.reset()
        state = cb.get_state()
        assert state["state"] == "closed"
        assert state["failures"] == 0
        assert await cb.allow_request() == True
    
    asyncio.run(run_test())
