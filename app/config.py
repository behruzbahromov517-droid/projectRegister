from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = ""
    admin_ids: str = ""
    database_url: str = "sqlite+aiosqlite:///./data/tabrik.db"
    redis_url: str | None = None
    auto_create_schema: bool = True
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    tts_provider: str = "edge"
    tts_model: str = "tts-1"
    tts_voice: str = "nova"
    payment_provider_token: str = ""
    premium_price_minor: int = 49900
    premium_currency: str = "UZS"
    premium_days: int = 30
    public_base_url: str = ""
    web_host: str = "0.0.0.0"
    web_port: int = 8000
    timezone: str = "Asia/Tashkent"
    media_dir: Path = Path("data/media")
    log_level: str = "INFO"
    free_daily_limit: int = 5

    @property
    def admins(self) -> set[int]:
        return {int(value.strip()) for value in self.admin_ids.split(",") if value.strip().isdigit()}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
