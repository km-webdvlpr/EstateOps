from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from ..db import get_session
from ..models import StageEvent
from ..schemas import StageEventOut
from ..services.authz import require_internal_user

router = APIRouter(
    prefix="/stages",
    tags=["stages"],
    dependencies=[Depends(require_internal_user)],
)

@router.get("/case/{case_ref}", response_model=list[StageEventOut])
def list_stage_events(case_ref: str, session: Session = Depends(get_session)):
    stmt = select(StageEvent).where(StageEvent.case_ref == case_ref).order_by(StageEvent.stage_start_date.asc())
    events = session.exec(stmt).all()
    return [
        StageEventOut(
            stage_code=e.stage_code,
            stage_name=e.stage_name,
            stage_start_date=e.stage_start_date,
            stage_end_date=e.stage_end_date,
            duration_days=e.duration_days,
            assigned_user_key=e.assigned_user_key,
            master_office_involved=e.master_office_involved,
        )
        for e in events
    ]
