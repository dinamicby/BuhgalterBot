from __future__ import annotations

from dataclasses import dataclass

from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from buhgalterbot.config import Settings
from buhgalterbot.core.services.extractor import ExtractorService
from buhgalterbot.core.services.yadisk import YadiskService


@dataclass
class WorkerContext:
    settings: Settings
    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]
    bot: Bot
    yadisk: YadiskService
    extractor: ExtractorService
