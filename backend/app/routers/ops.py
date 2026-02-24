from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, func, select

from ..core.errors import http_error
from ..db import get_session
from ..models import AuditEvent, Case, CaseBlocker, CaseNotificationSubscription, CaseStatus, StageEvent
from ..schemas import (
    AuditEventOut,
    CaseBlockerCreate,
    CaseBlockerOut,
    CaseBlockerUpdate,
    CaseNotificationSubscriptionCreate,
    CaseNotificationSubscriptionOut,
    CaseNotificationSubscriptionUpdate,
    CaseStatusChangeRequest,
    CaseStatusChangeResponse,
    WorkQueueItem,
    WorkQueueResponse,
)
from ..services.audit import log_audit_event, request_id_from_request
from ..services.notifications import notify_case_subscribers
from ..services.authz import require_internal_user, require_roles

router = APIRouter(
    prefix="/ops",
    tags=["ops"],
    dependencies=[Depends(require_internal_user)],
)

BLOCKER_WRITE_ROLES = {"ADMIN", "OPS_MANAGER", "REVIEWER"}
STATUS_UPDATE_ROLES = {"ADMIN", "OPS_MANAGER", "CASE_MANAGER", "EXEC", "REVIEWER"}
VALID_BLOCKER_TYPES = {"MISSING_DOCUMENTS", "DISPUTE", "THIRD_PARTY_DELAY", "MASTER_OFFICE_QUERY", "OTHER"}
VALID_BLOCKER_STATUS = {"OPEN", "RESOLVED"}

EXPECTED_STAGE_DAYS: dict[str, int] = {
    "INTAKE": 7,
    "DEATH_REG": 7,
    "EXEC_APPT": 21,
    "DOCS_SUB": 21,
    "MASTER_REVIEW": 45,
    "ASSET_VAL": 21,
    "LIQUIDATION": 30,
    "DISTRIBUTION": 30,
    "FINALISATION": 14,
    "FINALIZATION": 14,
    "CLOSURE": 14,
    "CLOSE": 14,
}


def _expected_days(stage: str | None) -> int:
    if not stage:
        return 21
    normalized = stage.upper().strip()
    if normalized in EXPECTED_STAGE_DAYS:
        return EXPECTED_STAGE_DAYS[normalized]
    if "MASTER" in normalized:
        return EXPECTED_STAGE_DAYS["MASTER_REVIEW"]
    if normalized.startswith("DOC"):
        return EXPECTED_STAGE_DAYS["DOCS_SUB"]
    if normalized.startswith("FINAL") or normalized.startswith("CLOSE"):
        return EXPECTED_STAGE_DAYS["CLOSURE"]
    return 21


def _sla_state(days_in_stage: int, expected_days: int) -> str:
    if days_in_stage <= expected_days:
        return "green"
    if days_in_stage <= int(expected_days * 1.5):
        return "amber"
    return "red"


