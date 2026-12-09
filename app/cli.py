import argparse
import getpass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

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
        existing = db.scalar(select(User).where(User.email.ilike(email)))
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


def expire_orders() -> None:
    from app.services.payment import PaymentService
    with SessionLocal() as db:
        result = PaymentService(db).expire()
    print(result)
    if result["skipped_order_ids"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Coffee Store maintenance commands")
    parser.add_argument("command", choices=["create-admin", "cleanup-auth-data", "expire-orders"])
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin()
    elif args.command == "cleanup-auth-data":
        cleanup_auth_data()
    elif args.command == "expire-orders":
        expire_orders()
