import hashlib
from typing import Dict, Optional

class ResponseCache:
    def __init__(self):
        self.store: Dict[str, dict] = {}

    def _hash(self, prompt: str) -> str:
        cleaned = " ".join(prompt.strip().lower().split())
        return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()

    def get(self, prompt: str) -> Optional[dict]:
        key = self._hash(prompt)
        return self.store.get(key)

    def set(self, prompt: str, data: dict):
        key = self._hash(prompt)
        self.store[key] = data
