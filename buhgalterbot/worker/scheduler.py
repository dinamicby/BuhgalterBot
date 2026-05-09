from __future__ import annotations

from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler


async def start_scheduler(wctx: Any) -> AsyncIOScheduler:
    """Placeholder until M3 wires real cron jobs (reminders, etc)."""
    sch = AsyncIOScheduler(timezone=wctx.settings.tz)
    sch.start()
    return sch
