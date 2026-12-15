from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = (BACKEND_DIR / "nexus_hrms_dev.db").as_posix()
DEFAULT_UPLOAD_DIR = (BACKEND_DIR / "uploads").as_posix()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    ENV: str = "development"
    APP_NAME: str = "NEXUS HRMS"
    APP_VERSION: str = "0.1.0-phase1"
    API_V1_PREFIX: str = "/api/v1"
    ENABLE_DEMO_MODE: bool = False

    DATABASE_URL: str = f"sqlite+pysqlite:///{DEFAULT_SQLITE_PATH}"
    UPLOAD_DIR: str = DEFAULT_UPLOAD_DIR
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB
    DB_ECHO: bool = False

    REDIS_URL: str = ""
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    JWT_SECRET_KEY: str = "dev-only-change-this-32-byte-minimum-secret-key-nexus-hrms"
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "nexus-hrms"
    JWT_AUDIENCE: str = "nexus-hrms-api"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    MFA_CHALLENGE_EXPIRE_MINUTES: int = 5
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    OTP_EXPIRE_MINUTES: int = 5

    MFA_ENCRYPTION_KEY: str = "dev-only-change-this-fernet-or-32-byte-key-nexus-hrms!!"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_postgres_url(cls, value: str) -> str:
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+psycopg://", 1)
            if value.startswith("postgresql://"):
                return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3010",
            "http://127.0.0.1:3010",
        ]
    )

    RATE_LIMIT_AUTH_PER_MINUTE: int = 40
    RATE_LIMIT_API_PER_MINUTE: int = 300

    # Default org security policies (overridable per organization in organizations.security_policy)
    DEFAULT_MAX_FAILED_ATTEMPTS: int = 5
    DEFAULT_LOCKOUT_MINUTES: int = 15
    DEFAULT_PASSWORD_EXPIRY_DAYS: int = 90
    DEFAULT_PASSWORD_HISTORY_COUNT: int = 5
    DEFAULT_SESSION_TTL_MINUTES: int = 480

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, value):
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                import json
                return json.loads(raw)
            return [item.strip() for item in raw.split(",") if item.strip()]
        return value

    @property
    def is_development(self) -> bool:
        return self.ENV.lower() in {"dev", "development", "local"}

    @property
    def is_demo_enabled(self) -> bool:
        return self.is_development and self.ENABLE_DEMO_MODE


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
