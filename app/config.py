from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    bot_token: str
    database_url: str
    admin_chat_id: int

    storage_mode: str = "local"
    minio_endpoint: str | None = None
    minio_access_key: str | None = None
    minio_secret_key: str | None = None
    minio_bucket: str = "bot-uploads"
    minio_secure: bool = False

    upload_dir: str = "./uploads"
    reservation_minutes: int = 30
    rate_limit_per_second: float = 1.0


settings = Settings()
