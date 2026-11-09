import hashlib
import json
import os
from typing import Dict, Optional
from prometheus_client import Counter

cache_hits = Counter('ca_gateway_cache_hits_total', 'Cache hits', ['pool'])
cache_misses = Counter('ca_gateway_cache_misses_total', 'Cache misses', ['pool'])

class ResponseCache:
    def __init__(self, redis_url: str = None):
        self.redis_url = redis_url or os.getenv("REDIS_URL")
        self._redis = None
        self._local_store: Dict[str, dict] = {}
        self._use_redis = False
        
        if self.redis_url:
            try:
                import redis.asyncio as redis
                self._redis = redis.from_url(self.redis_url, decode_responses=True)
                self._use_redis = True
            except Exception:
                pass

    def _hash(self, prompt: str) -> str:
        cleaned = " ".join(prompt.strip().lower().split())
        return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()

    async def get(self, prompt: str, pool: str) -> Optional[dict]:
        key = self._hash(prompt)
        
        if self._use_redis and self._redis:
            try:
                data = await self._redis.get(key)
                if data:
                    cache_hits.labels(pool=pool).inc()
                    return json.loads(data)
            except Exception:
                pass
        
        if key in self._local_store:
            cache_hits.labels(pool=pool).inc()
            return self._local_store[key]
        
        cache_misses.labels(pool=pool).inc()
        return None

    async def set(self, prompt: str, data: dict):
        key = self._hash(prompt)
        
        if self._use_redis and self._redis:
            try:
                await self._redis.setex(key, 3600, json.dumps(data))
                return
            except Exception:
                pass
        
        self._local_store[key] = data
