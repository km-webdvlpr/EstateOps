from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, func, select

from ..core.errors import http_error
from ..db import get_session
from ..models import (
    AuditEvent,
    Case,
    CaseBlocker,
    CaseExternalDependency,
    CaseNotificationSubscription,
    CaseStatus,
    NotificationDelivery,
    StageEvent,
    Document,
)
from ..schemas import (
    AuditEventOut,
    CaseBlockerCreate,
    CaseBlockerOut,
    CaseBlockerUpdate,
    CaseExternalDependencyCreate,
    CaseExternalDependencyOut,
    CaseExternalDependencyUpdate,
    CaseNotificationSubscriptionCreate,
    CaseNotificationSubscriptionOut,
    CaseNotificationSubscriptionUpdate,
    CaseStatusChangeRequest,
    CaseStatusChangeResponse,
    NotificationDeliveryOut,
    NotificationReliabilitySummary,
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
VALID_EXTERNAL_DEPENDENCY_TYPES = {"MASTERS_OFFICE"}
VALID_EXTERNAL_DEPENDENCY_STATUS = {"OPEN", "IN_PROGRESS", "RESOLVED"}
STAGE_FLOW = [
    "INTAKE",
    "DEATH_REG",
    "EXEC_APPT",
    "DOC_COLLECTION",
    "DOC_VERIFICATION",
    "DOCS_SUB",
    "MASTER_REVIEW",
    "PUBLIC_NOTICE",
    "ASSET_VAL",
    "LIQUIDATION",
    "DISTRIBUTION",
    "FINALISATION",
    "CLOSURE",
]
STAGE_ALIASES = {
    "FINALIZATION": "FINALISATION",
    "FINAL": "FINALISATION",
    "CLOSE": "CLOSURE",
    "DOC_SUB": "DOCS_SUB",
}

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


def _normalize_stage(stage: str | None) -> str:
    if not stage:
        return ""
    normalized = stage.upper().strip()
    if normalized in STAGE_ALIASES:
        return STAGE_ALIASES[normalized]
    return normalized


def _validate_stage_transition(current_stage: str | None, next_stage: str) -> None:
    current = _normalize_stage(current_stage)
    target = _normalize_stage(next_stage)
    if not target:
        raise http_error(400, "bad_request", "current_stage_code is required.")
    if not current or current == target:
        return
    if current not in STAGE_FLOW or target not in STAGE_FLOW:
        return
    current_idx = STAGE_FLOW.index(current)
    target_idx = STAGE_FLOW.index(target)
    if target_idx > current_idx + 1:
        raise http_error(
            409,
            "invalid_stage_transition",
            f"Illegal stage transition from {current} to {target}. Move to the immediate next stage only.",
        )


def _validate_closure_readiness(session: Session, case_ref: str) -> None:
    open_blockers = int(
        session.exec(
            select(func.count()).select_from(CaseBlocker).where(CaseBlocker.case_ref == case_ref, CaseBlocker.status == "Open")
        ).one()
        or 0
    )
    if open_blockers:
        raise http_error(409, "closure_gate_failed", "Case cannot close while open blockers exist.")

    docs = session.exec(select(Document).where(Document.case_ref == case_ref)).all()
    if not docs:
        raise http_error(409, "closure_gate_failed", "Case cannot close without required document records.")
    missing = [d.doc_type for d in docs if not d.is_received]
    unverified = [d.doc_type for d in docs if d.is_received and d.verification_status != "Verified"]
    if missing or unverified:
        detail = (
            "Case cannot close until all documents are received and verified. "
            f"missing_docs={len(missing)} unverified_docs={len(unverified)}"
        )
        raise http_error(
            409,
            "closure_gate_failed",
            detail,
        )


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
            due_date=row.due_date,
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
    if payload.due_date < date.today():
        raise http_error(400, "bad_request", "due_date cannot be in the past.")

    row = CaseBlocker(
        case_ref=payload.case_ref,
        blocker_type=payload.blocker_type.upper().strip(),
        reason=payload.reason.strip(),
        owner_user_key=payload.owner_user_key.strip(),
        next_action=payload.next_action.strip(),
        due_date=payload.due_date,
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
            "due_date": row.due_date.isoformat(),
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
        due_date=row.due_date,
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
        "due_date": row.due_date.isoformat(),
        "status": row.status,
        "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
    }
    if payload.reason is not None:
        row.reason = payload.reason.strip()
    if payload.owner_user_key is not None:
        row.owner_user_key = payload.owner_user_key.strip()
    if payload.next_action is not None:
        row.next_action = payload.next_action.strip()
    if payload.due_date is not None:
        if payload.due_date < date.today():
            raise http_error(400, "bad_request", "due_date cannot be in the past.")
        row.due_date = payload.due_date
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
            "due_date": row.due_date.isoformat(),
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
        due_date=row.due_date,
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
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(STATUS_UPDATE_ROLES)),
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
        before_obj = {"is_active": existing.is_active, "full_name": existing.full_name}
        existing.is_active = True
        existing.full_name = payload.full_name
        session.add(existing)
        log_audit_event(
            session,
            actor_user_key=user.user_key,
            action="notification.subscription.update",
            entity_type="CaseNotificationSubscription",
            entity_id=str(existing.id),
            case_ref=existing.case_ref,
            before_obj=before_obj,
            after_obj={"is_active": existing.is_active, "full_name": existing.full_name, "email": existing.email},
            request_id=request_id_from_request(request),
        )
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
    session.flush()
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="notification.subscription.create",
        entity_type="CaseNotificationSubscription",
        entity_id=str(row.id),
        case_ref=row.case_ref,
        after_obj={"is_active": row.is_active, "full_name": row.full_name, "email": row.email},
        request_id=request_id_from_request(request),
    )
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
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(STATUS_UPDATE_ROLES)),
):
    row = session.get(CaseNotificationSubscription, subscription_id)
    if not row:
        raise http_error(404, "not_found", "Subscription not found.")
    before_obj = {"is_active": row.is_active, "full_name": row.full_name}
    if payload.is_active is not None:
        row.is_active = payload.is_active
    if payload.full_name is not None:
        row.full_name = payload.full_name
    session.add(row)
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="notification.subscription.update",
        entity_type="CaseNotificationSubscription",
        entity_id=str(row.id),
        case_ref=row.case_ref,
        before_obj=before_obj,
        after_obj={"is_active": row.is_active, "full_name": row.full_name, "email": row.email},
        request_id=request_id_from_request(request),
    )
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


