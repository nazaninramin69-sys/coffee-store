import pytest

from app.core.config import Settings
from app.services.rate_limit import (
    RateLimitExceeded,
    RateLimitRule,
    enforce_rate_limits,
)


def test_database_rate_limit_allows_limit_then_blocks(db_session):
    settings = Settings(
        jwt_secret_key="test-secret-key-for-coffee-store-auth-123456",
        auth_rate_limit_enabled=True,
    )
    rule = RateLimitRule(
        subject="phone:+989123456789",
        max_attempts=1,
        window_seconds=900,
    )

    enforce_rate_limits(db_session, "test-login", [rule], settings)

    with pytest.raises(RateLimitExceeded):
        enforce_rate_limits(db_session, "test-login", [rule], settings)


def test_rate_limit_can_be_disabled(db_session):
    settings = Settings(
        jwt_secret_key="test-secret-key-for-coffee-store-auth-123456",
        auth_rate_limit_enabled=False,
    )
    rule = RateLimitRule(subject="ip:127.0.0.1", max_attempts=1, window_seconds=60)

    enforce_rate_limits(db_session, "test-disabled", [rule], settings)
    enforce_rate_limits(db_session, "test-disabled", [rule], settings)
