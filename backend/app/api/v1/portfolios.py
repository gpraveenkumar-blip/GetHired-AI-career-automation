from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError
from app.database.session import get_db
from app.generation.portfolio_pipeline import PortfolioGenerationService
from app.models.generation import GeneratedPortfolio
from app.models.user import User
from app.schemas.common import Page
from app.schemas.generation import PortfolioGenerateRequest, PortfolioRead
from app.services import profile_service

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


@router.post("/generate", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED)
async def generate_portfolio(payload: PortfolioGenerateRequest, db: AsyncSession = Depends(get_db),
                             user: User = Depends(get_current_user)):
    profile = await profile_service.require_current_profile(db, user.id)
    service = PortfolioGenerationService(db)
    row = await service.generate(user.id, profile, payload)
    return PortfolioRead.model_validate(row)


@router.get("", response_model=Page[PortfolioRead])
async def list_portfolios(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                          db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    total = (await db.execute(
        select(func.count(GeneratedPortfolio.id)).where(GeneratedPortfolio.user_id == user.id)
    )).scalar_one()
    result = await db.execute(
        select(GeneratedPortfolio).where(GeneratedPortfolio.user_id == user.id)
        .order_by(GeneratedPortfolio.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    return Page(items=[PortfolioRead.model_validate(r) for r in result.scalars()], total=total,
                page=page, page_size=page_size, pages=max(1, (total + page_size - 1) // page_size))


async def _get_owned(db: AsyncSession, user_id: str, portfolio_id: str) -> GeneratedPortfolio:
    row = await db.get(GeneratedPortfolio, portfolio_id)
    if row is None or row.user_id != user_id:
        raise NotFoundError("Portfolio not found")
    return row


@router.get("/{portfolio_id}", response_model=PortfolioRead)
async def get_portfolio(portfolio_id: str, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    return PortfolioRead.model_validate(await _get_owned(db, user.id, portfolio_id))


@router.get("/{portfolio_id}/preview", response_class=HTMLResponse)
async def preview_portfolio(portfolio_id: str, db: AsyncSession = Depends(get_db),
                            user: User = Depends(get_current_user)):
    row = await _get_owned(db, user.id, portfolio_id)
    if not row.html_path or not Path(row.html_path).exists():
        raise NotFoundError("Portfolio preview is not available")
    return HTMLResponse(content=Path(row.html_path).read_text(encoding="utf-8"))


@router.get("/{portfolio_id}/download")
async def download_portfolio(portfolio_id: str, db: AsyncSession = Depends(get_db),
                             user: User = Depends(get_current_user)):
    row = await _get_owned(db, user.id, portfolio_id)
    if not row.zip_path or not Path(row.zip_path).exists():
        raise NotFoundError("Portfolio archive is not available")
    return FileResponse(row.zip_path, filename=f"portfolio_{row.id}.zip", media_type="application/zip")


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_portfolio(portfolio_id: str, db: AsyncSession = Depends(get_db),
                           user: User = Depends(get_current_user)):
    row = await _get_owned(db, user.id, portfolio_id)
    await db.delete(row)
    await db.commit()
    return None
