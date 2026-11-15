from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    ENVIRONMENT: str = "development"
    PROJECT_NAME: str = "RealGen CRM"
    API_V1_PREFIX: str = "/api/v1"

    # Security & JWT
    JWT_SECRET: str = "dev-realgen-super-secret-key-change-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Supabase PostgreSQL in production; SQLite is used for a no-credential local demo.
    DATABASE_URL: str = Field(
        default="sqlite:///./realgen.db",
        validation_alias=AliasChoices("DATABASE_URI", "DATABASE_URL"),
    )

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # CORS & Cookies
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    COOKIE_DOMAIN: str | None = None
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # AI Service
    ANTHROPIC_API_KEY: str = ""
    AI_MODEL_NAME: str = "claude-3-5-sonnet-20241022"
    LLM_PROVIDER: str = "fake"

    # Messaging Service
    MESSAGING_PROVIDER: str = "fake"  # fake or whatsapp_cloud
    WHATSAPP_API_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_VERIFY_TOKEN: str = "realgen-verify-token-dev"
    WHATSAPP_APP_SECRET: str = ""


settings = Settings()
