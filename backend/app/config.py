from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    """Application runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(str(_BACKEND_ENV_PATH), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    LAYER_MODE: str = "relay"
    LAYER_CHAIN: str = "groq,extra,openrouter"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    EXTRA_OPENAI_API_KEY: str = ""
    EXTRA_OPENAI_MODEL: str = ""
    EXTRA_OPENAI_BASE_URL: str = ""

    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    PROVIDER_TIMEOUT_SECONDS: float = Field(default=12.0, gt=0.0)
    PROVIDER_COOLDOWN_SECONDS: float = Field(default=60.0, ge=0.0)
    ENABLE_PII_MASKING: bool = True
    MAX_CHANGE_LOG_FORWARD: int = Field(default=20, ge=0)
    MAX_REVIEWER_NEW_CONFIRMED: int = Field(default=5, ge=0)
    MAX_REVIEWER_NEW_UNCLEAR: int = Field(default=8, ge=0)

    ALLOWED_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )
    MAX_UPLOAD_BYTES: int = Field(default=15728640, ge=1)
    MAX_ANALYZE_BODY_BYTES: int = Field(default=1048576, ge=1024)
    LLM_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0.0)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_MAX_REQUESTS: int = Field(default=60, ge=1)
    RATE_LIMIT_WINDOW_SECONDS: float = Field(default=60.0, gt=0.0)
    ENABLE_DOCS: bool = True
    ENABLE_HSTS: bool = False

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins, stripping trailing slashes and wildcards."""
        origins: list[str] = []
        for raw_origin in self.ALLOWED_ORIGINS.split(","):
            cleaned = raw_origin.strip().rstrip("/")
            if cleaned and cleaned != "*":
                origins.append(cleaned)
        return origins

    @property
    def layer_chain_list(self) -> list[str]:
        """Parse comma-separated provider execution order into normalized provider names."""
        return [layer.strip().lower() for layer in self.LAYER_CHAIN.split(",") if layer.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings instance."""
    return Settings()
