from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from ..db import get_session
from ..models import Document
from ..schemas import DocumentOut
from ..services.authz import DOCUMENT_VERIFY_ROLES, require_internal_user, require_roles
from ..core.errors import http_error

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
    session: Session = Depends(get_session),
    _user=Depends(require_roles(DOCUMENT_VERIFY_ROLES)),
):
    doc = session.get(Document, doc_id)
    if not doc or doc.case_ref != case_ref:
        raise http_error(404, "not_found", "Document not found.")
    if status not in ["Verified","Not Verified","Rejected"]:
        raise http_error(400, "bad_request", "Invalid status.")
    doc.verification_status = status
    session.add(doc)
    session.commit()
    return {"ok": True, "doc_id": doc_id, "verification_status": status}
