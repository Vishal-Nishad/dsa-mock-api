
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "DSA Mock API"
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dsa_mock"
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_TOKEN_COOKIE_SECURE: bool = False

    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_API_URL: str = "https://api.groq.com/openai/v1/chat/completions"
    GROQ_TIMEOUT_SECONDS: float = 60.0

    ONLINECOMPILER_API_KEY: str | None = None
    ONLINECOMPILER_REQUEST_TIMEOUT_SECONDS: float = 65.0
    ONLINECOMPILER_TIME_LIMIT_SECONDS: float = 2.0
    ONLINECOMPILER_MAX_TESTS_PER_REQUEST: int = 32

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
