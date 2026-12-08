"""Application configuration management using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Centralized configuration loaded from environment variables and .env."""

    APP_NAME: str = "AI-Powered Inventory and Supply Chain Management Assistant"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'inventory_assistant.db').as_posix()}"
    VECTOR_MEMORY_PATH: str = (BASE_DIR / "vector_memory_store.json").as_posix()

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = ""

    DEFAULT_SERVICE_LEVEL: float = 0.95
    DEFAULT_HOLDING_COST_RATE: float = 0.22
    DEFAULT_ORDERING_COST: float = 75.0
    HIGH_VALUE_APPROVAL_THRESHOLD: float = 5000.0
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a clean list."""
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return origins or ["*"]

    @property
    def has_llm_key(self) -> bool:
        """Return True if a non-placeholder OpenAI-compatible API key is configured."""
        key = (self.OPENAI_API_KEY or "").strip()
        return bool(key) and not key.startswith("sk-your") and key != "your-api-key"


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
