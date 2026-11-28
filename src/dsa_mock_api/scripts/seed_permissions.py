
from sqlalchemy import select

from dsa_mock_api.database.session import SessionLocal
from dsa_mock_api.database.models import AuthGroup, AuthPermission


ROLE_PERMISSIONS = {
    "USER": {
        ("questions", "read"),
        ("topics", "read"),
        ("mocks", "create"),
        ("mocks", "read"),
        ("attempts", "create"),
        ("attempts", "read"),
        ("progress", "read"),
    },
    "ADMIN": {
        ("questions", "create"),
        ("questions", "read"),
        ("questions", "update"),
        ("questions", "delete"),
        ("topics", "create"),
        ("topics", "read"),
        ("topics", "update"),
        ("topics", "delete"),
        ("users", "read"),
        ("mocks", "read"),
        ("attempts", "read"),
        ("mocks", "create"),
        ("attempts", "create"),
        ("progress", "read"),
    },
}


def seed_permissions():
    db = SessionLocal()

    try:
        for role, permissions in ROLE_PERMISSIONS.items():

            # Find existing group
            group = db.scalar(
                select(AuthGroup).where(AuthGroup.role == role)
            )

            # Create group if it doesn't exist
            if group is None:
                group = AuthGroup(
                    role=role,
                    description=f"{role.title()} role",
                )
                db.add(group)
                db.flush()

                print(f"Created group: {role}")

            # Fetch existing permissions
            existing_permissions = set(
                db.execute(
                    select(
                        AuthPermission.resource,
                        AuthPermission.action,
                    ).where(
                        AuthPermission.group_id == group.id
                    )
                ).all()
            )

            # Insert missing permissions
            for resource, action in permissions:
                permission_key = (resource, action)

                if permission_key not in existing_permissions:
                    permission = AuthPermission(
                        group_id=group.id,
                        resource=resource,
                        action=action,
                    )
                    db.add(permission)

                    print(
                        f"Added permission: "
                        f"{role} -> {resource}:{action}"
                    )

        db.commit()
        print("\nAuthorization seed completed successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_permissions()
