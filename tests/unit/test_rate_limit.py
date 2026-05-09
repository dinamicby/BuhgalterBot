from types import SimpleNamespace
from unittest.mock import AsyncMock

from buhgalterbot.bot.middlewares.rate_limit import UploadRateLimitMiddleware


def _msg(with_doc: bool = True):
    return SimpleNamespace(
        document=SimpleNamespace() if with_doc else None,
        photo=None,
        from_user=SimpleNamespace(id=42),
        answer=AsyncMock(),
    )


async def test_under_limit_passes():
    redis = SimpleNamespace(
        incr=AsyncMock(return_value=1), expire=AsyncMock(),
    )
    mw = UploadRateLimitMiddleware(redis, limit_per_minute=3)  # type: ignore[arg-type]
    handler = AsyncMock(return_value="ok")
    result = await mw(handler, _msg(), {})
    assert result == "ok"


async def test_over_limit_blocks():
    redis = SimpleNamespace(
        incr=AsyncMock(return_value=4), expire=AsyncMock(),
    )
    mw = UploadRateLimitMiddleware(redis, limit_per_minute=3)  # type: ignore[arg-type]
    handler = AsyncMock(return_value="ok")
    msg = _msg()
    result = await mw(handler, msg, {})
    assert result is None
    handler.assert_not_awaited()
    msg.answer.assert_awaited_once()


async def test_non_file_message_passes_unconditionally():
    redis = SimpleNamespace(
        incr=AsyncMock(return_value=999), expire=AsyncMock(),
    )
    mw = UploadRateLimitMiddleware(redis, limit_per_minute=3)  # type: ignore[arg-type]
    handler = AsyncMock(return_value="ok")
    result = await mw(handler, _msg(with_doc=False), {})
    assert result == "ok"
