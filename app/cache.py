"""Response cache with TTL and memory leak protection."""
import hashlib
import json
import os
import time
from typing import Dict, Optional
from prometheus_client import Counter

cache_hits = Counter('ca_gateway_cache_hits_total', 'Cache hits by pool', ['pool'])
cache_misses = Counter('ca_gateway_cache_misses_total', 'Cache misses by pool', ['pool'])

MAX_CACHE_SIZE = 10000  # Prevent unbounded growth


class ResponseCache:
    """
    TTL-backed response cache with LRU-style eviction.

    Falls back to Redis if REDIS_URL is set, otherwise uses local dict store.
    Local store enforces MAX_CACHE_SIZE to prevent memory leaks.
    """

    def __init__(self, redis_url: str = None):
        self.redis_url = redis_url or os.getenv("REDIS_URL")
        self._redis = None
        self._local_store: Dict[str, dict] = {}  # key -> {"data": ..., "expires_at": ...}
        self._use_redis = False
        self._setup_redis()

    def _setup_redis(self):
        """Initialize Redis connection if URL provided."""
        if not self.redis_url:
            return
        try:
            import redis.asyncio as redis
            self._redis = redis.from_url(self.redis_url, decode_responses=True)
            self._use_redis = True
        except Exception:
            self._use_redis = False

    @staticmethod
    def _hash(prompt: str) -> str:
        """Create deterministic cache key from normalized prompt."""
        cleaned = " ".join(prompt.strip().lower().split())
        return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()

    async def get(self, prompt: str, pool: str) -> Optional[dict]:
        """Retrieve cached response if present and not expired."""
        key = self._hash(prompt)

        # Try Redis first
        if self._use_redis and self._redis:
            try:
                data = await self._redis.get(key)
                if data:
                    cache_hits.labels(pool=pool).inc()
                    return json.loads(data)
            except Exception:
                pass

        # Fall back to local store
        if key in self._local_store:
            entry = self._local_store[key]
            if entry["expires_at"] > time.time():
                cache_hits.labels(pool=pool).inc()
                return entry["data"]
            else:
                del self._local_store[key]  # Clean expired entry

        cache_misses.labels(pool=pool).inc()
        return None

    async def set(self, prompt: str, data: dict, ttl: int = 3600):
        """Store response with TTL. Evicts oldest entries if at capacity."""
        key = self._hash(prompt)
        entry = {"data": data, "expires_at": time.time() + ttl}

        # Try Redis first
        if self._use_redis and self._redis:
            try:
                await self._redis.setex(key, ttl, json.dumps(data))
                return
            except Exception:
                pass

        # Evict if at capacity (simple FIFO eviction)
        if len(self._local_store) >= MAX_CACHE_SIZE:
            oldest_key = next(iter(self._local_store))
            del self._local_store[oldest_key]

        self._local_store[key] = entry

    def clear(self):
        """Clear all cache entries."""
        self._local_store.clear()
        if self._use_redis and self._redis:
            try:
                asyncio.create_task(self._redis.flushdb())
            except Exception:
                pass

    def stats(self) -> dict:
        """Return cache statistics."""
        now = time.time()
        expired = sum(1 for v in self._local_store.values() if v["expires_at"] < now)
        return {
            "size": len(self._local_store),
            "max_size": MAX_CACHE_SIZE,
            "expired_entries": expired,
            "using_redis": self._use_redis,
        }
