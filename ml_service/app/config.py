from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the stateless ML inference service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    env: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"

    # Shared secret for internal API/worker <-> ml-service calls.
    # Required in prod; optional in dev/test.
    internal_token: str = ""

    # Inference model selection
    emotion_predictor_type: str = "bert"
    topic_modeler_type: str = "gensim"
    allow_external_llm: bool = False

    # Model version labels stamped onto persisted analysis results
    emotion_model_version: str = "1"
    topic_model_version: str = "1"

    @property
    def model_version(self) -> str:
        return (
            f"emotion={self.emotion_predictor_type}@{self.emotion_model_version};"
            f"topic={self.topic_modeler_type}@{self.topic_model_version}"
        )

    @model_validator(mode="after")
    def _require_internal_token_in_prod(self):
        if self.env == "prod" and len(self.internal_token) < 16:
            raise ValueError("INTERNAL_TOKEN (>=16 chars) is required when ENV=prod")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