@router.get("/notifications/deliveries/{case_ref}", response_model=list[NotificationDeliveryOut])
def list_notification_deliveries(
    case_ref: str,
    session: Session = Depends(get_session),
):
    rows = session.exec(
        select(NotificationDelivery)
        .where(NotificationDelivery.case_ref == case_ref)
        .order_by(NotificationDelivery.sent_at.desc())
        .limit(200)
    ).all()
    return [
        NotificationDeliveryOut(
            id=row.id,
            case_ref=row.case_ref,
            subscription_email=row.subscription_email,
            event_type=row.event_type,
            subject=row.subject,
            status=row.status,
            error_detail=row.error_detail,
            request_id=row.request_id,
            sent_at=row.sent_at,
        )
        for row in rows
    ]


@router.get("/notifications/reliability", response_model=NotificationReliabilitySummary)
def notification_reliability(session: Session = Depends(get_session)):
    rows = session.exec(
        select(NotificationDelivery.status, func.count())
        .group_by(NotificationDelivery.status)
    ).all()
    counts = {status.lower().strip(): int(count) for status, count in rows}
    sent = counts.get("sent", 0)
    failed = counts.get("failed", 0)
    skipped = counts.get("skipped", 0)
    total = sum(counts.values())
    return NotificationReliabilitySummary(total=total, sent=sent, failed=failed, skipped=skipped)


