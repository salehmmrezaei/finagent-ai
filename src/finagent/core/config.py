
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


# We should never hardcode infrastructure configuration throughout our application.
# Pydantic Settings allows us to load configuration from environment variables and .env files.
class Settings(BaseSettings):
    app_env: str = "development"
    aws_region: str = "eu-south-1"

    database_url: str

    cognito_user_pool_id: str = ""
    cognito_client_id: str = ""
    cognito_issuer: str = ""
    cognito_domain: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
