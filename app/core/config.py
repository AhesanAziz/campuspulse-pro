from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CampusPulse Pro"
    database_url: str = "postgresql+asyncpg://campuspulse:campuspulse@localhost:5432/campuspulse"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "dev-only-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    public_base_url: str = "http://localhost:8000"
    enqueue_jobs: bool = True

    # ML triage
    embedding_backend: str = "e5-small"  # or "minilm", or "hashing" (offline, tests)
    model_dir: str = "models"
    # Duplicate detection: cosine similarity needed to call a new report a
    # duplicate of an earlier one in the same building, within the window.
    # Values come from `python -m ml.evaluate` (best dev-split F1 for e5-small);
    # each embedding model needs its own thresholds.
    dup_threshold_same_location: float = 0.85
    dup_threshold_same_building: float = 0.925
    dup_window_hours: int = 72


@lru_cache
def get_settings() -> Settings:
    return Settings()
