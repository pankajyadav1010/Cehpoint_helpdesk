from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_title: str = "Cehpoint Helpdesk"
    database_url: str = "sqlite:///./helpdesk.db"
    low_confidence_threshold: float = Field(default=0.60, ge=0.0, le=1.0)
    max_subject_length: int = Field(default=200, ge=1)
    max_message_length: int = Field(default=5000, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
