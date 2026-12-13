from pydantic import computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_INSECURE_SECRET = "insecure_dev_secret_key_change_in_production_32bytes_minimum"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # General App Settings
    PROJECT_NAME: str = "LearnMate AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["*"]

    # Security & Tokens
    SECRET_KEY: str = _DEFAULT_INSECURE_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Rate Limiting & Caching (Redis)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT_PER_MINUTE: int = 120
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_AI_PER_MINUTE: int = 30
    CACHE_ENABLED: bool = True
    CACHE_TTL_SECONDS: int = 120

    # Background Worker Scheduler
    BACKGROUND_WORKER_ENABLED: bool = True
    WORKER_INTERVAL_SECONDS: int = 3600

    # MySQL Database Settings
    MYSQL_SERVER: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "learnmate_user"
    MYSQL_PASSWORD: str = "learnmate_password"
    MYSQL_DB: str = "learnmate_db"

    # Redis Settings
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # AI Provider Settings
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"

    @computed_field
    @property
    def ASYNC_DATABASE_URL(self) -> str:
        return (
            f"mysql+aiomysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_SERVER}:{self.MYSQL_PORT}/{self.MYSQL_DB}?charset=utf8mb4"
        )

    @computed_field
    @property
    def SYNC_DATABASE_URL(self) -> str:
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_SERVER}:{self.MYSQL_PORT}/{self.MYSQL_DB}?charset=utf8mb4"
        )

    @computed_field
    @property
    def REDIS_URL(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        """Enforce safe secret and CORS configuration outside dev/test environments."""
        if self.ENVIRONMENT.lower() in {"production", "prod"}:
            if self.SECRET_KEY == _DEFAULT_INSECURE_SECRET or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "Production ENVIRONMENT requires a unique SECRET_KEY of at least 32 characters."
                )
            if "*" in self.CORS_ORIGINS:
                raise ValueError(
                    "Production ENVIRONMENT does not allow wildcard '*' in CORS_ORIGINS."
                )
        return self


settings = Settings()
