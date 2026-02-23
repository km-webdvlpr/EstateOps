from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, username: str = "analyst", password: str = "Password123!") -> str:
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_auth_me_requires_token(client: TestClient):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_auth_me_returns_identity_for_valid_token(client: TestClient):
    token = _login(client)
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["user_key"] == "analyst"
    assert payload["role"] == "ANALYST"


def test_documents_endpoint_requires_auth(client: TestClient):
    response = client.get("/documents/case/EST-2026-000001")
    assert response.status_code == 401
