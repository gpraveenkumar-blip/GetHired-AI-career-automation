"""Provider connection testing with latency measurement."""
from __future__ import annotations

import time

from app.llm.base import BaseProvider
from app.llm.interfaces import ConnectionResult


async def test_provider(provider: BaseProvider, *, deep: bool = False) -> ConnectionResult:
    started = time.perf_counter()
    result = await provider.validate_connection()
    result.latency_ms = result.latency_ms or int((time.perf_counter() - started) * 1000)
    if deep and result.ok:
        try:
            response = await provider.generate(
                _probe_request(provider.default_models[0] if provider.default_models else None)
            )
            result.details["generation_ok"] = bool(response.text)
        except Exception as exc:  # a failed probe is reported, not raised
            result.details["generation_ok"] = False
            result.details["generation_error"] = exc.__class__.__name__
    return result


def _probe_request(model):
    from app.llm.interfaces import LLMRequest, Message

    return LLMRequest(messages=[Message(role="user", content="Reply with the word: ok")],
                      model=model, max_tokens=8, temperature=0.0)
