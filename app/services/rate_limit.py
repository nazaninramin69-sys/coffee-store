import hashlib
import hmac
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import AuthRateLimitBucket


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = max(1, retry_after)
        super().__init__("Too many requests. Please try again later.")


@dataclass(frozen=True)
class RateLimitRule:
    subject: str
    max_attempts: int
    window_seconds: int


def _subject_hash(subject: str, settings: Settings) -> str:
    secret = settings.otp_secret_key
    if not secret or secret.startswith("replace-with"):
        secret = settings.jwt_secret_key
    if not secret or len(secret) < 32 or secret.startswith("replace-with"):
        raise RuntimeError(
            "Configure OTP_SECRET_KEY or JWT_SECRET_KEY with at least 32 characters"
        )
    return hmac.new(secret.encode(), subject.encode(), hashlib.sha256).hexdigest()


def enforce_rate_limits(
    db: Session,
    action: str,
    rules: list[RateLimitRule],
    settings: Settings,
) -> None:
    if not settings.auth_rate_limit_enabled:
        return

    now = datetime.now(timezone.utc)
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        insert_fn = pg_insert
    elif dialect == "sqlite":
        insert_fn = sqlite_insert
    else:
        raise RuntimeError(f"Unsupported database dialect for rate limiting: {dialect}")

    exceeded: list[int] = []
    for rule in rules:
        if rule.max_attempts < 1 or rule.window_seconds < 1:
            raise ValueError("Rate-limit values must be positive")

        window_epoch = math.floor(now.timestamp() / rule.window_seconds) * rule.window_seconds
        window_start = datetime.fromtimestamp(window_epoch, tz=timezone.utc)
        digest = _subject_hash(rule.subject, settings)

        statement = insert_fn(AuthRateLimitBucket).values(
            action=action,
            subject_hash=digest,
            window_start=window_start,
            attempts=1,
        )
        statement = statement.on_conflict_do_update(
            index_elements=["action", "subject_hash", "window_start"],
            set_={"attempts": AuthRateLimitBucket.attempts + 1},
        ).returning(AuthRateLimitBucket.attempts)

        attempts = db.scalar(statement)
        if attempts > rule.max_attempts:
            exceeded.append(max(
                1,
                math.ceil(
                    (window_start + timedelta(seconds=rule.window_seconds) - now).total_seconds()
                ),
            ))

    # Persist every attempted request, including requests that exceed the limit.
    db.commit()

    if exceeded:
        raise RateLimitExceeded(max(exceeded))
