"""Background task abstraction: eager (in-process) or ARQ (Redis worker)."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.generation import BackgroundTask

logger = logging.getLogger("gethired.tasks")


async def create_task(db: AsyncSession, *, user_id: str, task_type: str,
                      payload: Optional[Dict[str, Any]] = None) -> BackgroundTask:
    row = BackgroundTask(user_id=user_id, task_type=task_type, status="queued",
                         payload=payload or {}, progress=0)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def submit(db: AsyncSession, *, user_id: str, task_type: str,
                 payload: Dict[str, Any], handler) -> BackgroundTask:
    """Create the task row and run or enqueue it.

    eager mode: awaited inline (still recorded, still cancellable/failable).
    arq mode:   enqueued for app.tasks.worker.
    """
    row = await create_task(db, user_id=user_id, task_type=task_type, payload=payload)
    if settings.TASK_MODE == "arq":
        try:
            from arq import create_pool
            from arq.connections import RedisSettings

            pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
            job = await pool.enqueue_job("run_background_task", row.id)
            row.external_id = getattr(job, "job_id", None)
            await db.commit()
            return row
        except Exception as exc:  # redis unavailable -> run inline rather than lose the work
            logger.warning("ARQ enqueue failed (%s); running inline", exc.__class__.__name__)
    row.status = "running"
    row.progress = 10
    await db.commit()
    try:
        await handler(db, row)
        row.status = "completed"
        row.progress = 100
    except Exception as exc:
        row.status = "failed"
        row.error = str(getattr(exc, "message", exc))[:1000]
    await db.commit()
    await db.refresh(row)
    return row


async def get_task(db: AsyncSession, user_id: str, task_id: str) -> Optional[BackgroundTask]:
    row = await db.get(BackgroundTask, task_id)
    if row is None or row.user_id != user_id:
        return None
    return row
