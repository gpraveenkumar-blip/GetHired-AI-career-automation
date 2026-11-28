"""Provider lifecycle: create, update, rotate keys, test, discover models, delete."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import EncryptionError, get_cipher
from app.core.errors import ConflictError, NotFoundError, ProviderAuthError, ValidationError
from app.llm.connection_tester import test_provider
from app.llm.free_tiers import policy_for
from app.llm.interfaces import ConnectionResult, ModelInfo, ProviderConfig
from app.llm.registry import create_provider, get_spec
from app.llm.model_discovery import discover_models
from app.models.ai import AiModel, AiProvider, UserAiSettings
from app.utils.url_guard import validate_base_url

logger = logging.getLogger("gethired.providers")


class ProviderManager:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- read ------------------------------------------------------------
    async def get_provider(self, provider_id: str, user_id: str, *, allow_app: bool = True) -> AiProvider:
        record = await self.session.get(AiProvider, provider_id)
        if record is None:
            raise NotFoundError("Provider not found")
        if record.scope == "app" and allow_app:
            return record
        if record.user_id != user_id:
            # Same 404 for "not yours" and "does not exist": no data leak.
            raise NotFoundError("Provider not found")
        return record

    async def list_providers(self, user_id: str, *, include_app: bool = True) -> List[AiProvider]:
        conditions = [AiProvider.user_id == user_id]
        if include_app:
            conditions.append(AiProvider.scope == "app")
        stmt = select(AiProvider).where(*[conditions[0] if len(conditions) == 1 else __import__("sqlalchemy").or_(*conditions)])
        result = await self.session.execute(stmt.order_by(AiProvider.created_at))
        return list(result.scalars().unique())

    async def get_settings(self, user_id: str) -> UserAiSettings:
        result = await self.session.execute(select(UserAiSettings).where(UserAiSettings.user_id == user_id))
        settings_row = result.scalar_one_or_none()
        if settings_row is None:
            settings_row = UserAiSettings(user_id=user_id, task_routes={}, preferences={})
            self.session.add(settings_row)
            await self.session.commit()
            await self.session.refresh(settings_row)
        return settings_row

    # -- write -----------------------------------------------------------
    async def create_provider(self, user_id: Optional[str], data, *, scope: str = "user") -> AiProvider:
        spec = get_spec(data.provider_key)
        if scope == "user" and spec.requires_api_key and not data.api_key:
            raise ValidationError(f"{spec.label} requires an API key")
        base_url = data.base_url or spec.default_base_url
        if not base_url:
            raise ValidationError("Base URL is required for this provider")
        base_url = validate_base_url(base_url, is_local_provider=spec.is_local)

        name = (data.name or spec.label).strip()
        existing = await self.session.execute(
            select(AiProvider).where(AiProvider.user_id == user_id, AiProvider.name == name)
        )
        if existing.scalar_one_or_none():
            raise ConflictError(f"You already have a provider named '{name}'")

        encrypted = None
        hint = None
        if data.api_key:
            encrypted = get_cipher().encrypt(data.api_key)
            hint = get_cipher().mask(data.api_key)

        record = AiProvider(
            user_id=user_id,
            scope=scope,
            provider_key=spec.key,
            name=name,
            base_url=base_url,
            api_key_encrypted=encrypted,
            api_key_hint=hint,
            auth_type=data.auth_type or "bearer",
            auth_header=data.auth_header,
            extra_headers=data.extra_headers or {},
            extra_config=data.extra_config or {},
            is_enabled=True if data.is_enabled is None else data.is_enabled,
        )
        self.session.add(record)
        await self.session.flush()

        if data.is_default:
            await self._clear_default(user_id)
            record.is_default = True
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def update_provider(self, record: AiProvider, data) -> AiProvider:
        spec = get_spec(record.provider_key)
        if data.name is not None and data.name != record.name:
            clash = await self.session.execute(
                select(AiProvider).where(
                    AiProvider.user_id == record.user_id,
                    AiProvider.name == data.name,
                    AiProvider.id != record.id,
                )
            )
            if clash.scalar_one_or_none():
                raise ConflictError(f"You already have a provider named '{data.name}'")
            record.name = data.name
        if data.base_url is not None:
            record.base_url = validate_base_url(data.base_url, is_local_provider=spec.is_local)
        if data.auth_type is not None:
            record.auth_type = data.auth_type
        if data.auth_header is not None:
            record.auth_header = data.auth_header
        if data.extra_headers is not None:
            record.extra_headers = data.extra_headers
        if data.extra_config is not None:
            record.extra_config = data.extra_config
        if data.is_enabled is not None:
            record.is_enabled = data.is_enabled
        if data.is_default:
            await self._clear_default(record.user_id)
            record.is_default = True
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def replace_api_key(self, record: AiProvider, api_key: Optional[str]) -> AiProvider:
        """Replace or clear the credential. Old ciphertext is discarded."""
        if api_key:
            record.api_key_encrypted = get_cipher().encrypt(api_key)
            record.api_key_hint = get_cipher().mask(api_key)
        else:
            record.api_key_encrypted = None
            record.api_key_hint = None
        record.last_test_ok = None
        record.last_test_message = None
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def rotate_credential(self, record: AiProvider) -> AiProvider:
        """Re-encrypt with the current primary key after a key rotation."""
        if not record.api_key_encrypted:
            return record
        try:
            record.api_key_encrypted = get_cipher().rotate(record.api_key_encrypted)
        except EncryptionError as exc:
            raise ValidationError(str(exc)) from exc
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def delete_provider(self, record: AiProvider) -> None:
        settings_result = await self.session.execute(
            select(UserAiSettings).where(UserAiSettings.user_id == record.user_id)
        )
        settings_row = settings_result.scalar_one_or_none()
        if settings_row and settings_row.default_provider_id == record.id:
            settings_row.default_provider_id = None
            settings_row.default_model_id = None
        await self.session.delete(record)
        await self.session.commit()

    async def _clear_default(self, user_id: Optional[str]) -> None:
        result = await self.session.execute(
            select(AiProvider).where(AiProvider.user_id == user_id, AiProvider.is_default.is_(True))
        )
        for row in result.scalars():
            row.is_default = False

    # -- runtime ---------------------------------------------------------
    async def build_instance(self, record: AiProvider, transport=None):
        spec = get_spec(record.provider_key)
        api_key = None
        if record.api_key_encrypted:
            try:
                api_key = get_cipher().decrypt(record.api_key_encrypted)
            except EncryptionError as exc:
                raise ProviderAuthError(
                    f"Stored credential for '{record.name}' cannot be decrypted. Replace the API key."
                ) from exc
        config = ProviderConfig(
            provider_key=spec.key,
            base_url=record.base_url or spec.default_base_url,
            api_key=api_key,
            auth_type=record.auth_type or "bearer",
            auth_header=record.auth_header,
            extra_headers={k: str(v) for k, v in (record.extra_headers or {}).items()},
            extra_config=dict(record.extra_config or {}),
        )
        return create_provider(config, transport=transport)

    async def test_connection(self, record: AiProvider, *, deep: bool = False) -> ConnectionResult:
        try:
            provider = await self.build_instance(record)
            result = await test_provider(provider, deep=deep)
        except ProviderAuthError as exc:
            result = ConnectionResult(ok=False, provider=record.provider_key, message=exc.message)
        record.last_tested_at = datetime.now(timezone.utc)
        record.last_test_ok = result.ok
        record.last_test_message = result.message[:500]
        await self.session.commit()
        return result

    async def refresh_models(self, record: AiProvider) -> List[AiModel]:
        provider = await self.build_instance(record)
        models: Sequence[ModelInfo] = discover_models(await provider.list_models())
        if settings.FREE_ONLY:
            policy = policy_for(record.provider_key)
            if policy is not None:
                models = [model for model in models if policy.is_free(model.id)]
        existing_result = await self.session.execute(select(AiModel).where(AiModel.provider_id == record.id))
        existing = {m.model_id: m for m in existing_result.scalars()}
        seen = set()
        for info in models:
            seen.add(info.id)
            row = existing.get(info.id)
            if row is None:
                row = AiModel(provider_id=record.id, model_id=info.id)
                self.session.add(row)
            row.display_name = info.display_name or info.id
            row.context_window = info.context_window
            row.capabilities = info.capabilities or {}
            row.raw = info.raw or {}
            row.is_available = True
        for model_id, row in existing.items():
            if model_id not in seen:
                row.is_available = False
        await self.session.commit()
        result = await self.session.execute(
            select(AiModel).where(AiModel.provider_id == record.id, AiModel.is_available.is_(True))
        )
        return list(result.scalars())
