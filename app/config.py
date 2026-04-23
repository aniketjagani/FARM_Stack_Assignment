from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "document_insights"

    redis_url: str = "redis://localhost:6379"

    rate_limit_max_active: int = 3

    cache_ttl_seconds: int = 86400  # 24 hours

    worker_pool_size: int = 5
    worker_max_retries: int = 3
    worker_retry_base_delay: float = 5.0

    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
