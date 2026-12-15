"""Grant the ADMIN role to an existing user account.

Usage: python -m dsa_mock_api.scripts.make_admin user@example.com
"""

import argparse

from sqlalchemy import select

from dsa_mock_api.database.models import AuthGroup, AuthMembership, AuthUser
from dsa_mock_api.database.session import SessionLocal


def make_admin(email: str) -> None:
    normalized_email = email.strip().lower()
    if not normalized_email:
        raise ValueError("An email address is required")

    with SessionLocal() as db:
        user = db.scalar(select(AuthUser).where(AuthUser.email == normalized_email))
        if user is None:
            raise ValueError(f"No account found for {normalized_email!r}. Register first.")

        admin_group = db.scalar(select(AuthGroup).where(AuthGroup.role == "ADMIN"))
        if admin_group is None:
            raise RuntimeError("ADMIN role does not exist. Run seed_permissions first.")

        membership = db.scalar(
            select(AuthMembership).where(
                AuthMembership.user_id == user.id,
                AuthMembership.group_id == admin_group.id,
            )
        )
        if membership is not None:
            print(f"{normalized_email} already has ADMIN access.")
            return

        db.add(AuthMembership(user_id=user.id, group_id=admin_group.id))
        db.commit()
        print(f"Granted ADMIN access to {normalized_email}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Grant ADMIN access to an existing user")
    parser.add_argument("email", help="Email address of the existing account")
    args = parser.parse_args()
    make_admin(args.email)


if __name__ == "__main__":
    main()
