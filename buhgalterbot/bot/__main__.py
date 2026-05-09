from __future__ import annotations

import asyncio

import structlog
from arq import create_pool
from arq.connections import RedisSettings as _ArqRedisSettings
from redis.asyncio import Redis

from buhgalterbot.bot.app import (
    build_bot,
    build_dispatcher,
    register_handlers,
    register_middlewares,
)
from buhgalterbot.config import Settings
from buhgalterbot.core.db import build_engine, build_session_factory
from buhgalterbot.core.logging import configure_logging
from buhgalterbot.core.services.active_company import ActiveCompanyService
from buhgalterbot.core.services.yadisk import YadiskService


async def main() -> None:
    settings = Settings()
    configure_logging(level=settings.log_level)
    log = structlog.get_logger("bot")

    engine = build_engine(
        settings.postgres_dsn.get_secret_value(), pool_size=settings.pg_pool_bot
    )
    session_factory = build_session_factory(engine)
    redis = Redis.from_url(settings.redis_url.get_secret_value(), decode_responses=True)
    bot = build_bot(settings)
    dp = build_dispatcher(settings, redis)

    active_company_svc = ActiveCompanyService(redis)
    arq = await create_pool(_ArqRedisSettings.from_dsn(settings.redis_url.get_secret_value()))
    yadisk_svc = YadiskService(
        token=settings.yadisk_token.get_secret_value(),
        base_path=settings.yadisk_base_path,
    )

    register_middlewares(dp, settings, session_factory, redis)
    register_handlers(dp)

    log.info("bot.starting", admin_ids=settings.admin_tg_ids)
    try:
        await dp.start_polling(
            bot,
            settings=settings,
            active_company_svc=active_company_svc,
            arq=arq,
            yadisk=yadisk_svc,
        )
    finally:
        await arq.aclose()
        await yadisk_svc.close()
        await bot.session.close()
        await redis.aclose()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
