from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select
from ..db import get_session
from ..models import Document, DocumentVersion
from ..schemas import DocumentOut, DocumentVersionOut
from ..services.authz import DOCUMENT_VERIFY_ROLES, require_internal_user, require_roles, get_current_user
from ..core.errors import http_error
from ..services.audit import log_audit_event, request_id_from_request
from ..services.notifications import notify_case_subscribers

router = APIRouter(
    prefix="/documents",
    tags=["documents"],
    dependencies=[Depends(require_internal_user)],
)

@router.get("/case/{case_ref}", response_model=list[DocumentOut])
def list_documents(case_ref: str, session: Session = Depends(get_session)):
    stmt = select(Document).where(Document.case_ref == case_ref).order_by(Document.stage_code.asc(), Document.doc_type.asc())
    docs = session.exec(stmt).all()
    return [
        DocumentOut(
            stage_code=d.stage_code,
            doc_type=d.doc_type,
            is_received=d.is_received,
            verification_status=d.verification_status,
            rejection_reason=d.rejection_reason,
        )
        for d in docs
    ]

@router.post("/case/{case_ref}/verify", response_model=dict)
def verify_document(
    case_ref: str,
    doc_id: int,
    status: str,
    rejection_reason: str | None = None,
    session: Session = Depends(get_session),
    request: Request = None,
    user=Depends(require_roles(DOCUMENT_VERIFY_ROLES)),
):
    doc = session.get(Document, doc_id)
    if not doc or doc.case_ref != case_ref:
        raise http_error(404, "not_found", "Document not found.")
    if status not in ["Verified","Not Verified","Rejected"]:
        raise http_error(400, "bad_request", "Invalid status.")
    if status == "Rejected" and not (rejection_reason or "").strip():
        raise http_error(400, "bad_request", "Rejection reason is required when status is Rejected.")

    before_obj = {
        "verification_status": doc.verification_status,
        "rejection_reason": doc.rejection_reason,
    }
    doc.verification_status = status
    doc.rejection_reason = (rejection_reason or "").strip() or None
    session.add(doc)
    latest_version = session.exec(
        select(DocumentVersion.version_no)
        .where(DocumentVersion.doc_id == doc_id)
        .order_by(DocumentVersion.version_no.desc())
        .limit(1)
    ).first()
    version_no = int(latest_version or 0) + 1
    session.add(
        DocumentVersion(
            doc_id=doc_id,
            case_ref=case_ref,
            version_no=version_no,
            verification_status=doc.verification_status,
            rejection_reason=doc.rejection_reason,
            changed_by_user_key=user.user_key,
        )
    )
    log_audit_event(
        session,
        actor_user_key=user.user_key,
        action="document.verify",
        entity_type="Document",
        entity_id=str(doc_id),
        case_ref=case_ref,
        before_obj=before_obj,
        after_obj={"verification_status": doc.verification_status, "rejection_reason": doc.rejection_reason},
        request_id=request_id_from_request(request),
    )
    session.commit()
    notify_case_subscribers(
        session,
        case_ref=case_ref,
        event_type="DOCUMENT_STATUS_CHANGED",
        subject=f"Case {case_ref}: Document verification updated",
        message=f"Document: {doc.doc_type}\nStatus: {doc.verification_status}\nReason: {doc.rejection_reason or 'N/A'}",
        request_id=request_id_from_request(request),
    )
    session.commit()
    return {"ok": True, "doc_id": doc_id, "verification_status": status, "version_no": version_no}


@router.get("/case/{case_ref}/{doc_id}/history", response_model=list[DocumentVersionOut])
def document_history(
    case_ref: str,
    doc_id: int,
    session: Session = Depends(get_session),
    _user=Depends(get_current_user),
):
    rows = session.exec(
        select(DocumentVersion)
        .where(DocumentVersion.case_ref == case_ref, DocumentVersion.doc_id == doc_id)
        .order_by(DocumentVersion.version_no.desc())
    ).all()
    return [
        DocumentVersionOut(
            id=row.id,
            doc_id=row.doc_id,
            case_ref=row.case_ref,
            version_no=row.version_no,
            verification_status=row.verification_status,
            rejection_reason=row.rejection_reason,
            changed_by_user_key=row.changed_by_user_key,
            changed_at=row.changed_at,
        )
        for row in rows
    ]
