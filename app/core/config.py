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
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_days: int = Field(default=30, ge=1, le=365)
    database_url: str = (
        "postgresql+psycopg://coffee_user:coffee_password@localhost:5432/coffee_store"
    )

    # Phone authentication and one-time passwords.
    otp_secret_key: str | None = None
    otp_length: Literal[6] = 6
    otp_ttl_seconds: int = Field(default=300, ge=30, le=900)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    otp_resend_cooldown_seconds: int = Field(default=60, ge=1, le=900)
    sms_provider: str = "console"

    # Database-backed authentication rate limiting.
    auth_rate_limit_enabled: bool = True
    auth_rate_limit_window_seconds: int = Field(default=900, ge=1, le=86400)

    # Deployment settings. Lists are JSON arrays in environment variables.
    allowed_hosts: list[str] = Field(default_factory=list)
    cors_origins: list[str] = Field(default_factory=list)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=5, ge=0, le=50)
    db_pool_timeout_seconds: int = Field(default=10, ge=1, le=120)
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)
    db_pool_recycle_seconds: int = Field(default=1800, ge=60)
    log_json: bool = False

    # Cart checkout and shipping policy (integer Toman).
    checkout_warehouse_code: str = "MAIN"
    shipping_base_toman: int = Field(default=50000, ge=0)
    shipping_per_kg_toman: int = Field(default=20000, ge=0)
    free_shipping_threshold_toman: int = Field(default=5000000, ge=0)

    # Payment simulation is opt-in and never allowed in production.
    payment_provider: Literal["disabled", "mock"] = "disabled"
    payment_mock_secret: str | None = None
    order_payment_ttl_minutes: int = Field(default=30, ge=1, le=1440)

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in {"production", "prod"}

    def validate_deployment(self) -> None:
        """Fail closed at process startup; never include secret values in errors."""
        from sqlalchemy.engine import make_url
        from urllib.parse import urlsplit

        if self.app_env.strip().lower() not in {"development", "dev", "test", "production", "prod"}:
            raise RuntimeError("Invalid APP_ENV")
        if not self.is_production:
            return
        errors = []
        if self.debug:
            errors.append("DEBUG must be false")
        for name, value in (("JWT_SECRET_KEY", self.jwt_secret_key), ("OTP_SECRET_KEY", self.otp_secret_key)):
            if not value or len(value) < 32 or value.lower().startswith(("replace-with", "your_", "change-me", "test-")):
                errors.append(f"{name} must be a non-placeholder random secret of at least 32 characters")
        if self.jwt_secret_key == self.otp_secret_key:
            errors.append("JWT and OTP secrets must differ")
        if not self.auth_rate_limit_enabled:
            errors.append("AUTH_RATE_LIMIT_ENABLED must be true")
        if self.payment_provider != "disabled" or self.sms_provider != "disabled":
            errors.append("Real adapters unavailable; PAYMENT_PROVIDER and SMS_PROVIDER must be disabled")
        if not self.allowed_hosts or any("*" in host or "/" in host or not host.strip() for host in self.allowed_hosts):
            errors.append("ALLOWED_HOSTS must contain explicit hostnames")
        for origin in self.cors_origins:
            try:
                parsed = urlsplit(origin)
                valid = parsed.scheme == "https" and parsed.hostname and not parsed.path and not parsed.query and not parsed.fragment and not parsed.username and "*" not in origin
            except ValueError:
                valid = False
            if not valid:
                errors.append("CORS_ORIGINS must contain explicit HTTPS origins")
                break
        try:
            url = make_url(self.database_url)
            if (url.get_backend_name() != "postgresql" or not url.host or not url.database or not url.username
                    or url.username == "postgres" or not url.password or len(url.password) < 16
                    or url.password.lower().startswith(("coffee_password", "replace-with", "change-me", "your_"))):
                errors.append("DATABASE_URL must use a dedicated PostgreSQL account and strong password")
        except Exception:
            errors.append("Invalid DATABASE_URL")
        if errors:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(errors))

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
