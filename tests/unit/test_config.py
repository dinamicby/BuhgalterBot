import pytest
from pydantic import ValidationError

from buhgalterbot.config import Settings


def test_settings_loads_minimum_required(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "1:abc")
    monkeypatch.setenv("ADMIN_TG_IDS", "111,222")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("REDIS_URL", "redis://h:6379/0")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("YADISK_TOKEN", "y")

    s = Settings()  # type: ignore[call-arg]

    assert s.bot_token.get_secret_value() == "1:abc"
    assert s.admin_tg_ids == [111, 222]
    assert s.gemini_model == "gemini-2.5-flash"
    assert s.fsm_ttl_seconds == 86400
    assert s.user_upload_rate_limit == "10/min"
    assert s.tz == "Europe/Minsk"
    assert s.scheduler_enabled is True
    assert s.yadisk_quota_warn_percent == 80


def test_settings_fails_without_required(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env in tmp_path
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("ADMIN_TG_IDS", raising=False)
    monkeypatch.delenv("POSTGRES_DSN", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("YADISK_TOKEN", raising=False)
    with pytest.raises(ValidationError):
        Settings()  # type: ignore[call-arg]
