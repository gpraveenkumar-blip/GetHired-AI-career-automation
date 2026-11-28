"""Provider registry: the only place that knows which adapters exist.

Adding a provider = adding one adapter module and registering its spec here.
Business logic resolves providers through this registry, never by name-matching.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Type

from app.core.errors import ValidationError
from app.llm.base import BaseProvider
from app.llm.interfaces import ProviderConfig
from app.llm.free_tiers import policy_for
from app.llm.providers import (
    AnthropicProvider,
    CerebrasProvider,
    CustomProvider,
    DeepSeekProvider,
    FireworksProvider,
    FreeLLMAPIProvider,
    GeminiProvider,
    GroqProvider,
    KiloProvider,
    LlamaCppProvider,
    LMStudioProvider,
    LocalAIProvider,
    MistralProvider,
    OllamaProvider,
    OpenCodeProvider,
    OpenAIProvider,
    OpenAICompatibleProvider,
    OpenRouterProvider,
    SarvamProvider,
    TogetherProvider,
    VLLMProvider,
)


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    label: str
    adapter: Type[BaseProvider]
    category: str = "cloud"           # cloud | local | custom
    default_base_url: str = ""
    requires_api_key: bool = True
    is_local: bool = False
    description: str = ""
    docs_url: str = ""
    default_models: List[str] = field(default_factory=list)


def _spec(key: str, description: str, docs_url: str = "") -> ProviderSpec:
    adapter = PROVIDER_CLASSES[key]
    return ProviderSpec(
        key=key,
        label=adapter.label,
        adapter=adapter,
        category=adapter.category,
        default_base_url=adapter.default_base_url,
        requires_api_key=adapter.requires_api_key,
        is_local=adapter.is_local,
        description=description,
        docs_url=docs_url,
        default_models=list(adapter.default_models),
    )


PROVIDER_CLASSES: Dict[str, Type[BaseProvider]] = {
    cls.provider_key: cls
    for cls in (
        SarvamProvider, OpenAIProvider, GeminiProvider, AnthropicProvider, GroqProvider,
        OpenRouterProvider, DeepSeekProvider, MistralProvider, TogetherProvider,
        FireworksProvider, CerebrasProvider, OllamaProvider, LMStudioProvider,
        VLLMProvider, LlamaCppProvider, LocalAIProvider, OpenAICompatibleProvider,
        CustomProvider, FreeLLMAPIProvider, OpenCodeProvider, KiloProvider,
    )
}

_DESCRIPTIONS = {
    "sarvam": ("Sarvam AI — Indian-language-first chat models.", "https://docs.sarvam.ai"),
    "openai": ("OpenAI GPT models.", "https://platform.openai.com/docs"),
    "gemini": ("Google Gemini via the Generative Language API.", "https://ai.google.dev/docs"),
    "anthropic": ("Anthropic Claude via the Messages API.", "https://docs.anthropic.com"),
    "groq": ("Groq LPU inference (very low latency).", "https://console.groq.com/docs"),
    "openrouter": ("OpenRouter — one key, many models.", "https://openrouter.ai/docs"),
    "deepseek": ("DeepSeek chat and reasoning models.", "https://api-docs.deepseek.com"),
    "mistral": ("Mistral AI models.", "https://docs.mistral.ai"),
    "together": ("Together AI hosted open models.", "https://docs.together.ai"),
    "fireworks": ("Fireworks AI inference.", "https://docs.fireworks.ai"),
    "cerebras": ("Cerebras inference cloud.", "https://inference-docs.cerebras.ai"),
    "ollama": ("Ollama running on the backend host (default :11434).", "https://github.com/ollama/ollama/blob/main/docs/api.md"),
    "lm_studio": ("LM Studio local server (default :1234).", "https://lmstudio.ai/docs"),
    "vllm": ("vLLM OpenAI-compatible server (default :8000).", "https://docs.vllm.ai"),
    "llama_cpp": ("llama.cpp server (default :8080).", "https://github.com/ggml-org/llama.cpp"),
    "localai": ("LocalAI OpenAI-compatible server.", "https://localai.io"),
    "openai_compatible": ("Any OpenAI-compatible endpoint.", ""),
    "custom": ("Custom REST endpoint with configurable paths and auth.", ""),
    "freellmapi": ("FreeLLMAPI — self-hosted router fronting dozens of free tiers (localhost:3001).",
                   "https://freellmapi.co"),
    "opencode": ("OpenCode Zen — curated gateway with rotating free models.", "https://opencode.ai/docs/zen"),
    "kilo": ("Kilo Gateway — OpenAI-compatible; anonymous access for free models only.",
             "https://kilo.ai/docs/gateway"),
}

PROVIDER_REGISTRY: Dict[str, ProviderSpec] = {
    key: _spec(key, *_DESCRIPTIONS.get(key, ("", ""))) for key in PROVIDER_CLASSES
}


def list_specs(include_local: bool = True) -> List[ProviderSpec]:
    specs = list(PROVIDER_REGISTRY.values())
    if not include_local:
        specs = [s for s in specs if not s.is_local]
    return sorted(specs, key=lambda s: (s.category, s.label))


def get_spec(provider_key: str) -> ProviderSpec:
    spec = PROVIDER_REGISTRY.get(provider_key)
    if spec is None:
        raise ValidationError(
            f"Unknown provider '{provider_key}'",
            details={"supported": sorted(PROVIDER_REGISTRY)},
        )
    return spec


def register_provider(spec: ProviderSpec) -> None:
    """Used by tests and plugins to add an adapter at runtime."""
    PROVIDER_REGISTRY[spec.key] = spec
    PROVIDER_CLASSES[spec.key] = spec.adapter


def create_provider(config: ProviderConfig, transport=None) -> BaseProvider:
    spec = get_spec(config.provider_key)
    return spec.adapter(config, transport=transport)


def public_catalog() -> List[dict]:
    return [
        {
            "key": s.key,
            "label": s.label,
            "category": s.category,
            "default_base_url": s.default_base_url,
            "requires_api_key": s.requires_api_key,
            "is_local": s.is_local,
            "description": s.description,
            "docs_url": s.docs_url,
            "default_models": s.default_models,
            "free_tier": (policy_for(s.key).as_dict() if policy_for(s.key) else None),
        }
        for s in list_specs()
    ]