@router.get("/work-queue", response_model=WorkQueueResponse)
def work_queue(session: Session = Depends(get_session)):
    status_rows = session.exec(select(CaseStatus).order_by(CaseStatus.last_updated.desc())).all()
    if not status_rows:
        return WorkQueueResponse(items=[])

    case_refs = [row.case_ref for row in status_rows]
    latest_stage_rows = session.exec(
        select(StageEvent.case_ref, StageEvent.stage_start_date, StageEvent.stage_code, StageEvent.assigned_user_key, StageEvent.id)
        .where(StageEvent.case_ref.in_(case_refs))
        .order_by(StageEvent.case_ref.asc(), StageEvent.stage_start_date.desc(), StageEvent.id.desc())
    ).all()
    latest_by_case: dict[str, tuple[date, str, str]] = {}
    for case_ref, stage_start, stage_code, assigned_user_key, _stage_id in latest_stage_rows:
        if case_ref not in latest_by_case:
            latest_by_case[case_ref] = (stage_start, stage_code, assigned_user_key)

    open_blocker_rows = session.exec(
        select(CaseBlocker.case_ref, func.count())
        .where(CaseBlocker.status == "Open")
        .group_by(CaseBlocker.case_ref)
    ).all()
    blocker_count = {case_ref: int(count) for case_ref, count in open_blocker_rows}

    cases = session.exec(select(Case.case_ref, Case.assigned_executor_user_key).where(Case.case_ref.in_(case_refs))).all()
    fallback_owner = {case_ref: owner for case_ref, owner in cases}

    today = date.today()
    items: list[WorkQueueItem] = []
    for row in status_rows:
        stage_start, stage_code, assigned_user = latest_by_case.get(
            row.case_ref, (row.last_updated, row.current_stage_code, fallback_owner.get(row.case_ref, "unassigned"))
        )
        days_in_stage = max((today - stage_start).days, 0) if stage_start else 0
        expected_days = _expected_days(stage_code or row.current_stage_code)
        items.append(
            WorkQueueItem(
                case_ref=row.case_ref,
                current_stage_code=row.current_stage_code,
                owner_user_key=assigned_user or fallback_owner.get(row.case_ref, "unassigned"),
                days_in_stage=days_in_stage,
                expected_days=expected_days,
                sla_state=_sla_state(days_in_stage, expected_days),
                blocker_count=blocker_count.get(row.case_ref, 0),
                is_closed=bool(row.is_closed),
            )
        )

    return WorkQueueResponse(items=items)


@router.get("/blockers/{case_ref}", response_model=list[CaseBlockerOut])
def list_blockers(case_ref: str, session: Session = Depends(get_session)):
    rows = session.exec(
        select(CaseBlocker)
        .where(CaseBlocker.case_ref == case_ref)
        .order_by(CaseBlocker.created_at.desc())
    ).all()
    return [
        CaseBlockerOut(
            id=row.id,
            case_ref=row.case_ref,
            blocker_type=row.blocker_type,
            reason=row.reason,
            owner_user_key=row.owner_user_key,
            next_action=row.next_action,
            status=row.status,
            created_at=row.created_at,
            resolved_at=row.resolved_at,
        )
        for row in rows
    ]


@router.post("/blockers", response_model=CaseBlockerOut)
def create_blocker(
    payload: CaseBlockerCreate,
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(BLOCKER_WRITE_ROLES)),
):
    if payload.blocker_type.upper().strip() not in VALID_BLOCKER_TYPES:
        raise http_error(400, "bad_request", f"Invalid blocker_type. Use one of {sorted(VALID_BLOCKER_TYPES)}")
    case_row = session.get(Case, payload.case_ref)
    if not case_row:
        raise http_error(404, "not_found", "Case not found.")

    row = CaseBlocker(
        case_ref=payload.case_ref,
        blocker_type=payload.blocker_type.upper().strip(),
        reason=payload.reason.strip(),
        owner_user_key=payload.owner_user_key.strip(),
        next_action=payload.next_action.strip(),
        status="Open",
    )
    session.add(row)
    session.flush()
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="blocker.create",
        entity_type="CaseBlocker",
        entity_id=str(row.id),
        case_ref=row.case_ref,
        after_obj={
            "blocker_type": row.blocker_type,
            "reason": row.reason,
            "owner_user_key": row.owner_user_key,
            "next_action": row.next_action,
            "status": row.status,
        },
        request_id=request_id_from_request(request),
    )
    session.commit()
    session.refresh(row)
    notify_case_subscribers(
        session,
        case_ref=row.case_ref,
        event_type="BLOCKER_CREATED",
        subject=f"Case {row.case_ref}: New blocker recorded",
        message=f"A blocker was recorded: {row.reason}\nOwner: {row.owner_user_key}\nNext action: {row.next_action or 'Pending'}",
        request_id=request_id_from_request(request),
    )
    session.commit()
    return CaseBlockerOut(
        id=row.id,
        case_ref=row.case_ref,
        blocker_type=row.blocker_type,
        reason=row.reason,
        owner_user_key=row.owner_user_key,
        next_action=row.next_action,
        status=row.status,
        created_at=row.created_at,
        resolved_at=row.resolved_at,
    )


