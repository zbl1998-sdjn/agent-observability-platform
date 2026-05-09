import re
from collections.abc import Mapping
from typing import Any

from agentops_api.core.config import get_settings

REDACTED_VALUE = "[REDACTED]"

SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "password",
    "secret",
    "token",
    "access_token",
    "refresh_token",
}

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
BEARER_RE = re.compile(r"(?i)\b(bearer\s+)[a-z0-9._~+/\-=]+")
API_KEY_RE = re.compile(r"\b(ak_live|sk|pk)_[a-zA-Z0-9_\-]{8,}\b")


def redact_data(value: Any) -> Any:
    if not get_settings().redaction_enabled:
        return value
    return _redact(value)


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: REDACTED_VALUE if _is_sensitive_key(str(key)) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, tuple):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        return _redact_string(value)
    return value


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return normalized in SENSITIVE_KEYS or normalized.endswith("_token")


def _redact_string(value: str) -> str:
    value = EMAIL_RE.sub(REDACTED_VALUE, value)
    value = BEARER_RE.sub(r"\1" + REDACTED_VALUE, value)
    return API_KEY_RE.sub(REDACTED_VALUE, value)
