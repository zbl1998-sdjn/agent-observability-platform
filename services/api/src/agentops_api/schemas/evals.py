from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

FORBIDDEN_TARGET_HEADERS = {
    "authorization",
    "cookie",
    "proxy-authorization",
    "x-api-key",
    "x-eval-bridge-key",
}


class EvalDatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    version: str = Field(min_length=1, max_length=80)
    metadata: dict = Field(default_factory=dict)


class EvalDatasetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    version: str | None = Field(default=None, min_length=1, max_length=80)
    metadata: dict | None = None


class EvalCaseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    input: dict = Field(default_factory=dict)
    expected_tools: list = Field(default_factory=list)
    expected_arguments: dict = Field(default_factory=dict)
    assertions: list = Field(default_factory=list)


class EvalCaseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=240)
    input: dict | None = None
    expected_tools: list | None = None
    expected_arguments: dict | None = None
    assertions: list | None = None


class EvalDatasetImport(BaseModel):
    dataset: EvalDatasetCreate
    cases: list[EvalCaseCreate] = Field(default_factory=list)


class EvalRunTarget(BaseModel):
    kind: Literal["http", "script"]
    url: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    secret_ref: str | None = Field(default=None, min_length=1, max_length=80)
    command: list[str] | None = None
    timeout_seconds: float = Field(default=30, gt=0, le=300)

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, value: dict[str, str]) -> dict[str, str]:
        for name, header_value in value.items():
            normalized = name.strip().lower()
            if normalized in FORBIDDEN_TARGET_HEADERS:
                raise ValueError(f"Sensitive target header is not allowed: {name}")
            if not normalized or any(char in normalized for char in "\r\n:"):
                raise ValueError("Invalid target header name")
            if "\r" in header_value or "\n" in header_value:
                raise ValueError("Invalid target header value")
        return value


class EvalJudgeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["mock", "openai", "deepseek"] = "mock"
    model: str = "deterministic-v1"
    secret_ref: str | None = Field(default=None, min_length=1, max_length=80)
    base_url: str | None = None
    prompt_template: str | None = None
    timeout_seconds: float = Field(default=30, gt=0, le=300)


class EvalRunCreate(BaseModel):
    dataset_id: str
    target: EvalRunTarget
    judge: EvalJudgeConfig = Field(default_factory=EvalJudgeConfig)
