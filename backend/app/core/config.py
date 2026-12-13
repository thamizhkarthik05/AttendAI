"""Pydantic Settings configuration for AttendAI V3 backend."""

from functools import lru_cache
import os
from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_default_env_file() -> Path:
    """Return the private backend.env path under LOCALAPPDATA."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        return Path(local_app_data) / "AttendAI" / "backend.env"
    return Path.home() / ".attendai" / "backend.env"


class Settings(BaseSettings):
    """Application settings loaded from %LOCALAPPDATA%\\AttendAI\\backend.env."""

    model_config = SettingsConfigDict(
        env_file=str(get_default_env_file()),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AttendAI"
    APP_VERSION: str = "3.0.0-alpha.1"
    APP_ENV: str = "development"
    APP_TIMEZONE: str = "Asia/Kolkata"
    FRONTEND_URL: str = "http://localhost:5173"

    MONGODB_URI: SecretStr = Field(default=SecretStr(""))
    MONGODB_DATABASE: str = "attendai"

    JWT_SECRET_KEY: SecretStr = Field(default=SecretStr(""))
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    TEMP_PASSWORD_EXPIRE_HOURS: int = 24

    EMAIL_PROVIDER: str = "smtp"
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USE_TLS: bool = True
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: SecretStr = Field(default=SecretStr(""))
    EMAIL_FROM: str = ""
    EMAIL_FROM_NAME: str = "AttendAI Administration"

    DEFAULT_ATTENDANCE_DURATION: int = 15
    MINIMUM_ATTENDANCE_PERCENTAGE: int = 75

    BIOMETRIC_STORAGE_PATH: str = ""
    PRIVATE_CONFIG_PATH: str = ""

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def resolved_biometric_path(self) -> Path:
        if self.BIOMETRIC_STORAGE_PATH.strip():
            return Path(self.BIOMETRIC_STORAGE_PATH)
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        base = Path(local_app_data) / "AttendAI" if local_app_data else Path.home() / ".attendai"
        return base / "biometrics"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
