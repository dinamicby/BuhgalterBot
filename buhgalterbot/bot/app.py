from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.redis import RedisStorage
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from buhgalterbot.bot.middlewares.auth import AuthMiddleware
from buhgalterbot.bot.middlewares.rate_limit import UploadRateLimitMiddleware
from buhgalterbot.bot.middlewares.session import SessionMiddleware
from buhgalterbot.config import Settings


def build_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode="HTML"),
    )


def build_dispatcher(settings: Settings, redis: Redis) -> Dispatcher:
    storage = RedisStorage(
        redis=redis,
        state_ttl=settings.fsm_ttl_seconds,
        data_ttl=settings.fsm_ttl_seconds,
    )
    return Dispatcher(storage=storage)


def register_middlewares(
    dp: Dispatcher,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
    redis: Redis,
) -> None:
    auth = AuthMiddleware(settings)
    sess = SessionMiddleware(session_factory)
    rate = UploadRateLimitMiddleware(redis, limit_per_minute=10)
    for observer in (dp.message, dp.callback_query, dp.my_chat_member):
        observer.middleware(auth)
        observer.middleware(sess)
    dp.message.middleware(rate)


def register_handlers(dp: Dispatcher) -> None:
    from buhgalterbot.bot.handlers import common as common_handler
    from buhgalterbot.bot.handlers import company_switch
    from buhgalterbot.bot.handlers import documents as documents_handler
    from buhgalterbot.bot.handlers import start as start_handler
    from buhgalterbot.bot.handlers import upload as upload_handler
    from buhgalterbot.bot.handlers.admin import companies as admin_companies
    from buhgalterbot.bot.handlers.admin import counterparties as admin_cp
    from buhgalterbot.bot.handlers.admin import users as admin_users

    dp.include_router(start_handler.router)
    dp.include_router(common_handler.router)
    dp.include_router(company_switch.router)
    dp.include_router(upload_handler.router)
    dp.include_router(documents_handler.router)
    dp.include_router(admin_companies.router)
    dp.include_router(admin_cp.router)
    dp.include_router(admin_users.router)
