"""Create the first admin account (or turn an existing account into an admin).

Sign-up can never create an admin, so the first one is made here, once:

    cd backend
    python -m scripts.create_admin admin@example.com "Admin Name"

You are asked for a password (not shown while typing). If the account already
exists it is promoted to admin and its password is left alone.

After that, sign in at /admin/login and manage every other account from the
admin panel.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
from datetime import datetime, timezone

from app.core.security import hash_password
from app.db.mongo import close_mongo_connection, connect_to_mongo, get_users_collection


async def _create(email: str, name: str, password: str | None) -> int:
    normalised = email.strip().lower()
    await connect_to_mongo()
    try:
        users = get_users_collection()
        existing = await users.find_one({"email": normalised}, projection={"role": 1})
        if existing is not None:
            await users.update_one({"_id": existing["_id"]}, {"$set": {"role": "admin", "is_active": True}})
            print(f"{normalised} already existed and is now an admin. Its password was not changed.")
            return 0

        secret = password or getpass.getpass("Password for the new admin (at least 8 characters): ")
        if len(secret) < 8:
            print("The password must be at least 8 characters.", file=sys.stderr)
            return 1
        await users.insert_one(
            {
                "full_name": name.strip() or "Administrator",
                "email": normalised,
                "password_hash": hash_password(secret),
                "role": "admin",
                "is_active": True,
                "created_at": datetime.now(timezone.utc),
            }
        )
        print(f"Admin account created: {normalised}. Sign in at /admin/login.")
        return 0
    finally:
        await close_mongo_connection()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the first admin account.")
    parser.add_argument("email")
    parser.add_argument("name", nargs="?", default="Administrator")
    parser.add_argument("--password", help="Avoid: it stays in your shell history. Omit to be asked.")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_create(args.email, args.name, args.password)))


if __name__ == "__main__":
    main()
