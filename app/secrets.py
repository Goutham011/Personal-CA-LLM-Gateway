"""Secrets management for API keys."""
import yaml
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Dict, Optional

SECRETS_PATH = Path(__file__).parent.parent / "secrets.yaml"

_secrets: dict | None = None


def load_secrets() -> dict:
    global _secrets
    if _secrets is not None:
        return _secrets

    if not SECRETS_PATH.exists():
        _secrets = {}
        return _secrets

    with open(SECRETS_PATH) as f:
        _secrets = yaml.safe_load(f) or {}
    return _secrets


def get_api_key(provider: str) -> str | None:
    keys = load_secrets()
    key_name = f"{provider}_api_key"
    return keys.get(key_name)


def get_default_models() -> dict:
    keys = load_secrets()
    defaults = {}
    for k, v in keys.items():
        if k.endswith("_defaults"):
            provider = k.replace("_defaults", "")
            defaults[provider] = v
    return defaults
