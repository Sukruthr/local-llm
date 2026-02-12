"""Application configuration loaded from environment variables."""

import json
from functools import lru_cache
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the gateway."""

    model_config = SettingsConfigDict(
        env_prefix="LLM_GATEWAY_",
        extra="ignore",
        enable_decoding=False,
    )

    ollama_base_url: str = "http://127.0.0.1:11434"
    port: int = 8000
    log_level: str = "info"
    request_timeout_seconds: float = 120.0
    api_keys: tuple[str, ...] = ()
    rate_limit: str = "60/minute"

    @field_validator("api_keys", mode="before")
    @classmethod
    def parse_api_keys(cls, value: Any) -> Any:
        """Support API keys as CSV or JSON array values."""

        if value is None:
            return ()

        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return ()

            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError:
                    parsed = None
                if isinstance(parsed, list):
                    return tuple(str(item).strip() for item in parsed if str(item).strip())

            return tuple(part.strip() for part in raw.split(",") if part.strip())

        if isinstance(value, (list, tuple, set)):
            return tuple(str(item).strip() for item in value if str(item).strip())

        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""

    return Settings()
