from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.types import User as TgUser

from buhgalterbot.config import Settings


class AuthMiddleware(BaseMiddleware):
    """Adds 'is_admin' bool to handler data based on settings.admin_tg_ids."""

    def __init__(self, settings: Settings) -> None:
        self._admin_ids = set(settings.admin_tg_ids)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user: TgUser | None = data.get("event_from_user")
        data["is_admin"] = bool(tg_user and tg_user.id in self._admin_ids)
        return await handler(event, data)
