from __future__ import annotations

import json

from fastapi import Request
from sqlmodel import Session

from ..models import AuditEvent


def request_id_from_request(request: Request | None) -> str | None:
    if request is None:
        return None
    return getattr(request.state, "request_id", None)


def log_audit_event(
    session: Session,
    *,
    actor_user_key: str,
    action: str,
    entity_type: str,
    entity_id: str,
    case_ref: str | None = None,
    before_obj: dict | None = None,
    after_obj: dict | None = None,
    request_id: str | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_key=actor_user_key,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        case_ref=case_ref,
        request_id=request_id,
        before_json=json.dumps(before_obj) if before_obj is not None else None,
        after_json=json.dumps(after_obj) if after_obj is not None else None,
    )
    session.add(event)
    session.flush()
    return event
