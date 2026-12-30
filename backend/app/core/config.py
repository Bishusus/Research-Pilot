"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the ResearchPilot API.

    Values come from environment variables (or a local ``.env`` file).
    No credentials are ever hardcoded in application code.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "ResearchPilot API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://researchpilot:researchpilot@localhost:5432/researchpilot"
    db_echo: bool = False
    # Only used by tests/local demos with SQLite. Production relies on Alembic migrations.
    auto_create_tables: bool = False

    # OpenRouter / LLM
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str = "openai/gpt-4o-mini"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_timeout_seconds: float = 120.0
    openrouter_max_tokens: int = 3500
    openrouter_max_retries: int = 3
    openrouter_temperature: float = 0.2
    # Free routers can pick reasoning models that spend the whole output budget on
    # hidden reasoning. Keep reasoning off unless explicitly enabled.
    openrouter_reasoning_enabled: bool = False
    # Optional attribution headers recommended by OpenRouter.
    openrouter_app_title: str = "ResearchPilot"
    openrouter_app_url: str = "http://localhost:5173"

    # Tavily search
    tavily_api_key: SecretStr | None = None
    tavily_base_url: str = "https://api.tavily.com"
    tavily_search_depth: str = "advanced"
    tavily_timeout_seconds: float = 30.0
    search_max_results_per_query: int = 5
    search_max_concurrency: int = 4

    # Scraper
    scrape_max_concurrency: int = 6
    scrape_timeout_seconds: float = 12.0
    scrape_max_content_chars: int = 8000

    # Evidence pipeline, coverage loop and report quality evaluation
    verification_min_content_chars: int = 120
    evidence_max_items_per_source: int = 4
    evidence_max_sources_per_batch: int = 4
    coverage_min_evidence_per_question: int = 2
    coverage_max_additional_rounds: int = 1
    report_max_revisions: int = 2
    report_quality_threshold: float = 65.0

    # Resilience
    http_max_retries: int = 3
    retry_base_delay_seconds: float = 0.8
    workflow_recover_on_startup: bool = True

    # HTTP / CORS
    frontend_url: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_per_minute: int = 180

    # SSE
    sse_keepalive_seconds: float = 15.0

    @field_validator("frontend_url")
    @classmethod
    def _strip_frontend_urls(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origins(self) -> list[str]:
        origins = [origin.strip().rstrip("/") for origin in self.frontend_url.split(",") if origin.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def openrouter_key(self) -> str:
        return self.openrouter_api_key.get_secret_value().strip() if self.openrouter_api_key else ""

    @property
    def tavily_key(self) -> str:
        return self.tavily_api_key.get_secret_value().strip() if self.tavily_api_key else ""

    @property
    def llm_configured(self) -> bool:
        return bool(self.openrouter_key)

    @property
    def search_configured(self) -> bool:
        return bool(self.tavily_key)

    @property
    def async_database_url(self) -> str:
        """Return a SQLAlchemy async URL for asyncpg/aiosqlite."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://") :]
        if url.startswith("postgresql+psycopg://"):
            return "postgresql+asyncpg://" + url[len("postgresql+psycopg://") :]
        return url

    @property
    def sync_database_url(self) -> str:
        """Return a synchronous URL usable by Alembic (psycopg 3)."""
        url = self.async_database_url
        if url.startswith("postgresql+asyncpg://"):
            return "postgresql+psycopg://" + url[len("postgresql+asyncpg://") :]
        if url.startswith("sqlite+aiosqlite://"):
            return "sqlite://" + url[len("sqlite+aiosqlite://") :]
        return url

    @property
    def checkpointer_url(self) -> str:
        """LangGraph's Postgres checkpointer expects a libpq URL (psycopg)."""
        url = self.async_database_url
        if url.startswith("postgresql+asyncpg://"):
            return "postgresql://" + url[len("postgresql+asyncpg://") :]
        return url

    @property
    def is_postgres(self) -> bool:
        return self.async_database_url.startswith("postgresql")

    def public_config(self) -> dict[str, object]:
        """Non-secret configuration snapshot for the health endpoint."""
        return {
            "app": self.app_name,
            "environment": self.app_env,
            "model": self.openrouter_model,
            "llm_configured": self.llm_configured,
            "search_configured": self.search_configured,
            "database": "postgresql" if self.is_postgres else "sqlite",
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
