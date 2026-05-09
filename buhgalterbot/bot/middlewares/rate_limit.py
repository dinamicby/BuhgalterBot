from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from redis.asyncio import Redis


class UploadRateLimitMiddleware(BaseMiddleware):
    """Limit how many file uploads per minute per user.

    Applies only to Message events that have document or photo content.
    Sliding window via Redis: key rl:upload:{tg_id}, INCR + EXPIRE 60s.
    """

    def __init__(self, redis: Redis, limit_per_minute: int = 10) -> None:
        self._redis = redis
        self._limit = limit_per_minute

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not hasattr(event, "document") or not hasattr(event, "photo"):
            return await handler(event, data)
        if not (getattr(event, "document", None) or getattr(event, "photo", None)):
            return await handler(event, data)
        if not getattr(event, "from_user", None):
            return await handler(event, data)
        # At this point event is duck-type compatible with Message.
        msg: Message = event  # type: ignore[assignment]
        key = f"rl:upload:{msg.from_user.id}"  # type: ignore[union-attr]
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, 60)
        if count > self._limit:
            await msg.answer(
                "⏸ Слишком много файлов подряд. Попробуйте через минуту."
            )
            return None
        return await handler(event, data)
