"""Free-tier policy for every free-only provider.

This is the single place that decides what "free" means per provider, how that
provider authenticates, and whether quota is enforced locally or delegated to
the upstream router. Adapters, the model list, the router and the API all read
the same policy, so adding a provider is a table entry, not a branch.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.errors import ValidationError

AUTH_REQUIRED = "required"
AUTH_OPTIONAL = "optional"
AUTH_NONE = "none"

QUOTA_ENFORCED = "enforced"      # we track RPM/RPD/TPD locally
QUOTA_DELEGATED = "delegated"    # the upstream router already tracks it
QUOTA_NONE = "none"              # local models: no quota at all


@dataclass(frozen=True)
class FreeTierPolicy:
    provider_key: str
    label: str
    auth_mode: str = AUTH_REQUIRED
    quota_mode: str = QUOTA_ENFORCED
    free_suffixes: Tuple[str, ...] = ()
    free_exact: Tuple[str, ...] = ()
    free_allowlist: Tuple[str, ...] = ()
    all_free: bool = False
    limits: Dict[str, Optional[int]] = field(default_factory=dict)
    notes: str = ""

    def is_free(self, model_id: Optional[str]) -> bool:
        if self.all_free:
            return True
        model = (model_id or "").strip()
        if not model:
            return False
        lowered = model.lower()
        allow = {m.lower() for m in self.free_allowlist}
        if allow:
            return lowered in allow or any(lowered.endswith(s) for s in self.free_suffixes)
        if any(lowered.endswith(suffix.lower()) for suffix in self.free_suffixes):
            return True
        return lowered in {m.lower() for m in self.free_exact}

    def allowed_models_hint(self) -> List[str]:
        hint = list(self.free_exact) + list(self.free_allowlist)
        hint += [f"*{suffix}" for suffix in self.free_suffixes]
        return hint or ["*"]

    def as_dict(self) -> Dict[str, object]:
        return {
            "provider_key": self.provider_key,
            "label": self.label,
            "auth_mode": self.auth_mode,
            "quota_mode": self.quota_mode,
            "all_free": self.all_free,
            "allowed_models": self.allowed_models_hint(),
            "limits": dict(self.limits),
            "notes": self.notes,
        }


def policy_for(provider_key: Optional[str]) -> Optional[FreeTierPolicy]:
    """Build the policy for a provider from current settings (no caching: env wins)."""
    key = (provider_key or "").strip().lower()
    if key == "freellmapi":
        return FreeTierPolicy(
            provider_key="freellmapi",
            label="FreeLLMAPI",
            auth_mode=AUTH_REQUIRED,
            quota_mode=QUOTA_DELEGATED,
            all_free=True,
            notes="Self-hosted router: it only calls free tiers and tracks upstream caps itself.",
        )
    if key == "openrouter":
        return FreeTierPolicy(
            provider_key="openrouter",
            label="OpenRouter",
            auth_mode=AUTH_REQUIRED,
            quota_mode=QUOTA_ENFORCED,
            free_suffixes=(":free",),
            free_exact=("openrouter/free",),
            free_allowlist=tuple(settings.openrouter_free_models),
            limits={"rpm": 20, "rpd": 50},
            notes="Free variants are separate catalogue entries; 50 requests/day before any credit purchase.",
        )
    if key == "opencode":
        return FreeTierPolicy(
            provider_key="opencode",
            label="OpenCode Zen",
            auth_mode=AUTH_OPTIONAL,
            quota_mode=QUOTA_NONE,
            free_suffixes=("-free",),
            free_allowlist=tuple(settings.opencode_free_models),
            notes="Free models are promotional and rotate; keyless access uses the unofficial 'public' token.",
        )
    if key == "kilo":
        return FreeTierPolicy(
            provider_key="kilo",
            label="Kilo Gateway",
            auth_mode=AUTH_OPTIONAL,
            quota_mode=QUOTA_ENFORCED,
            free_suffixes=(":free",),
            free_exact=("kilo-auto/free",),
            free_allowlist=tuple(settings.kilo_free_models),
            limits={"rph": 200},
            notes="Anonymous access is limited to free models at 200 requests/hour per IP.",
        )
    if key == "groq":
        return FreeTierPolicy(
            provider_key="groq",
            label="Groq",
            auth_mode=AUTH_REQUIRED,
            quota_mode=QUOTA_ENFORCED,
            free_allowlist=tuple(settings.groq_free_models),
            limits={"rpm": 30, "rpd": 1000, "tpd": 200_000},
            notes="Groq has no ':free' suffix; the free plan is a per-model allowance.",
        )
    if key == "ollama":
        return FreeTierPolicy(
            provider_key="ollama",
            label="Ollama",
            auth_mode=AUTH_NONE,
            quota_mode=QUOTA_NONE,
            all_free=True,
            notes="Local inference: free by definition, limited only by your hardware.",
        )
    return None


def is_free_model(provider_key: Optional[str], model_id: Optional[str]) -> bool:
    policy = policy_for(provider_key)
    if policy is None:
        return False
    return policy.is_free(model_id)


def assert_model_allowed(provider_key: Optional[str], model_id: Optional[str]) -> None:
    """Block a paid model on a free-tier provider when FREE_ONLY is on."""
    if not settings.FREE_ONLY:
        return
    policy = policy_for(provider_key)
    if policy is None:
        return
    if model_id and not policy.is_free(model_id):
        raise ValidationError(
            f"'{model_id}' is not a free {policy.label} model and FREE_ONLY is enabled.",
            details={
                "provider": policy.provider_key,
                "allowed_models": policy.allowed_models_hint(),
                "hint": "Set FREE_ONLY=false to allow paid models.",
            },
        )


def all_policies() -> List[FreeTierPolicy]:
    return [p for p in (policy_for(key) for key in
                        ("freellmapi", "openrouter", "opencode", "kilo", "groq", "ollama")) if p]
