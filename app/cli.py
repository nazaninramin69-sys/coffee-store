import argparse
import getpass

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import User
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Coffee Store maintenance commands")
    parser.add_argument("command", choices=["create-admin"])
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin()
