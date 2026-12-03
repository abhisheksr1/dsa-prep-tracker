from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
    jwt_secret: str = "dev-only-change-me"
    jwt_expire_days: int = 7
    cors_origins: str = "http://localhost:5173"
    app_url: str = "http://localhost:5173"
    resend_api_key: str = ""
    resend_from: str = "DSA Prep <onboarding@resend.dev>"
    cron_secret: str = "dev-cron-secret"
    scheduler_enabled: bool = True
    signup_rate_limit: int = 5
    signup_rate_window_seconds: int = 3600

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
