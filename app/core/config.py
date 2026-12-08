from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Coffee Store"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    admin_api_key: str | None = None
    database_url: str = (
        "postgresql+psycopg://coffee_user:coffee_password@localhost:5432/coffee_store"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
