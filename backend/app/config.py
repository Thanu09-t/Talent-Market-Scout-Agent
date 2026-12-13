"""Application configuration using Pydantic Settings."""

from functools import lru_cache
import os
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def _default_database_url() -> str:
    env_db = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if env_db:
        if env_db.startswith("postgres://"):
            return env_db.replace("postgres://", "postgresql://", 1)
        return env_db
    if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
        return "sqlite:////tmp/talent_scout.db"
    return f"sqlite:///{(BASE_DIR / 'data' / 'talent_scout.db').as_posix()}"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and .env files."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM configuration
    llm_provider: Literal["gemini", "openai", "ollama", "deterministic"] = "gemini"
    llm_model: str = "gemini-2.5-flash"
    llm_temperature: float = 0.1
    llm_timeout_seconds: int = 45
    llm_max_retries: int = 2
    gemini_api_key: str = ""
    google_api_key: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    # Database
    database_url: str = _default_database_url()

    # Data sources
    default_source_mode: Literal["auto", "live_only", "sample_only"] = "auto"
    http_timeout_seconds: float = 15.0
    http_max_retries: int = 2
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_default_country: str = "in"

    # App server
    app_env: str = "development"
    log_level: str = "INFO"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def is_vercel(self) -> bool:
        return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def effective_gemini_key(self) -> str:
        return self.gemini_api_key or self.google_api_key

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "gemini":
            return bool(self.effective_gemini_key)
        if self.llm_provider == "openai":
            return bool(self.openai_api_key)
        if self.llm_provider == "ollama":
            return True
        return False

    @property
    def sqlite_data_dir(self) -> Path:
        if self.is_vercel:
            return Path("/tmp")
        data_dir = BASE_DIR / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.sqlite_data_dir
    return settings
