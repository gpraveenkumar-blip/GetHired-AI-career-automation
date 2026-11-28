"""Provider-independent request/response contracts.

Nothing outside app/llm may import a provider SDK or rely on a provider's native
response shape; everything is normalized into these models.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]


class Message(BaseModel):
    role: Role = "user"
    content: str


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class LLMRequest(BaseModel):
    messages: List[Message]
    model: Optional[str] = None
    temperature: float = 0.2
    max_tokens: int = 2048
    response_schema: Optional[Dict[str, Any]] = None
    json_mode: bool = False
    stream: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def with_system(self, system: str) -> "LLMRequest":
        return self.model_copy(update={"messages": [Message(role="system", content=system), *self.messages]})


class LLMResponse(BaseModel):
    text: str
    provider: str
    model: str
    usage: Usage = Field(default_factory=Usage)
    finish_reason: Optional[str] = None
    latency_ms: int = 0
    structured: Optional[Dict[str, Any]] = None
    raw: Dict[str, Any] = Field(default_factory=dict, repr=False)


class ProviderCapabilities(BaseModel):
    """What a specific provider/model can actually do. Never assumed."""

    structured_output: bool = False       # any JSON mode
    json_schema: bool = False             # native JSON-schema constrained decoding
    tool_calling: bool = False
    streaming: bool = False
    vision: bool = False
    model_listing: bool = True
    max_context_tokens: Optional[int] = None
    notes: Optional[str] = None


class ModelInfo(BaseModel):
    id: str
    display_name: Optional[str] = None
    context_window: Optional[int] = None
    capabilities: Dict[str, Any] = Field(default_factory=dict)
    raw: Dict[str, Any] = Field(default_factory=dict)


class ConnectionResult(BaseModel):
    ok: bool
    provider: str
    message: str
    latency_ms: int = 0
    models_count: int = 0
    details: Dict[str, Any] = Field(default_factory=dict)


class ProviderConfig(BaseModel):
    """Everything needed to instantiate an adapter (API key already decrypted)."""

    provider_key: str
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    auth_type: str = "bearer"
    auth_header: Optional[str] = None
    extra_headers: Dict[str, str] = Field(default_factory=dict)
    extra_config: Dict[str, Any] = Field(default_factory=dict)
    timeout_seconds: Optional[float] = None
    max_retries: Optional[int] = None
