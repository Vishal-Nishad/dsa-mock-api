from sqlalchemy import text

from dsa_mock_api.database.session import engine


def check_connection():
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT version()")
            )

            print("Database connected successfully!")
            print(result.scalar())

    except Exception as exc:
        print(f"Database connection failed: {exc}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    check_connection()