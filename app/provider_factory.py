from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.providers import OpenAICompatibleProvider

from app.providers import MockProvider, OpenAICompatibleProvider
from app.secrets import get_api_key
from app.config import CheapProviders as CheapConfig, StrongProviders as StrongConfig


def build_provider(cfg: dict, fallback: bool = False) -> "OpenAICompatibleProvider | None":
    api_key = get_api_key(cfg["name"])
    if not api_key:
        if fallback:
            return MockProvider(name=f"mock-{cfg['name']}", default_model=cfg["model"])
        return None
    return OpenAICompatibleProvider(
        name=cfg["name"],
        base_url=cfg["url"],
        api_key=api_key,
        default_model=cfg["model"],
        header_type=cfg.get("header_type", "bearer"),
    )


def get_cheap_pool() -> list["OpenAICompatibleProvider"]:
    providers = []
    for cfg in CheapConfig:
        provider = build_provider(cfg, fallback=True)
        if provider:
            providers.append(provider)
    return providers


def get_strong_pool() -> list["OpenAICompatibleProvider"]:
    providers = []
    for cfg in StrongConfig:
        provider = build_provider(cfg, fallback=True)
        if provider:
            providers.append(provider)
    return providers
