"""Shared API dependencies."""
from __future__ import annotations

from typing import Optional

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Authentication required")
    payload = decode_access_token(credentials.credentials)
    user = await db.get(User, str(payload["sub"]))
    if user is None or not user.is_active:
        raise AuthenticationError("User account is not active")
    request.state.user_id = user.id
    return user


async def get_current_superuser(user: User = Depends(get_current_user)) -> User:
    if not user.is_superuser:
        raise PermissionDeniedError("Administrator access required")
    return user


async def get_owned_or_404(db: AsyncSession, model, object_id: str, user_id: str, label: str = "Resource"):
    from app.core.errors import NotFoundError

    row = await db.get(model, object_id)
    if row is None or getattr(row, "user_id", None) != user_id:
        raise NotFoundError(f"{label} not found")
    return row
