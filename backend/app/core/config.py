from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SQL-EvalForge"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "change-this-to-a-secure-random-hex-string-in-production"
    FERNET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/evalforge"

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    OPENROUTER_API_KEY: str = ""
    GROQ_API_KEY: str = ""

    SANDBOX_TIMEOUT_SECONDS: float = 5.0
    SANDBOX_MAX_ROWS: int = 1000
    BENCHMARK_DB_DIR: str = "./datasets/dbs"

    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
