from functools import lru_cache
from pathlib import Path
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_title: str = "Cehpoint Helpdesk"
    database_url: str = "sqlite:///./helpdesk.db"
    low_confidence_threshold: float = Field(default=0.60, ge=0.0, le=1.0)
    max_subject_length: int = Field(default=200, ge=1)
    max_message_length: int = Field(default=5000, ge=1)

    sla_high_hours: float = Field(default=1.0, gt=0.0)
    sla_medium_hours: float = Field(default=4.0, gt=0.0)
    sla_low_hours: float = Field(default=24.0, gt=0.0)
    sla_due_soon_ratio: float = Field(default=0.25, gt=0.0, le=1.0)

    # Public ticket rate limiting
    public_ticket_rate_limit: int = Field(default=5, ge=1)
    public_ticket_rate_window_seconds: int = Field(default=600, ge=1)

    # Session authentication settings
    session_ttl_hours: int = Field(default=12, ge=1, le=168)
    session_cookie_name: str = "helpdesk_session"
    session_cookie_secure: bool = False

    # Development/demo seed user settings (hashed in SQLite; never use in production)
    demo_admin_username: str = "admin"
    demo_admin_password: str = "AdminDemo!2026"
    demo_agent_username: str = "agent"
    demo_agent_password: str = "AgentDemo!2026"

    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-20b"
    groq_timeout_seconds: float = Field(default=15.0, gt=0.0, le=120.0)

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("groq_api_key", mode="before")
    @classmethod
    def normalize_groq_api_key(cls, value):
        if value is None:
            return None
        if isinstance(value, SecretStr):
            cleaned = value.get_secret_value().strip()
            return SecretStr(cleaned) if cleaned else None
        if isinstance(value, str):
            cleaned = value.strip()
            return SecretStr(cleaned) if cleaned else None
        return value

    @field_validator("groq_model")
    @classmethod
    def validate_groq_model(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or "openai/gpt-oss-20b"

    @property
    def has_groq_api_key(self) -> bool:
        """Return True when a non-empty Groq API key is configured."""
        return (
            self.groq_api_key is not None
            and bool(self.groq_api_key.get_secret_value().strip())
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
