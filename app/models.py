from pydantic import BaseModel
from typing import List, Optional

class ChatRequest(BaseModel):
    prompt: str
    session_id: str | None = None
    tools: list[str] = []

class ChatResponse(BaseModel):
    answer: str
    model_used: str
    provider: str
    pool: str
    tokens_in: int
    tokens_out: int
    latency_ms: float
    cost_usd: float
    route_reason: str
    cached: bool
    success: bool
