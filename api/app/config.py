from functools import lru_cache
from typing import Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_KEY = "dev-only-insecure-secret-key-change-me"


class Settings(BaseSettings):
    """Runtime configuration read from environment variables (prefixed with ``LUMEN_``)."""

    model_config = SettingsConfigDict(env_prefix="LUMEN_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://lumen:lumen@localhost:5433/lumen"
    environment: str = "development"
    secret_key: str = DEV_SECRET_KEY
    session_cookie_name: str = "lumen_session"
    session_hours: int = 12
    remembered_session_days: int = 30
    timezone: str = "America/Sao_Paulo"

    pluggy_base_url: str = "https://api.pluggy.ai"
    pluggy_client_id: str = ""
    pluggy_client_secret: str = ""
    # Value Pluggy sends in the custom header configured on the Dashboard webhook.
    pluggy_webhook_header_secret: str = ""
    # Application signing secret (whsec_…) used to verify X-Pluggy-Signature.
    pluggy_webhook_signing_secret: str = ""
    # Show the Sandbox connector in the Connect widget (development only).
    pluggy_include_sandbox: bool = False

    @property
    def is_production(self) -> bool:
        """Whether the app runs in production (secure cookies, real secret required)."""
        return self.environment == "production"

    @model_validator(mode="after")
    def _require_real_secret_in_production(self) -> Self:
        if self.is_production and self.secret_key == DEV_SECRET_KEY:
            raise ValueError("LUMEN_SECRET_KEY must be set in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""
    return Settings()
