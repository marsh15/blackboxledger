from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Blackbox Ledger"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(
        default="postgresql+psycopg://blackbox:blackbox@localhost:5432/blackboxledger"
    )
    redis_url: str = "redis://localhost:6379/0"
    redis_ingestion_stream: str = "blackbox:inference_logs"
    redis_ingestion_group: str = "blackbox:ingestion_workers"
    redis_ingestion_dead_letter_stream: str = "blackbox:inference_logs:dead_letter"
    redis_claim_idle_ms: int = 5000
    redis_max_delivery_attempts: int = 3

    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    openrouter_api_key: str | None = None
    openrouter_model: str = "openrouter/free"
    default_provider: str = "openrouter"
    allow_mock_llm: bool = True
    llm_timeout_seconds: int = 60
    max_context_messages: int = 10
    telemetry_preview_chars: int = 500
    ingestion_url: str = "http://localhost:8000/api/v1/ingest/inference-log"
    ingestion_api_key: str = "local-ingestion-key"

    backend_cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