@router.patch("/blockers/{blocker_id}", response_model=CaseBlockerOut)
def update_blocker(
    blocker_id: int,
    payload: CaseBlockerUpdate,
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(BLOCKER_WRITE_ROLES)),
):
    row = session.get(CaseBlocker, blocker_id)
    if not row:
        raise http_error(404, "not_found", "Blocker not found.")
    before_obj = {
        "reason": row.reason,
        "owner_user_key": row.owner_user_key,
        "next_action": row.next_action,
        "status": row.status,
        "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
    }
    if payload.reason is not None:
        row.reason = payload.reason.strip()
    if payload.owner_user_key is not None:
        row.owner_user_key = payload.owner_user_key.strip()
    if payload.next_action is not None:
        row.next_action = payload.next_action.strip()
    if payload.status is not None:
        status_upper = payload.status.upper().strip()
        if status_upper not in VALID_BLOCKER_STATUS:
            raise http_error(400, "bad_request", f"Invalid status. Use one of {sorted(VALID_BLOCKER_STATUS)}")
        row.status = status_upper.title()
        if row.status == "Resolved":
            row.resolved_at = datetime.now(timezone.utc)
        elif row.status == "Open":
            row.resolved_at = None

    session.add(row)
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="blocker.update",
        entity_type="CaseBlocker",
        entity_id=str(row.id),
        case_ref=row.case_ref,
        before_obj=before_obj,
        after_obj={
            "reason": row.reason,
            "owner_user_key": row.owner_user_key,
            "next_action": row.next_action,
            "status": row.status,
            "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
        },
        request_id=request_id_from_request(request),
    )
    session.commit()
    session.refresh(row)
    notify_case_subscribers(
        session,
        case_ref=row.case_ref,
        event_type="BLOCKER_UPDATED",
        subject=f"Case {row.case_ref}: Blocker updated",
        message=f"Blocker status: {row.status}\nReason: {row.reason}\nNext action: {row.next_action or 'Pending'}",
        request_id=request_id_from_request(request),
    )
    session.commit()
    return CaseBlockerOut(
        id=row.id,
        case_ref=row.case_ref,
        blocker_type=row.blocker_type,
        reason=row.reason,
        owner_user_key=row.owner_user_key,
        next_action=row.next_action,
        status=row.status,
        created_at=row.created_at,
        resolved_at=row.resolved_at,
    )


@router.get("/audit/case/{case_ref}", response_model=list[AuditEventOut])
def audit_case(case_ref: str, session: Session = Depends(get_session)):
    rows = session.exec(
        select(AuditEvent)
        .where(AuditEvent.case_ref == case_ref)
        .order_by(AuditEvent.occurred_at.desc())
        .limit(500)
    ).all()
    return [
        AuditEventOut(
            id=row.id,
            occurred_at=row.occurred_at,
            request_id=row.request_id,
            actor_user_key=row.actor_user_key,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            case_ref=row.case_ref,
            before_json=row.before_json,
            after_json=row.after_json,
        )
        for row in rows
    ]


