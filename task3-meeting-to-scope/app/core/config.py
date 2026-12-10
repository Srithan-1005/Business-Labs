from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: str = "development"
    DEMO_MODE: bool = True
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL_PRIMARY: str = "claude-sonnet-4-20250514"
    CLAUDE_MODEL_FAST: str = "claude-haiku-4-20250514"

    DATABASE_URL: str = "sqlite:///./data/task3_meetings.db"
    TASK1_API_URL: str = "http://localhost:8001"

    HOURLY_RATE_USD: Optional[float] = None
    CURRENCY: str = "USD"
    MAX_TRANSCRIPT_CHARS: int = 120000

    @property
    def is_demo_mode(self) -> bool:
        return self.DEMO_MODE or not bool(self.ANTHROPIC_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
