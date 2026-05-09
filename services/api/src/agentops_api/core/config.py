from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://agentops:agentops@localhost:55432/agentops"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    max_request_body_bytes: int = 2_097_152
    redaction_enabled: bool = True
    deployment_environment: str = "development"
    trace_retention_days: int = 30
    idempotency_retention_hours: int = 24
    max_trace_query_window_days: int = 31
    worker_retention_interval_seconds: int = 3_600
    api_key_hash_pepper: str = "agentops-development-pepper-change-me"
    eval_script_targets_enabled: bool = False
    eval_script_command_allowlist: str = ""
    eval_http_target_allowlist: str = ""
    eval_http_target_secret_refs_json: str = ""
    eval_judge_secret_refs_json: str = ""
    eval_execution_backend: str = "durable_queue"
    eval_job_max_attempts: int = 3
    eval_job_timeout_seconds: int = 1_800
    eval_job_retry_delay_seconds: int = 30
    eval_job_stale_after_seconds: int = 1_900
    demo_eval_report_enabled: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
