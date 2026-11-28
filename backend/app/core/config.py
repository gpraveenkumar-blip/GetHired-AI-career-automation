"""Application configuration.

All configuration comes from environment variables (or a .env file). No secret is
ever hardcoded: SECRET_KEY / ENCRYPTION_KEY must be supplied in production.
"""
from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # --- application -------------------------------------------------------
    APP_NAME: str = "GetHired"
    APP_VERSION: str = "1.0.0"
    ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # --- auth --------------------------------------------------------------
    SECRET_KEY: str = "dev-insecure-secret-key-change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    BCRYPT_ROUNDS: int = 12

    # Fernet key(s). Comma separated to support rotation: first key encrypts,
    # all keys can decrypt. If empty, a key is derived from SECRET_KEY.
    ENCRYPTION_KEY: str = ""

    # --- database ----------------------------------------------------------
    DATABASE_URL: str = "postgresql+asyncpg://gethired:gethired@localhost:5432/gethired"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5

    # --- redis / background tasks -----------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"
    TASK_MODE: str = "eager"  # "eager" (in-process) or "arq" (redis worker)

    # --- http --------------------------------------------------------------
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    RATE_LIMIT_REQUESTS: int = 240
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # --- uploads -----------------------------------------------------------
    STORAGE_DIR: str = "storage"
    MAX_UPLOAD_MB: int = 10
    ALLOWED_UPLOAD_EXTENSIONS: str = ".pdf,.docx,.txt"

    # --- llm ---------------------------------------------------------------
    LLM_TIMEOUT_SECONDS: float = 90.0
    LLM_MAX_RETRIES: int = 2
    # Cap on how long a 429 will be waited out before failing over to the next slot.
    QUOTA_RETRY_MAX_SECONDS: float = 8.0

    # --- free-model mode ---------------------------------------------------
    # FREE_ONLY blocks every paid model on every free-tier provider.
    FREE_ONLY: bool = True
    # Ordered chain: provider_key:model_id, comma separated. Order == priority.
    FREE_MODEL_CHAIN: str = (
        "freellmapi:auto,"
        "openrouter:meta-llama/llama-3.3-70b-instruct:free,"
        "opencode:big-pickle,"
        "kilo:kilo-auto/free,"
        "groq:openai/gpt-oss-120b,"
        "ollama:llama3.2"
    )
    FREELLMAPI_BASE_URL: str = "http://localhost:3001/v1"
    FREELLMAPI_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    # OpenCode Zen: the "public" bearer token is unofficial, so it is opt-in.
    OPENCODE_ALLOW_PUBLIC: bool = False
    OPENCODE_FREE_MODELS: str = "big-pickle"
    KILO_FREE_MODELS: str = ""
    GROQ_FREE_MODELS: str = "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b"
    OPENROUTER_FREE_MODELS: str = ""

    ALLOW_LOCAL_PROVIDERS: bool = True
    # Hosted deployments must keep this False: localhost means the *backend*
    # machine, and private network ranges must never be reachable by users.
    ALLOW_PRIVATE_NETWORK_PROVIDERS: bool = False
    ALLOWED_PRIVATE_HOSTS: str = ""

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _strip_origins(cls, v: str) -> str:
        return ",".join(o.strip() for o in v.split(",") if o.strip())

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_extensions(self) -> List[str]:
        return [e.strip().lower() for e in self.ALLOWED_UPLOAD_EXTENSIONS.split(",") if e.strip()]

    @property
    def free_chain(self) -> List[str]:
        return [slot.strip() for slot in self.FREE_MODEL_CHAIN.split(",") if slot.strip()]

    @staticmethod
    def _csv(value: str) -> List[str]:
        return [item.strip() for item in (value or "").split(",") if item.strip()]

    @property
    def opencode_free_models(self) -> List[str]:
        return self._csv(self.OPENCODE_FREE_MODELS)

    @property
    def kilo_free_models(self) -> List[str]:
        return self._csv(self.KILO_FREE_MODELS)

    @property
    def groq_free_models(self) -> List[str]:
        return self._csv(self.GROQ_FREE_MODELS)

    @property
    def openrouter_free_models(self) -> List[str]:
        return self._csv(self.OPENROUTER_FREE_MODELS)

    @property
    def allowed_private_hosts(self) -> List[str]:
        return [h.strip() for h in self.ALLOWED_PRIVATE_HOSTS.split(",") if h.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = Path(__file__).resolve().parents[2] / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def fernet_keys(self) -> List[str]:
        """Encryption keys, newest first. Derived from SECRET_KEY when unset."""
        if self.ENCRYPTION_KEY:
            return [k.strip() for k in self.ENCRYPTION_KEY.split(",") if k.strip()]
        digest = hashlib.sha256(self.SECRET_KEY.encode("utf-8")).digest()
        return [base64.urlsafe_b64encode(digest).decode("ascii")]

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
