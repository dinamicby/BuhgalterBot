from collections.abc import Callable
from typing import Any

from pydantic import SecretStr
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict
from pydantic_settings.sources.providers.env import EnvSettingsSource


class _CommaListEnvSource(EnvSettingsSource):
    """EnvSettingsSource that falls back to comma-split when JSON decode fails for list fields."""

    def prepare_field_value(
        self,
        field_name: str,
        field: Any,
        value: Any,
        value_is_complex: bool,
    ) -> Any:
        # If the field is annotated as list[X] and the raw value is a comma-separated string,
        # convert it to a JSON array before the base class attempts json.loads.
        if isinstance(value, str) and self.field_is_complex(field):
            import json

            try:
                json.loads(value)
            except (ValueError, TypeError):
                # Not valid JSON — try comma-separated split
                from typing import get_args, get_origin

                ann = field.annotation
                if get_origin(ann) is list:
                    inner = get_args(ann)
                    if inner and inner[0] is int:
                        parts = [p.strip() for p in value.split(",") if p.strip()]
                        value = json.dumps([int(p) for p in parts])
        return super().prepare_field_value(field_name, field, value, value_is_complex)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Telegram
    bot_token: SecretStr
    admin_tg_ids: list[int]
    user_upload_rate_limit: str = "10/min"

    # Postgres
    postgres_dsn: SecretStr
    pg_pool_bot: int = 10
    pg_pool_worker: int = 5

    # Redis
    redis_url: SecretStr
    fsm_ttl_seconds: int = 86400

    # Gemini (Paid tier)
    gemini_api_key: SecretStr
    gemini_model: str = "gemini-2.5-flash"
    gemini_max_rpm: int = 300
    gemini_max_tpm: int = 1_000_000

    # Yandex Disk
    yadisk_token: SecretStr
    yadisk_base_path: str = "/BuhgalterBot"
    yadisk_quota_warn_percent: int = 80

    # Worker
    worker_concurrency: int = 4
    scheduler_enabled: bool = True

    # Misc
    tz: str = "Europe/Minsk"
    log_level: str = "INFO"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Replace EnvSettingsSource with our comma-aware subclass
        return (
            init_settings,
            _CommaListEnvSource(settings_cls),
            dotenv_settings,
            file_secret_settings,
        )

    @property
    def is_admin(self) -> Callable[[int], bool]:
        ids = set(self.admin_tg_ids)
        return lambda tg_id: tg_id in ids
