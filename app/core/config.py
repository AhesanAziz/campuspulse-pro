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


@lru_cache
def get_settings() -> Settings:
    return Settings()