@router.post("/notifications/subscriptions", response_model=CaseNotificationSubscriptionOut)
def create_notification_subscription(
    payload: CaseNotificationSubscriptionCreate,
    session: Session = Depends(get_session),
    _user=Depends(require_roles(STATUS_UPDATE_ROLES)),
):
    case_row = session.get(Case, payload.case_ref)
    if not case_row:
        raise http_error(404, "not_found", "Case not found.")

    existing = session.exec(
        select(CaseNotificationSubscription).where(
            CaseNotificationSubscription.case_ref == payload.case_ref,
            CaseNotificationSubscription.email == payload.email.lower().strip(),
        )
    ).first()
    if existing:
        existing.is_active = True
        existing.full_name = payload.full_name
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return CaseNotificationSubscriptionOut(
            id=existing.id,
            case_ref=existing.case_ref,
            email=existing.email,
            full_name=existing.full_name,
            is_active=existing.is_active,
            created_at=existing.created_at,
        )

    row = CaseNotificationSubscription(
        case_ref=payload.case_ref,
        email=payload.email.lower().strip(),
        full_name=payload.full_name,
        is_active=True,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return CaseNotificationSubscriptionOut(
        id=row.id,
        case_ref=row.case_ref,
        email=row.email,
        full_name=row.full_name,
        is_active=row.is_active,
        created_at=row.created_at,
    )


@router.get("/notifications/subscriptions/{case_ref}", response_model=list[CaseNotificationSubscriptionOut])
def list_notification_subscriptions(
    case_ref: str,
    session: Session = Depends(get_session),
):
    rows = session.exec(
        select(CaseNotificationSubscription)
        .where(CaseNotificationSubscription.case_ref == case_ref)
        .order_by(CaseNotificationSubscription.created_at.desc())
    ).all()
    return [
        CaseNotificationSubscriptionOut(
            id=row.id,
            case_ref=row.case_ref,
            email=row.email,
            full_name=row.full_name,
            is_active=row.is_active,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.patch("/notifications/subscriptions/{subscription_id}", response_model=CaseNotificationSubscriptionOut)
def update_notification_subscription(
    subscription_id: int,
    payload: CaseNotificationSubscriptionUpdate,
    session: Session = Depends(get_session),
    _user=Depends(require_roles(STATUS_UPDATE_ROLES)),
):
    row = session.get(CaseNotificationSubscription, subscription_id)
    if not row:
        raise http_error(404, "not_found", "Subscription not found.")
    if payload.is_active is not None:
        row.is_active = payload.is_active
    if payload.full_name is not None:
        row.full_name = payload.full_name
    session.add(row)
    session.commit()
    session.refresh(row)
    return CaseNotificationSubscriptionOut(
        id=row.id,
        case_ref=row.case_ref,
        email=row.email,
        full_name=row.full_name,
        is_active=row.is_active,
        created_at=row.created_at,
    )


@router.post("/cases/{case_ref}/status", response_model=CaseStatusChangeResponse)
def update_case_status(
    case_ref: str,
    payload: CaseStatusChangeRequest,
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(STATUS_UPDATE_ROLES)),
):
    case_row = session.get(Case, case_ref)
    if not case_row:
        raise http_error(404, "not_found", "Case not found.")
    status_row = session.get(CaseStatus, case_ref)
    if not status_row:
        status_row = CaseStatus(case_ref=case_ref, current_stage_code=payload.current_stage_code.upper().strip(), is_closed=False, last_updated=date.today())
        session.add(status_row)
        before_obj = None
    else:
        before_obj = {
            "current_stage_code": status_row.current_stage_code,
            "is_closed": status_row.is_closed,
            "last_updated": status_row.last_updated.isoformat(),
        }
        status_row.current_stage_code = payload.current_stage_code.upper().strip()
    if payload.is_closed is not None:
        status_row.is_closed = payload.is_closed
    status_row.last_updated = date.today()
    session.add(status_row)
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="case.status_change",
        entity_type="CaseStatus",
        entity_id=case_ref,
        case_ref=case_ref,
        before_obj=before_obj,
        after_obj={
            "current_stage_code": status_row.current_stage_code,
            "is_closed": status_row.is_closed,
            "last_updated": status_row.last_updated.isoformat(),
            "note": payload.note,
        },
        request_id=request_id_from_request(request),
    )
    session.commit()
    notified_count = notify_case_subscribers(
        session,
        case_ref=case_ref,
        event_type="CASE_STATUS_CHANGED",
        subject=f"Case {case_ref}: Status updated",
        message=(
            f"Current stage: {status_row.current_stage_code}\n"
            f"Status: {'Closed' if status_row.is_closed else 'Active'}\n"
            f"Note: {(payload.note or 'No additional note.')}"
        ),
        request_id=request_id_from_request(request),
    )
    session.commit()
    return CaseStatusChangeResponse(
        case_ref=case_ref,
        current_stage_code=status_row.current_stage_code,
        is_closed=status_row.is_closed,
        last_updated=status_row.last_updated,
        notified_count=notified_count,
    )
