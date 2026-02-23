from __future__ import annotations

from fastapi.testclient import TestClient


def login(client: TestClient, username: str = "analyst", password: str = "Password123!") -> str:
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_analytics_requires_auth(client: TestClient):
    response = client.get("/analytics/portfolio")
    assert response.status_code == 401


def test_role_check_blocks_document_verification_for_analyst(client: TestClient):
    token = login(client, username="analyst")
    response = client.post(
        "/documents/case/EST-2026-000001/verify",
        params={"doc_id": 1, "status": "Verified"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_analytics_returns_for_internal_role(client: TestClient):
    token = login(client, username="analyst")
    response = client.get("/analytics/portfolio", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    payload = response.json()
    assert "backlog_by_stage" in payload
