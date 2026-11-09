from typing import Dict

PRICING: Dict[str, Dict[str, float]] = {
    "groq": {
        "llama-3.1-8b-instant": 0.0005,
        "llama-3.3-70b-versatile": 0.0015,
    },
    "cerebras": {
        "llama-3.1-8b": 0.0003,
        "llama-3.3-70b": 0.0020,
    },
    "gemini": {
        "gemini-2.5-flash": 0.0004,
        "gemini-2.5-pro": 0.0018,
    },
}

def get_price(provider: str, model: str) -> float:
    return PRICING.get(provider, {}).get(model, 0.0)
