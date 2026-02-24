from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlmodel import Session


def _login(client: TestClient, username: str = "admin", password: str = "Password123!") -> str:
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def _seed_control_tower_case(*, case_ref: str, stage_code: str, stage_start: date, risk_score: int, blocker_type: str | None = None):
    from app.db import engine
    from app.models import Case, CaseBlocker, CaseStatus, KpiSnapshot, StageEvent

    with Session(engine) as session:
        case = Case(
            case_ref=case_ref,
            opened_date=stage_start - timedelta(days=30),
            province="Gauteng",
            city="Johannesburg",
            channel="Web",
            estate_value_band="500k-1m",
            marital_status="Single",
            has_will=True,
            dispute_flag=risk_score >= 70,
            low_liquidity_flag=False,
            informal_docs_flag=False,
            assigned_case_manager_user_key="admin",
            assigned_executor_user_key="admin",
            priority="High",
            source_system="Synthetic",
        )
        status = CaseStatus(
            case_ref=case_ref,
            current_stage_code=stage_code,
            is_closed=False,
            last_updated=date.today(),
        )
        stage = StageEvent(
            case_ref=case_ref,
            stage_code=stage_code,
            stage_name=stage_code,
            stage_start_date=stage_start,
            stage_end_date=stage_start + timedelta(days=3),
            duration_days=3,
            status="In Progress",
            assigned_user_key="admin",
            master_office_involved=stage_code == "MASTER_REVIEW",
        )
        kpi = KpiSnapshot(
            case_ref=case_ref,
            cycle_time_days=120 if risk_score >= 70 else 25,
            doc_completeness_ratio=0.7,
            masters_touchpoints=1,
            dispute_flag=risk_score >= 70,
            low_liquidity_flag=False,
            informal_docs_flag=False,
            source_system="Synthetic",
            risk_score=risk_score,
        )
        session.add(case)
        session.add(status)
        session.add(stage)
        session.add(kpi)
        if blocker_type:
            session.add(
                CaseBlocker(
                    case_ref=case_ref,
                    blocker_type=blocker_type,
                    reason="Waiting on third party",
                    owner_user_key="admin",
                    next_action="Follow up",
                    due_date=date.today() + timedelta(days=3),
                    status="Open",
                    created_at=datetime.now(timezone.utc) - timedelta(days=35),
                )
            )
        session.commit()


def test_operations_control_tower_requires_auth(client: TestClient):
    response = client.get("/analytics/operations-control-tower")
    assert response.status_code == 401


def test_operations_control_tower_returns_actionable_metrics(client: TestClient):
    _seed_control_tower_case(
        case_ref="EST-ANL-0001",
        stage_code="MASTER_REVIEW",
        stage_start=date.today() - timedelta(days=50),
        risk_score=85,
        blocker_type="MASTER_OFFICE_QUERY",
    )
    _seed_control_tower_case(
        case_ref="EST-ANL-0002",
        stage_code="INTAKE",
        stage_start=date.today() - timedelta(days=2),
        risk_score=20,
        blocker_type=None,
    )
    _seed_control_tower_case(
        case_ref="EST-ANL-0003",
        stage_code="INTAKE",
        stage_start=date.today() - timedelta(days=20),
        risk_score=30,
        blocker_type=None,
    )
    token = _login(client)
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/analytics/operations-control-tower", headers=headers)
    assert response.status_code == 200
    payload = response.json()

    assert payload["total_active_cases"] >= 2
    assert payload["backlog_rag"]["total"] == payload["total_active_cases"]
    rag_total = payload["backlog_rag"]["green"] + payload["backlog_rag"]["amber"] + payload["backlog_rag"]["red"]
    assert rag_total == payload["backlog_rag"]["total"]
    assert payload["backlog_rag"]["red"] >= 1

    assert payload["stage_aging"]
    intake_row = next((item for item in payload["stage_aging"] if item["stage_code"] == "INTAKE"), None)
    assert intake_row is not None
    assert intake_row["p90_days"] >= intake_row["p50_days"]
    assert intake_row["breach_rate"] > 0

    assert any(item["blocker_type"] == "MASTER_OFFICE_QUERY" for item in payload["blocker_burden"])
    assert any(item["case_ref"] == "EST-ANL-0001" for item in payload["at_risk_cases"])
