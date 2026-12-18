
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Tech Arena API"
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dsa_mock"
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    # A login lasts this long, counted from sign-in: refreshing the access token does
    # not extend it. After it ends the user has to sign in again.
    REFRESH_TOKEN_EXPIRE_HOURS: int = 6
    REFRESH_TOKEN_COOKIE_SECURE: bool = False
    # Comma-separated browser origins allowed to call the API directly. When the
    # deployed frontend reaches the API through its /api proxy, this is not used.
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_API_URL: str = "https://api.groq.com/openai/v1/chat/completions"
    GROQ_TIMEOUT_SECONDS: float = 60.0
    # gpt-oss is a reasoning model: reasoning tokens count against max_tokens.
    GROQ_MAX_TOKENS: int = 3000
    GROQ_REASONING_EFFORT: str = "low"

    # Jina Reader renders JavaScript-heavy / bot-protected pages (e.g. LeetCode)
    # into plain text. Works without a key (~20 req/min); a free key raises it.
    JINA_READER_URL: str = "https://r.jina.ai/"
    JINA_API_KEY: str | None = None
    # Public mirror of LeetCode statements, by problem number. Tried before
    # LeetCode itself, whose Cloudflare often blocks the reader. "" disables it.
    LEETCODE_MIRROR_URL: str = "https://leetcode.doocs.org/en/lc/{number}/"
    # Page text sent to Groq is capped to stay under Groq's free-tier
    # tokens-per-minute limit (8K TPM for gpt-oss-120b).
    # Keeps the Groq request (page + prompt + answer) under the free tier's
    # 8K tokens a minute; larger requests are refused with HTTP 413.
    QUESTION_IMPORT_MAX_PAGE_CHARS: int = 9000
    # After a failed automatic import, wait this long before retrying on open.
    QUESTION_IMPORT_RETRY_COOLDOWN_SECONDS: int = 600

    # AI coach (dashboard overview, AI sessions). Same free Groq key.
    # A small fast model for short texts. It has its own free quota, so the
    # importer's gpt-oss-120b quota is left alone.
    COACH_MODEL: str = "openai/gpt-oss-20b"
    # Code review needs a model that reads code well.
    COACH_REVIEW_MODEL: str = "openai/gpt-oss-120b"
    COACH_TIMEOUT_SECONDS: float = 25.0
    # AI sessions a user can start in any 24 hours.
    COACH_DAILY_SESSION_LIMIT: int = 3
    COACH_HINTS_PER_QUESTION: int = 3
    COACH_REVIEWS_PER_QUESTION: int = 3
    # AI chat and Algo Talk follow-ups (fast model), and quizzes and algorithm
    # explanations (accuracy matters more; explanations are cached for all).
    COACH_CHAT_MODEL: str = "openai/gpt-oss-20b"
    COACH_QUIZ_MODEL: str = "openai/gpt-oss-120b"
    COACH_CHAT_DAILY_LIMIT: int = 100
    COACH_QUIZ_DAILY_LIMIT: int = 10
    # Minimum time between two manual refreshes of the dashboard overview.
    COACH_INSIGHT_REFRESH_COOLDOWN_SECONDS: int = 120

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
