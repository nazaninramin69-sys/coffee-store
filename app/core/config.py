from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Coffee Store"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    database_url: str = (
        "postgresql+psycopg://coffee_user:coffee_password@localhost:5432/coffee_store"
    )

    # Phone authentication and one-time passwords.
    otp_secret_key: str | None = None
    otp_length: Literal[6] = 6
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    sms_provider: str = "console"

    # Database-backed authentication rate limiting.
    auth_rate_limit_enabled: bool = True

    # Cart checkout and shipping policy (integer Toman).
    checkout_warehouse_code: str = "MAIN"
    shipping_base_toman: int = Field(default=50000, ge=0)
    shipping_per_kg_toman: int = Field(default=20000, ge=0)
    free_shipping_threshold_toman: int = Field(default=5000000, ge=0)

    # Payment simulation is opt-in and never allowed in production.
    payment_provider: Literal["disabled", "mock"] = "disabled"
    payment_mock_secret: str | None = None
    order_payment_ttl_minutes: int = Field(default=30, ge=1, le=1440)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