@router.post("/masters-dependencies", response_model=CaseExternalDependencyOut)
def create_masters_dependency(
    payload: CaseExternalDependencyCreate,
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(BLOCKER_WRITE_ROLES)),
):
    case_row = session.get(Case, payload.case_ref)
    if not case_row:
        raise http_error(404, "not_found", "Case not found.")
    dep_type = payload.dependency_type.upper().strip()
    status = payload.status.upper().strip()
    if dep_type not in VALID_EXTERNAL_DEPENDENCY_TYPES:
        raise http_error(400, "bad_request", f"Invalid dependency_type. Use one of {sorted(VALID_EXTERNAL_DEPENDENCY_TYPES)}")
    if status not in VALID_EXTERNAL_DEPENDENCY_STATUS:
        raise http_error(400, "bad_request", f"Invalid status. Use one of {sorted(VALID_EXTERNAL_DEPENDENCY_STATUS)}")
    if payload.next_follow_up_due < date.today():
        raise http_error(400, "bad_request", "next_follow_up_due cannot be in the past.")

    row = CaseExternalDependency(
        case_ref=payload.case_ref,
        dependency_type=dep_type,
        owner_user_key=payload.owner_user_key.strip(),
        status=status,
        reference_no=(payload.reference_no or "").strip() or None,
        last_contacted_at=payload.last_contacted_at,
        next_follow_up_due=payload.next_follow_up_due,
        notes=payload.notes.strip(),
    )
    session.add(row)
    session.flush()
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="masters_dependency.create",
        entity_type="CaseExternalDependency",
        entity_id=str(row.id),
        case_ref=row.case_ref,
        after_obj={
            "dependency_type": row.dependency_type,
            "owner_user_key": row.owner_user_key,
            "status": row.status,
            "reference_no": row.reference_no,
            "next_follow_up_due": row.next_follow_up_due.isoformat(),
        },
        request_id=request_id_from_request(request),
    )
    session.commit()
    session.refresh(row)
    return CaseExternalDependencyOut(
        id=row.id,
        case_ref=row.case_ref,
        dependency_type=row.dependency_type,
        owner_user_key=row.owner_user_key,
        status=row.status,
        reference_no=row.reference_no,
        last_contacted_at=row.last_contacted_at,
        next_follow_up_due=row.next_follow_up_due,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/masters-dependencies/{case_ref}", response_model=list[CaseExternalDependencyOut])
def list_masters_dependencies(
    case_ref: str,
    session: Session = Depends(get_session),
):
    rows = session.exec(
        select(CaseExternalDependency)
        .where(CaseExternalDependency.case_ref == case_ref)
        .order_by(CaseExternalDependency.updated_at.desc())
    ).all()
    return [
        CaseExternalDependencyOut(
            id=row.id,
            case_ref=row.case_ref,
            dependency_type=row.dependency_type,
            owner_user_key=row.owner_user_key,
            status=row.status,
            reference_no=row.reference_no,
            last_contacted_at=row.last_contacted_at,
            next_follow_up_due=row.next_follow_up_due,
            notes=row.notes,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.patch("/masters-dependencies/{dependency_id}", response_model=CaseExternalDependencyOut)
def update_masters_dependency(
    dependency_id: int,
    payload: CaseExternalDependencyUpdate,
    request: Request,
    session: Session = Depends(get_session),
    user=Depends(require_roles(BLOCKER_WRITE_ROLES)),
):
    row = session.get(CaseExternalDependency, dependency_id)
    if not row:
        raise http_error(404, "not_found", "Dependency not found.")
    before_obj = {
        "owner_user_key": row.owner_user_key,
        "status": row.status,
        "reference_no": row.reference_no,
        "next_follow_up_due": row.next_follow_up_due.isoformat(),
        "last_contacted_at": row.last_contacted_at.isoformat() if row.last_contacted_at else None,
        "notes": row.notes,
    }
    if payload.owner_user_key is not None:
        row.owner_user_key = payload.owner_user_key.strip()
    if payload.status is not None:
        status = payload.status.upper().strip()
        if status not in VALID_EXTERNAL_DEPENDENCY_STATUS:
            raise http_error(400, "bad_request", f"Invalid status. Use one of {sorted(VALID_EXTERNAL_DEPENDENCY_STATUS)}")
        row.status = status
    if payload.reference_no is not None:
        row.reference_no = payload.reference_no.strip() or None
    if payload.last_contacted_at is not None:
        row.last_contacted_at = payload.last_contacted_at
    if payload.next_follow_up_due is not None:
        if payload.next_follow_up_due < date.today():
            raise http_error(400, "bad_request", "next_follow_up_due cannot be in the past.")
        row.next_follow_up_due = payload.next_follow_up_due
    if payload.notes is not None:
        row.notes = payload.notes.strip()
    row.updated_at = datetime.now(timezone.utc)

    session.add(row)
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="masters_dependency.update",
        entity_type="CaseExternalDependency",
        entity_id=str(row.id),
        case_ref=row.case_ref,
        before_obj=before_obj,
        after_obj={
            "owner_user_key": row.owner_user_key,
            "status": row.status,
            "reference_no": row.reference_no,
            "next_follow_up_due": row.next_follow_up_due.isoformat(),
            "last_contacted_at": row.last_contacted_at.isoformat() if row.last_contacted_at else None,
            "notes": row.notes,
        },
        request_id=request_id_from_request(request),
    )
    session.commit()
    session.refresh(row)
    return CaseExternalDependencyOut(
        id=row.id,
        case_ref=row.case_ref,
        dependency_type=row.dependency_type,
        owner_user_key=row.owner_user_key,
        status=row.status,
        reference_no=row.reference_no,
        last_contacted_at=row.last_contacted_at,
        next_follow_up_due=row.next_follow_up_due,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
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
    next_stage = _normalize_stage(payload.current_stage_code)
    if not status_row:
        status_row = CaseStatus(case_ref=case_ref, current_stage_code=next_stage, is_closed=False, last_updated=date.today())
        session.add(status_row)
        before_obj = None
    else:
        _validate_stage_transition(status_row.current_stage_code, next_stage)
        before_obj = {
            "current_stage_code": status_row.current_stage_code,
            "is_closed": status_row.is_closed,
            "last_updated": status_row.last_updated.isoformat(),
        }
        status_row.current_stage_code = next_stage
    if payload.is_closed is not None:
        if payload.is_closed:
            _validate_closure_readiness(session, case_ref)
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
