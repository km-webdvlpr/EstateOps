from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, func, select

from ..core.errors import http_error
from ..db import get_session
from ..models import Case, CaseStatus, Document, KpiSnapshot, StageEvent
from ..services.authz import require_internal_user
from ..schemas import (
    CaseDetail,
    CaseListItem,
    CaseListResponse,
    DocumentOut,
    StageEventOut,
)

router = APIRouter(
    prefix="/cases",
    tags=["cases"],
    dependencies=[Depends(require_internal_user)],
)


@router.get("", response_model=CaseListResponse)
def list_cases(
    q: str | None = Query(default=None, description="Search by case_ref, city, province"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
):
    stmt = (
        select(Case, CaseStatus, KpiSnapshot)
        .join(CaseStatus, CaseStatus.case_ref == Case.case_ref, isouter=True)
        .join(KpiSnapshot, KpiSnapshot.case_ref == Case.case_ref, isouter=True)
    )

    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            (Case.case_ref.ilike(like))
            | (Case.city.ilike(like))
            | (Case.province.ilike(like))
        )

    total_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(session.exec(total_stmt).one())

    rows = (
        session.exec(
            stmt.order_by(Case.opened_date.desc(), Case.case_ref.asc())
            .offset(offset)
            .limit(limit)
        )
        .all()
    )

    items: list[CaseListItem] = []
    for case_row, status_row, kpi_row in rows:
        items.append(
            CaseListItem(
                case_ref=case_row.case_ref,
                opened_date=case_row.opened_date,
                province=case_row.province,
                city=case_row.city,
                channel=case_row.channel,
                estate_value_band=case_row.estate_value_band,
                priority=case_row.priority,
                source_system=case_row.source_system,
                current_stage_code=(
                    status_row.current_stage_code if status_row else "UNKNOWN"
                ),
                is_closed=(status_row.is_closed if status_row else False),
                risk_score=(kpi_row.risk_score if kpi_row else None),
            )
        )

    return CaseListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{case_ref}", response_model=CaseDetail)
def get_case(case_ref: str, session: Session = Depends(get_session)):
    case_row = session.get(Case, case_ref)
    if not case_row:
        raise http_error(404, "not_found", "Case not found.")
    return CaseDetail(**case_row.model_dump())


@router.get("/{case_ref}/stages", response_model=list[StageEventOut])
def list_case_stages(case_ref: str, session: Session = Depends(get_session)):
    stmt = (
        select(StageEvent)
        .where(StageEvent.case_ref == case_ref)
        .order_by(StageEvent.stage_start_date.asc(), StageEvent.id.asc())
    )
    rows = session.exec(stmt).all()
    return [
        StageEventOut(
            stage_code=row.stage_code,
            stage_name=row.stage_name,
            stage_start_date=row.stage_start_date,
            stage_end_date=row.stage_end_date,
            duration_days=row.duration_days,
            assigned_user_key=row.assigned_user_key,
            master_office_involved=row.master_office_involved,
        )
        for row in rows
    ]


@router.get("/{case_ref}/documents", response_model=list[DocumentOut])
def list_case_documents(case_ref: str, session: Session = Depends(get_session)):
    stmt = (
        select(Document)
        .where(Document.case_ref == case_ref)
        .order_by(Document.stage_code.asc(), Document.doc_type.asc())
    )
    rows = session.exec(stmt).all()
    return [
        DocumentOut(
            stage_code=row.stage_code,
            doc_type=row.doc_type,
            is_received=row.is_received,
            verification_status=row.verification_status,
            rejection_reason=row.rejection_reason,
        )
        for row in rows
    ]
