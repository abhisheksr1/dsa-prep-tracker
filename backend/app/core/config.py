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
    login_rate_limit: int = 10
    login_rate_window_seconds: int = 900
    # 0 ignores X-Forwarded-For. 1 trusts the rightmost address, which a single
    # reverse proxy appends. The production image sets this to 1.
    trusted_proxy_hops: int = 0
    expose_api_docs: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


_PLACEHOLDER_SECRETS = {
    "",
    "dev-only-change-me",
    "dev-only-change-me-to-a-long-random-string",
    "dev-cron-secret",
    "test-cron-secret",
    "test-secret-key-with-32-bytes-min",
    "changeme",
}


def require_production_secrets(settings: Settings) -> None:
    """SQLite is the local and test database. Postgres must not boot with a known secret."""
    if settings.database_url.startswith("sqlite"):
        return
    problems: list[str] = []
    if settings.jwt_secret.strip() in _PLACEHOLDER_SECRETS or len(settings.jwt_secret) < 32:
        problems.append("JWT_SECRET")
    if settings.cron_secret.strip() in _PLACEHOLDER_SECRETS or len(settings.cron_secret) < 16:
        problems.append("CRON_SECRET")
    if problems:
        names = " and ".join(problems)
        raise RuntimeError(
            f"Refusing to start: set a long random {names}. Placeholder secrets are not accepted for Postgres."
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
