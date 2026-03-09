from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Central Context Management"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"

    # Database
    DATABASE_URL: str

    # Redis
    REDIS_URL: str

    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # GitHub
    GITHUB_TOKEN: str
    GITHUB_ORG: Optional[str] = None
    GITHUB_WEBHOOK_SECRET: Optional[str] = None

    # Anthropic
    ANTHROPIC_API_KEY: str
    ANTHROPIC_MODEL: str = "claude-sonnet-4-5-20250929"

    # Celery
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str
    SYNC_INTERVAL_HOURS: int = 12

    # Repository Management
    REPO_CACHE_DIR: str = "/tmp/repo_cache"
    MAX_REPO_SIZE_MB: int = 500

    # Context Analysis
    MAX_FILE_SIZE_KB: int = 1000
    SKIP_BINARY_FILES: bool = True
    CONTEXT_CHUNK_SIZE: int = 10000

    # Sync mode settings
    FIRST_SYNC_MAX_FILES: int = 100
    FIRST_SYNC_MAX_CHARS_PER_FILE: int = 0  # 0 = no limit (read full file)
    RESYNC_MAX_FILES: int = 30
    RESYNC_MAX_CHARS_PER_FILE: int = 3000

    # CORS
    BACKEND_CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:8000"]

    # Additional config
    MAX_CONCURRENT_SYNCS: int = 3

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # Allow extra fields in .env


settings = Settings()
