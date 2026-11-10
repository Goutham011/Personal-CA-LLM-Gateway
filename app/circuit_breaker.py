"""Circuit breaker state machine with proper synchronization."""
import asyncio
import time
from enum import Enum


class State(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """
    Thread-safe circuit breaker for provider health monitoring.

    States:
        CLOSED   - Normal operation, requests flow through
        OPEN     - Provider failing, requests blocked
        HALF_OPEN - Testing recovery with single probe request

    State Transitions:
        CLOSED -> OPEN: After `failure_threshold` consecutive failures
        OPEN   -> HALF_OPEN: After `cooldown_seconds` elapses
        HALF_OPEN -> CLOSED: On successful request
        HALF_OPEN -> OPEN: On failed request
    """

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: int = 60):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.failures = 0
        self.state = State.CLOSED
        self.last_failure_time = 0.0
        self._lock = asyncio.Lock()

    async def allow_request(self) -> bool:
        """Check if request should be allowed through."""
        async with self._lock:
            if self.state == State.OPEN:
                elapsed = time.time() - self.last_failure_time
                if elapsed > self.cooldown_seconds:
                    self.state = State.HALF_OPEN
                    return True
                return False
            return True

    async def record_success(self):
        """Record successful request and reset circuit."""
        async with self._lock:
            self.failures = 0
            self.state = State.CLOSED

    async def record_failure(self):
        """Record failed request and potentially open circuit."""
        async with self._lock:
            self.failures += 1
            self.last_failure_time = time.time()
            
            if self.state == State.HALF_OPEN:
                # Failed during probe - back to OPEN
                self.state = State.OPEN
            elif self.failures >= self.failure_threshold:
                self.state = State.OPEN

    def get_state(self) -> dict:
        """Get current state and metadata (synchronous snapshot)."""
        time_until_half_open = 0
        if self.state == State.OPEN:
            elapsed = time.time() - self.last_failure_time
            time_until_half_open = max(0, self.cooldown_seconds - elapsed)
        
        return {
            "state": self.state.value,
            "failures": self.failures,
            "threshold": self.failure_threshold,
            "time_until_half_open": round(time_until_half_open, 2),
        }

    async def reset(self):
        """Reset circuit breaker to CLOSED state."""
        async with self._lock:
            self.failures = 0
            self.state = State.CLOSED
