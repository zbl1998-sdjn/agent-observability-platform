import hmac
from hashlib import sha256
from secrets import token_urlsafe

from agentops_api.core.config import get_settings


def hash_api_key(api_key: str) -> str:
    pepper = get_settings().api_key_hash_pepper.encode("utf-8")
    return hmac.new(pepper, api_key.encode("utf-8"), sha256).hexdigest()


def legacy_hash_api_key(api_key: str) -> str:
    return sha256(api_key.encode("utf-8")).hexdigest()


def api_key_prefix(api_key: str) -> str:
    return api_key[:12]


def generate_api_key() -> str:
    return f"ak_live_{token_urlsafe(24)}"
