"""Application configuration loaded from environment variables and .env."""

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings validated at startup."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: str = "dev"
    DATABASE_URL: str
    TEST_DATABASE_URL: str
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    CORS_ALLOWED_ORIGINS: str = "http://localhost:5173"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    LOG_LEVEL: str = "INFO"

    @model_validator(mode="after")
    def validate_jwt_secret_for_environment(self) -> "Settings":
        """Require a 32+ character JWT_SECRET outside dev and test environments."""
        if self.ENVIRONMENT not in {"dev", "test"} and len(self.JWT_SECRET) < 32:
            raise ValueError(
                "JWT_SECRET must be set and at least 32 characters when "
                "ENVIRONMENT is not 'dev' or 'test'."
            )
        return self


def get_settings() -> Settings:
    """FastAPI dependency returning validated application settings."""
    return Settings()
