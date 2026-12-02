"""Secrets management for API keys.

Supports both environment variables and secrets.yaml file.
Environment variables take precedence over file-based config.
"""
import os
import yaml
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Dict, Optional

SECRETS_PATH = Path(__file__).parent.parent / "secrets.yaml"

# Environment variable mapping (lowercase for consistency)
_ENV_KEY_MAP = {
    "groq": ("GROQ_API_KEY", "groq_api_key"),
    "cerebras": ("CEREBRAS_API_KEY", "cerebras_api_key"),
    "together": ("TOGETHER_API_KEY", "together_api_key"),
    "openai": ("OPENAI_API_KEY", "openai_api_key"),
    "gemini": ("GEMINI_API_KEY", "gemini_api_key"),
    "freellm": ("FREEMAP_API_KEY", "freellm_api_key"),
}

_secrets: dict | None = None


def _get_from_env(provider: str) -> str | None:
    """Get API key from environment variable."""
    env_var = _ENV_KEY_MAP.get(provider, (f"{provider.upper()}_API_KEY", f"{provider}_api_key"))
    return os.environ.get(env_var[0]) or os.environ.get(env_var[1])


def load_secrets() -> dict:
    """Load secrets from both environment variables and YAML file.

    Environment variables take precedence.
    """
    global _secrets
    if _secrets is not None:
        return _secrets

    # Start with YAML config if it exists
    secrets = {}
    if SECRETS_PATH.exists():
        with open(SECRETS_PATH) as f:
            secrets = yaml.safe_load(f) or {}

    # Override/add from environment variables (higher priority)
    for provider, (env_name, yaml_name) in _ENV_KEY_MAP.items():
        env_value = os.environ.get(env_name) or os.environ.get(yaml_name)
        if env_value:
            secrets[yaml_name] = env_value

    _secrets = secrets
    return _secrets


def get_api_key(provider: str) -> str | None:
    """Get API key for a provider.

    Checks environment variables first, then falls back to secrets dict.
    """
    # First check environment variable directly (higher priority)
    env_key = _get_from_env(provider)
    if env_key:
        return env_key

    # Then check loaded secrets
    keys = load_secrets()
    key_name = f"{provider}_api_key"
    return keys.get(key_name)


def get_default_models() -> dict:
    """Get default model mappings from environment or file."""
    keys = load_secrets()
    defaults = {}

    # Check for environment-based defaults first
    for provider in ["groq", "openai"]:
        cheap_model_env = os.environ.get(f"{provider.upper()}_CHEAP_MODEL")
        strong_model_env = os.environ.get(f"{provider.upper()}_STRONG_MODEL")
        if cheap_model_env or strong_model_env:
            defaults[f"{provider}_defaults"] = {
                "cheap_model": cheap_model_env,
                "strong_model": strong_model_env,
            }

    # Fall back to file-based defaults
    for k, v in keys.items():
        if k.endswith("_defaults") and f"{k.replace('_defaults', '')}_defaults" not in defaults:
            provider = k.replace("_defaults", "")
            defaults[f"{provider}_defaults"] = v

    return defaults