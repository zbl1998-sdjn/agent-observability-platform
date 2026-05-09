from conftest import AUTH_HEADERS
from fastapi.testclient import TestClient
from sqlalchemy import select

from agentops_api.db.models import AuditLog
from agentops_api.db.session import SessionLocal
from agentops_api.main import create_app


def test_api_key_management_create_list_and_revoke() -> None:
    client = TestClient(create_app())

    create_response = client.post(
        "/v1/api-keys",
        json={"name": "SDK key", "scopes": {"traces:write": True}},
        headers=AUTH_HEADERS,
    )

    assert create_response.status_code == 201
    created = create_response.json()
    assert created["key"].startswith("ak_live_")
    assert created["key_prefix"] == created["key"][:12]
    assert created["name"] == "SDK key"
    assert created["revoked_at"] is None

    list_response = client.get("/v1/api-keys", headers=AUTH_HEADERS)
    assert list_response.status_code == 200
    assert any(item["id"] == created["id"] for item in list_response.json()["items"])
    assert all("key" not in item for item in list_response.json()["items"])

    revoke_response = client.post(
        f"/v1/api-keys/{created['id']}/revoke",
        headers=AUTH_HEADERS,
    )

    assert revoke_response.status_code == 200
    assert revoke_response.json()["revoked_at"] is not None
    with SessionLocal() as session:
        actions = set(session.scalars(select(AuditLog.action)).all())
    assert {"api_key.create", "api_key.list", "api_key.revoke"}.issubset(actions)


def test_api_key_management_requires_api_key() -> None:
    client = TestClient(create_app())

    response = client.get("/v1/api-keys")

    assert response.status_code == 401
