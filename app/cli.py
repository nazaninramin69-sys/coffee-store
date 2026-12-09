import argparse
import getpass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select

from app.db.session import SessionLocal
from app.models import AuthRateLimitBucket, PhoneOTP, User
from app.security.tokens import hash_password


def create_admin() -> None:
    email = input("Admin email: ").strip().lower()
    full_name = input("Admin full name: ").strip()
    password = getpass.getpass("Admin password (12+ characters): ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters")
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(func.lower(User.email) == email))
        if existing:
            raise SystemExit("A user with this email already exists")
        user = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            is_active=True,
            is_admin=True,
        )
        db.add(user)
        db.commit()
        print(f"Administrator created: {email}")


def cleanup_auth_data() -> None:
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        old_otps = db.execute(
            delete(PhoneOTP).where(PhoneOTP.created_at < now - timedelta(days=30))
        ).rowcount or 0
        old_buckets = db.execute(
            delete(AuthRateLimitBucket).where(
                AuthRateLimitBucket.window_start < now - timedelta(days=2)
            )
        ).rowcount or 0
        db.commit()
    print(f"Removed {old_otps} OTP records and {old_buckets} rate-limit buckets.")


def expire_orders(batch_size=100) -> None:
    from app.services.order_maintenance import expire_sweep
    result = expire_sweep(SessionLocal, batch_size=batch_size)
    print(result)
    if result["skipped"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Coffee Store maintenance commands")
    parser.add_argument("command", choices=["create-admin", "cleanup-auth-data", "expire-orders", "expire-orders-worker"])
    parser.add_argument("--interval-seconds", type=int, default=60, choices=range(10, 3601), metavar="10..3600")
    parser.add_argument("--batch-size", type=int, default=100, choices=range(1, 1001), metavar="1..1000")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin()
    elif args.command == "cleanup-auth-data":
        cleanup_auth_data()
    elif args.command == "expire-orders":
        expire_orders(args.batch_size)
    elif args.command == "expire-orders-worker":
        from app.core.config import get_settings
        from app.core.logging import configure_logging
        from app.services.order_maintenance import run_worker
        settings = get_settings()
        configure_logging(settings.app_env, json_output=settings.log_json)
        try:
            run_worker(SessionLocal, interval_seconds=args.interval_seconds, batch_size=args.batch_size)
        except KeyboardInterrupt:
            print("Expiry worker stopped.")
