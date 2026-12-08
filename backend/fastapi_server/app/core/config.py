from functools import lru_cache
from typing import List, Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# ponytail: the in-process ML code reads EMOTION_PREDICTOR_TYPE / TOPIC_MODELER_TYPE /
# ALLOW_EXTERNAL_LLM from os.environ, so .env must still be exported. Remove once the
# ML service owns its own config (Phase 4).
load_dotenv()

# Placeholder secrets that have shipped in this repo; never valid in production.
KNOWN_DEFAULT_SECRETS = {
    "your-secret-key-change-this-in-production",
    "your-secret-key-here",
    "your-super-secret-key-change-in-production",
    "your-super-secret-key",
    "change-me",
}
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """Single source of runtime configuration. Nothing else reads os.environ."""

    # hide_input_in_errors: validation errors must never echo secrets/passwords into logs
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    env: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"

    # JWT
    secret_key: str = "your-secret-key-change-this-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Database
    db_user: str = "postgres"
    db_password: str = "postgres"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "mood_journal"

    # ML inference client (ADR-001: "http" in prod, "inprocess" transitional fallback)
    ml_mode: Literal["inprocess", "http"] = "inprocess"
    ml_service_url: str = "http://ml-service:8001"
    ml_internal_token: str = ""
    ml_timeout_seconds: float = 10.0
    ml_max_retries: int = 2

    # Comma-separated list of allowed CORS origins
    cors_origins: str = (
        "http://localhost:3000,http://localhost:8080,"
        "http://127.0.0.1:3000,http://127.0.0.1:8080,http://10.0.2.2:8000"
    )
    # Set True behind a trusted reverse proxy (e.g. Coolify/Traefik) so rate limiting uses X-Forwarded-For
    trust_proxy_headers: bool = False

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _reject_weak_secret_in_prod(self):
        if self.env == "prod" and (
            self.secret_key in KNOWN_DEFAULT_SECRETS or len(self.secret_key) < MIN_SECRET_LENGTH
        ):
            raise ValueError(
                f"SECRET_KEY is a default or shorter than {MIN_SECRET_LENGTH} characters; "
                "refusing to start with ENV=prod"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
