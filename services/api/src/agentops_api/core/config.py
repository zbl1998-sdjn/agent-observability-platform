from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://agentops:agentops@localhost:55432/agentops"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    demo_project_api_key: str = "dev_project_key"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
