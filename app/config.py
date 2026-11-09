import os

CheapProviders = [
    {"name": "groq", "url": "https://api.groq.com/v1", "model": "llama-3.1-8b-instant"},
    {"name": "cerebras", "url": "https://api.cerebras.ai/v1", "model": "llama-3.1-8b"},
    {"name": "together", "url": "https://api.together.xyz/v1", "model": "mistral-7b-instruct"},
]

StrongProviders = [
    {"name": "groq", "url": "https://api.groq.com/v1", "model": "llama-3.3-70b-versatile"},
    {"name": "openai", "url": "https://api.openai.com/v1", "model": "gpt-4o"},
]
