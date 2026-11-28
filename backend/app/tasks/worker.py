"""ARQ worker entrypoint: `arq app.tasks.worker.WorkerSettings`."""
from __future__ import annotations

import logging

from arq.connections import RedisSettings

from app.core.config import settings
from app.core.logging import configure_logging
from app.database.session import get_session_factory
from app.models.generation import BackgroundTask
from app.tasks.handlers import get_handler

logger = logging.getLogger("gethired.worker")


async def run_background_task(ctx, task_id: str) -> None:
    session_factory = get_session_factory()
    async with session_factory() as db:
        task = await db.get(BackgroundTask, task_id)
        if task is None:
            logger.warning("task %s not found", task_id)
            return
        task.status = "running"
        task.progress = 10
        await db.commit()
        try:
            await get_handler(task.task_type)(db, task)
            task.status = "completed"
            task.progress = 100
        except Exception as exc:
            task.status = "failed"
            task.error = str(getattr(exc, "message", exc))[:1000]
            logger.exception("task %s failed", task_id)
        await db.commit()


async def startup(ctx) -> None:
    configure_logging()


class WorkerSettings:
    functions = [run_background_task]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    on_startup = startup
    max_tries = 3
    job_timeout = 300
    keep_result = 3600
