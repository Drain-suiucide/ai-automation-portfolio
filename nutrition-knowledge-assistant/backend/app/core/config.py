from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, case_sensitive=True, extra="ignore")

    database_url: SecretStr = Field(validation_alias="DATABASE_URL")
    embedding_model: str = Field(default="", validation_alias="EMBEDDING_MODEL")
    embedding_dimensions: int | None = Field(default=None, validation_alias="EMBEDDING_DIMENSIONS")
    environment: str = Field(default="development", validation_alias="APP_ENV")

    @field_validator("embedding_dimensions")
    @classmethod
    def validate_embedding_dimensions(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("EMBEDDING_DIMENSIONS must be positive when set")
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw:
            raise ValueError("DATABASE_URL must be a non-empty PostgreSQL URL")
        if not raw.startswith(("postgresql://", "postgresql+psycopg://")):
            raise ValueError("DATABASE_URL must use PostgreSQL with the psycopg driver")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
