import asyncio
import pytest
from app.circuit_breaker import CircuitBreaker, State

def test_circuit_breaker_closed_to_open():
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=0.1)
    assert cb.allow_request() is True
    cb.record_failure()
    assert cb.state == State.CLOSED
    assert cb.allow_request() is True
    cb.record_failure()
    assert cb.state == State.OPEN
    assert cb.allow_request() is False

def test_circuit_breaker_half_open():
    cb = CircuitBreaker(failure_threshold=1, cooldown_seconds=0.1)
    cb.record_failure()
    assert cb.state == State.OPEN
    import time; time.sleep(0.15)
    assert cb.state == State.HALF_OPEN
    assert cb.allow_request() is True

def test_circuit_breaker_reset():
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=0.1)
    for _ in range(3):
        cb.record_failure()
    assert cb.state == State.OPEN
    cb.record_success()
    assert cb.state == State.CLOSED
    assert cb.allow_request() is True
