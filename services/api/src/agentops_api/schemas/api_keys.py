from pydantic import BaseModel, Field


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    scopes: dict[str, bool] = Field(default_factory=lambda: {"traces:write": True})
