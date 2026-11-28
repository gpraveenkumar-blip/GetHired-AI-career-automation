"""Free-tier policy: what counts as free, and what is refused."""
import pytest

from app.core.config import settings
from app.core.errors import ValidationError
from app.llm.free_tiers import assert_model_allowed, is_free_model, policy_for
from app.llm.free_pool import parse_chain
from app.llm.limits import QuotaTracker, reset_quota_tracker


def test_freellmapi_serves_only_free_tiers():
    policy = policy_for("freellmapi")
    assert policy.all_free is True
    assert policy.quota_mode == "delegated"
    assert policy.is_free("auto") and policy.is_free("anything-at-all")


def test_openrouter_requires_free_suffix():
    assert is_free_model("openrouter", "vendor/model:free") is True
    assert is_free_model("openrouter", "openai/gpt-4o-mini") is False


def test_opencode_accepts_suffix_and_allowlisted_ids():
    assert is_free_model("opencode", "deepseek-v4-flash-free") is True
    assert is_free_model("opencode", "big-pickle") is True
    assert is_free_model("opencode", "claude-sonnet-4") is False


def test_kilo_and_groq_policies():
    assert is_free_model("kilo", "z-ai/glm-5:free") is True
    assert is_free_model("kilo", "kilo-auto/free") is True
    assert is_free_model("groq", "openai/gpt-oss-120b") is True
    # Llama chat models left Groq's free plan.
    assert is_free_model("groq", "llama-3.3-70b-versatile") is False


def test_ollama_is_always_free_and_unknown_provider_is_not_governed():
    assert is_free_model("ollama", "llama3.2") is True
    assert policy_for("mock") is None
    assert_model_allowed("mock", "mock-1")  # no policy -> no restriction


def test_paid_model_blocked_when_free_only():
    with pytest.raises(ValidationError) as exc:
        assert_model_allowed("openrouter", "openai/gpt-4o-mini")
    assert exc.value.details["provider"] == "openrouter"


def test_paid_model_allowed_when_free_only_disabled(monkeypatch):
    monkeypatch.setattr(settings, "FREE_ONLY", False)
    assert_model_allowed("openrouter", "openai/gpt-4o-mini")  # no raise


def test_chain_parsing_keeps_order_and_model_colons():
    slots = parse_chain("openrouter:vendor/model:free,kilo:kilo-auto/free,ollama:llama3.2")
    assert [s.provider_key for s in slots] == ["openrouter", "kilo", "ollama"]
    assert slots[0].model == "vendor/model:free"
    assert [s.priority for s in slots] == [0, 1, 2]


def test_chain_rejects_unknown_provider_and_paid_model():
    with pytest.raises(ValidationError):
        parse_chain("not-a-provider:model")
    with pytest.raises(ValidationError):
        parse_chain("openrouter:openai/gpt-4o-mini")
    with pytest.raises(ValidationError):
        parse_chain("")


async def test_quota_tracker_enforces_rpm_and_skips_delegated():
    reset_quota_tracker()
    tracker = QuotaTracker()
    policy = policy_for("openrouter")  # rpm 20
    await tracker.check("openrouter", "vendor/model:free", policy)
    await tracker.record("openrouter", "vendor/model:free", tokens=100, policy=policy)
    snapshot = tracker.snapshot("openrouter", "vendor/model:free", policy)
    assert snapshot["requests_this_minute"] == 1
    assert snapshot["requests_today"] == 1

    # Delegated provider: never blocked locally.
    delegated = policy_for("freellmapi")
    for _ in range(60):
        await tracker.check("freellmapi", "auto", delegated)
    assert tracker.snapshot("freellmapi", "auto", delegated)["tracked"] is False
    reset_quota_tracker()


async def test_quota_tracker_blocks_after_limit(monkeypatch):
    reset_quota_tracker()
    from app.llm import limits

    tracker = QuotaTracker()
    policy = policy_for("groq")
    monkeypatch.setitem(policy.limits, "rpd", 1)
    await tracker.record("groq", "openai/gpt-oss-120b", tokens=10, policy=policy)
    with pytest.raises(Exception) as exc:
        await tracker.check("groq", "openai/gpt-oss-120b", policy)
    assert "daily free quota" in str(exc.value)
    reset_quota_tracker()
