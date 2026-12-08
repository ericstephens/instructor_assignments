"""
Create an admin user, or promote an existing user to admin.

Usage:
    python -m src.api.create_admin --email admin@example.com

The password is read from ADMIN_PASSWORD, or prompted for if unset.
Uses DATABASE_URL (see src/db/config.py).
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

from src.db.config import SessionLocal
from src.db.models import User, UserRole
from src.api.auth import hash_password


def create_admin(db, email: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(
            email=email, hashed_password=hash_password(password),
            role=UserRole.ADMIN, is_verified=True,
        )
        db.add(user)
    else:
        user.role = UserRole.ADMIN
        user.hashed_password = hash_password(password)
        user.is_active = True
        user.is_verified = True
    db.commit()
    db.refresh(user)
    return user


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--email", required=True)
    args = parser.parse_args(argv)

    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if len(password) < 8:
        print("Password must be at least 8 characters.", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        user = create_admin(db, args.email, password)
    finally:
        db.close()
    print(f"Admin ready: {user.email} (id={user.id})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
