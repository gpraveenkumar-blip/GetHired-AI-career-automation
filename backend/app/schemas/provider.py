from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProviderCreate(BaseModel):
    provider_key: str = Field(description="Registry key, e.g. openai, gemini, ollama, custom")
    name: Optional[str] = Field(default=None, max_length=120)
    base_url: Optional[str] = None
    api_key: Optional[str] = Field(default=None, max_length=400)
    auth_type: str = "bearer"
    auth_header: Optional[str] = None
    extra_headers: Dict[str, str] = Field(default_factory=dict)
    extra_config: Dict[str, Any] = Field(default_factory=dict)
    is_enabled: Optional[bool] = None
    is_default: bool = False


class ProviderUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    base_url: Optional[str] = None
    auth_type: Optional[str] = None
    auth_header: Optional[str] = None
    extra_headers: Optional[Dict[str, str]] = None
    extra_config: Optional[Dict[str, Any]] = None
    is_enabled: Optional[bool] = None
    is_default: Optional[bool] = None


class ApiKeyUpdate(BaseModel):
    api_key: Optional[str] = Field(default=None, max_length=400,
                                   description="New key. Omit or send null to remove the stored credential.")


class ProviderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider_key: str
    name: str
    scope: str
    base_url: Optional[str] = None
    api_key_hint: Optional[str] = None
    auth_type: str
    extra_headers: Dict[str, Any] = Field(default_factory=dict)
    extra_config: Dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool
    is_default: bool
    last_tested_at: Optional[datetime] = None
    last_test_ok: Optional[bool] = None
    last_test_message: Optional[str] = None
    created_at: datetime


class ProviderTestResult(BaseModel):
    ok: bool
    provider: str
    message: str
    latency_ms: int = 0
    models_count: int = 0
    details: Dict[str, Any] = Field(default_factory=dict)


class AiModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider_id: str
    model_id: str
    display_name: Optional[str] = None
    context_window: Optional[int] = None
    capabilities: Dict[str, Any] = Field(default_factory=dict)
    is_available: bool


class TaskRoute(BaseModel):
    provider_id: Optional[str] = None
    model: Optional[str] = None
    fallbacks: List[str] = Field(default_factory=list)


class AiSettingsUpdate(BaseModel):
    default_provider_id: Optional[str] = None
    default_model_id: Optional[str] = None
    fallback_enabled: Optional[bool] = None
    use_app_credentials: Optional[bool] = None
    task_routes: Optional[Dict[str, TaskRoute]] = None


class AiSettingsRead(BaseModel):
    default_provider_id: Optional[str] = None
    default_model_id: Optional[str] = None
    fallback_enabled: bool
    use_app_credentials: bool
    task_routes: Dict[str, Any] = Field(default_factory=dict)


class ProviderCatalogEntry(BaseModel):
    key: str
    label: str
    category: str
    default_base_url: str
    requires_api_key: bool
    is_local: bool
    description: str
    docs_url: str
    default_models: List[str] = Field(default_factory=list)
