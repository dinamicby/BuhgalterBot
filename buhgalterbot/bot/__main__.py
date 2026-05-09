from __future__ import annotations

import asyncio

import structlog
from redis.asyncio import Redis

from buhgalterbot.bot.app import build_bot, build_dispatcher
from buhgalterbot.config import Settings
from buhgalterbot.core.logging import configure_logging


async def main() -> None:
    settings = Settings()
    configure_logging(level=settings.log_level)
    log = structlog.get_logger("bot")

    redis = Redis.from_url(settings.redis_url.get_secret_value(), decode_responses=True)
    bot = build_bot(settings)
    dp = build_dispatcher(settings, redis)

    log.info("bot.starting", admin_ids=settings.admin_tg_ids)
    try:
        await dp.start_polling(bot, settings=settings)
    finally:
        await bot.session.close()
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(main())
