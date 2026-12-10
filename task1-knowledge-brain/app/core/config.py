from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: str = "development"
    DEMO_MODE: bool = True
    LOCAL_DEMO_AUTH_TOKEN: str = "local-dev-token"

    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL_PRIMARY: str = "claude-sonnet-4-20250514"
    CLAUDE_MODEL_FAST: str = "claude-haiku-4-20250514"
    CLAUDE_MODEL_VISION: str = "claude-sonnet-4-20250514"

    EMBEDDING_PROVIDER: str = "local_tfidf"
    EMBEDDING_DIM: int = 384
    OPENAI_API_KEY: str = ""

    DATABASE_URL: str = "sqlite:///./data/task1_knowledge.db"

    SITEMAP_URL: str = "https://support.brilliantdirectories.com/support/sitemap.xml"
    CRAWL_CONCURRENCY: int = 2
    CRAWL_DELAY_SECONDS: float = 0.5
    CRAWL_MAX_ARTICLES: int = 50
    CRAWL_TIMEOUT_SECONDS: float = 15.0
    DAILY_REFRESH_ENABLED: bool = True

    @property
    def is_demo_mode(self) -> bool:
        return self.DEMO_MODE or not bool(self.ANTHROPIC_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
