from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlmodel import Session, select


def _login(client: TestClient, username: str = "admin", password: str = "Password123!") -> str:
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def _seed_case(case_ref: str) -> None:
    from app.db import engine
    from app.models import Case, CaseStatus, Document, StageEvent

    with Session(engine) as session:
        case = Case(
            case_ref=case_ref,
            opened_date=date(2026, 1, 2),
            province="Gauteng",
            city="Johannesburg",
            channel="Web",
            estate_value_band="100k-250k",
            marital_status="Single",
            has_will=True,
            dispute_flag=False,
            low_liquidity_flag=False,
            informal_docs_flag=False,
            assigned_case_manager_user_key="admin",
            assigned_executor_user_key="admin",
            priority="High",
            source_system="Synthetic",
        )
        status = CaseStatus(
            case_ref=case_ref,
            current_stage_code="DOCS_SUB",
            is_closed=False,
            last_updated=date(2026, 2, 2),
        )
        stage = StageEvent(
            case_ref=case_ref,
            stage_code="DOCS_SUB",
            stage_name="Documents submitted to Master",
            stage_start_date=date(2026, 2, 1),
            stage_end_date=date(2026, 2, 20),
            duration_days=19,
            status="Completed",
            assigned_user_key="admin",
            master_office_involved=True,
        )
        doc = Document(
            case_ref=case_ref,
            stage_code="DOCS_SUB",
            doc_type="Death certificate",
            is_received=True,
            verification_status="Not Verified",
        )
        session.add(case)
        session.add(status)
        session.add(stage)
        session.add(doc)
        session.commit()


def test_ops_work_queue_requires_auth(client: TestClient):
    response = client.get("/ops/work-queue")
    assert response.status_code == 401


def test_blocker_lifecycle_and_audit_ledger(client: TestClient):
    case_ref = "EST-OPS-0001"
    _seed_case(case_ref)
    token = _login(client)
    headers = {"Authorization": f"Bearer {token}"}

    create_response = client.post(
        "/ops/blockers",
        json={
            "case_ref": case_ref,
            "blocker_type": "MISSING_DOCUMENTS",
            "reason": "Executor still waiting for certified ID copy.",
            "owner_user_key": "admin",
            "next_action": "Follow up with family and upload certified copy.",
        },
        headers=headers,
    )
    assert create_response.status_code == 200
    blocker_id = create_response.json()["id"]

    queue_response = client.get("/ops/work-queue", headers=headers)
    assert queue_response.status_code == 200
    payload = queue_response.json()
    assert any(item["case_ref"] == case_ref and item["blocker_count"] >= 1 for item in payload["items"])

    resolve_response = client.patch(
        f"/ops/blockers/{blocker_id}",
        json={"status": "RESOLVED", "next_action": "Completed"},
        headers=headers,
    )
    assert resolve_response.status_code == 200
    assert resolve_response.json()["status"] == "Resolved"

    audit_response = client.get(f"/ops/audit/case/{case_ref}", headers=headers)
    assert audit_response.status_code == 200
    actions = {item["action"] for item in audit_response.json()}
    assert "blocker.create" in actions
    assert "blocker.update" in actions


def test_document_verify_creates_version_history(client: TestClient):
    case_ref = "EST-OPS-0002"
    _seed_case(case_ref)
    token = _login(client)
    headers = {"Authorization": f"Bearer {token}"}

    from app.db import engine
    from app.models import Document

    with Session(engine) as session:
        doc = session.exec(select(Document).where(Document.case_ref == case_ref)).first()
        assert doc is not None
        doc_id = int(doc.id)

    verify_response = client.post(
        f"/documents/case/{case_ref}/verify",
        params={"doc_id": doc_id, "status": "Rejected", "rejection_reason": "Photo is unreadable."},
        headers=headers,
    )
    assert verify_response.status_code == 200
    assert verify_response.json()["version_no"] == 1

    history_response = client.get(f"/documents/case/{case_ref}/{doc_id}/history", headers=headers)
    assert history_response.status_code == 200
    history = history_response.json()
    assert len(history) >= 1
    assert history[0]["verification_status"] == "Rejected"
    assert history[0]["rejection_reason"] == "Photo is unreadable."


def test_case_status_change_sends_email_and_records_delivery(client: TestClient, monkeypatch):
    case_ref = "EST-OPS-0003"
    _seed_case(case_ref)
    token = _login(client)
    headers = {"Authorization": f"Bearer {token}"}

    from app.core.config import settings
    from app.db import engine
    from app.models import NotificationDelivery
    import app.services.notifications as notifications

    settings.email_notifications_enabled = True
    notifications.settings.email_notifications_enabled = True
    sent_to: list[str] = []

    def _fake_send(to_email: str, subject: str, message: str):
        sent_to.append(to_email)
        return True, None

    monkeypatch.setattr(notifications, "send_email_dispatch", _fake_send)

    sub_response = client.post(
        "/ops/notifications/subscriptions",
        json={"case_ref": case_ref, "email": "family@example.com", "full_name": "Family Member"},
        headers=headers,
    )
    assert sub_response.status_code == 200

    status_response = client.post(
        f"/ops/cases/{case_ref}/status",
        json={"current_stage_code": "MASTER_REVIEW", "note": "Matter moved for review."},
        headers=headers,
    )
    assert status_response.status_code == 200
    assert status_response.json()["notified_count"] >= 1
    assert "family@example.com" in sent_to

    with Session(engine) as session:
        deliveries = session.exec(
            select(NotificationDelivery).where(
                NotificationDelivery.case_ref == case_ref,
                NotificationDelivery.event_type == "CASE_STATUS_CHANGED",
            )
        ).all()
        assert deliveries
        assert deliveries[0].status == "sent"

    settings.email_notifications_enabled = False
    notifications.settings.email_notifications_enabled = False
