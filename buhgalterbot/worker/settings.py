from __future__ import annotations

from typing import Any, ClassVar

from arq.connections import RedisSettings

from buhgalterbot.bot.app import build_bot
from buhgalterbot.config import Settings
from buhgalterbot.core.db import build_engine, build_session_factory
from buhgalterbot.core.logging import configure_logging
from buhgalterbot.core.services.extractor import ExtractorService
from buhgalterbot.core.services.gemini_extractor import GeminiExtractor
from buhgalterbot.core.services.yadisk import YadiskService
from buhgalterbot.worker.context import WorkerContext
from buhgalterbot.worker.tasks.generate_xlsx import generate_xlsx
from buhgalterbot.worker.tasks.generate_zip import generate_zip
from buhgalterbot.worker.tasks.process_document import process_document


async def on_startup(ctx: dict[str, Any]) -> None:
    settings = Settings()
    configure_logging(level=settings.log_level)
    engine = build_engine(
        settings.postgres_dsn.get_secret_value(),
        pool_size=settings.pg_pool_worker,
    )
    session_factory = build_session_factory(engine)
    bot = build_bot(settings)
    yadisk = YadiskService(
        token=settings.yadisk_token.get_secret_value(),
        base_path=settings.yadisk_base_path,
    )
    gemini = GeminiExtractor(
        api_key=settings.gemini_api_key.get_secret_value(),
        model=settings.gemini_model,
        max_rpm=settings.gemini_max_rpm,
        max_tpm=settings.gemini_max_tpm,
    )
    extractor = ExtractorService(gemini)
    ctx["wctx"] = WorkerContext(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        bot=bot,
        yadisk=yadisk,
        extractor=extractor,
    )

    if settings.scheduler_enabled:
        from buhgalterbot.worker.scheduler import start_scheduler
        ctx["scheduler"] = await start_scheduler(ctx["wctx"])


async def on_shutdown(ctx: dict[str, Any]) -> None:
    wctx: WorkerContext = ctx["wctx"]
    sch = ctx.get("scheduler")
    if sch is not None:
        sch.shutdown(wait=False)
    await wctx.bot.session.close()
    await wctx.yadisk.close()
    await wctx.engine.dispose()


def _redis_settings() -> RedisSettings:
    s = Settings()
    return RedisSettings.from_dsn(s.redis_url.get_secret_value())


class WorkerSettings:
    functions: ClassVar[list[object]] = [process_document, generate_xlsx, generate_zip]
    on_startup = staticmethod(on_startup)
    on_shutdown = staticmethod(on_shutdown)
    queue_name = "arq:queue:default"
    max_jobs = 4
    job_timeout = 300
    redis_settings = _redis_settings()
