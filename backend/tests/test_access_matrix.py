from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def _login(client: TestClient, username: str = "analyst", password: str = "Password123!") -> str:
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest.mark.parametrize(
    "path",
    [
        "/auth/me",
        "/cases?limit=1&offset=0",
        "/cases/EST-2026-000001",
        "/cases/EST-2026-000001/stages",
        "/cases/EST-2026-000001/documents",
        "/stages/case/EST-2026-000001",
        "/documents/case/EST-2026-000001",
        "/analytics/portfolio",
        "/analytics/trends",
        "/analytics/risk-distribution",
        "/analytics/executor-performance",
        "/analytics/executor-performance-insights",
        "/analytics/stuck-cases",
        "/analytics/bottleneck-heatmap",
    ],
)
def test_protected_routes_require_token(client: TestClient, path: str):
    response = client.get(path)
    assert response.status_code == 401


def test_public_tracking_is_available_without_auth(client: TestClient):
    response = client.get("/public/track/UNKNOWN-CASE")
    assert response.status_code == 404


def test_ready_returns_503_when_not_seeded(client: TestClient):
    response = client.get("/ready")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "not_ready"
    assert payload["db_connected"] is True
    assert payload["seeded"] is False


def test_internal_route_accessible_with_token(client: TestClient):
    token = _login(client)
    response = client.get("/analytics/portfolio", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
