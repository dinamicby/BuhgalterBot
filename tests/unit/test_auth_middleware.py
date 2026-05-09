from types import SimpleNamespace

import pytest

from buhgalterbot.bot.middlewares.auth import AuthMiddleware
from buhgalterbot.config import Settings


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "1:abc")
    monkeypatch.setenv("ADMIN_TG_IDS", "111,222")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql+asyncpg://u:p@h/d")
    monkeypatch.setenv("REDIS_URL", "redis://h:6379/0")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("YADISK_TOKEN", "y")
    return Settings()  # type: ignore[call-arg]


async def test_admin_flag_set_for_admin(settings):
    mw = AuthMiddleware(settings)
    captured: dict = {}

    async def handler(event, data):
        captured.update(data)

    await mw(handler, event=SimpleNamespace(),
             data={"event_from_user": SimpleNamespace(id=111)})
    assert captured["is_admin"] is True


async def test_admin_flag_false_for_other(settings):
    mw = AuthMiddleware(settings)
    captured: dict = {}

    async def handler(event, data):
        captured.update(data)

    await mw(handler, event=SimpleNamespace(),
             data={"event_from_user": SimpleNamespace(id=999)})
    assert captured["is_admin"] is False


async def test_admin_flag_false_when_no_user(settings):
    mw = AuthMiddleware(settings)
    captured: dict = {}

    async def handler(event, data):
        captured.update(data)

    await mw(handler, event=SimpleNamespace(), data={"event_from_user": None})
    assert captured["is_admin"] is False
