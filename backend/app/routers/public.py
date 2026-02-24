from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
import hashlib
import hmac
import time

from fastapi import APIRouter, Depends, Query, Request
from sqlmodel import Session, func, select

from ..core.config import settings
from ..core.errors import http_error
from ..db import get_session
from ..models import Case, CaseBlocker, CaseStatus, Document, StageEvent
from ..schemas import (
    AverageStageDurationItem,
    PublicActionItemOut,
    PublicBlockerOut,
    PublicDocumentOut,
    PublicDocumentReceiptOut,
    PublicMilestoneOut,
    PublicMastersPerformanceResponse,
    PublicTrackCaseSummary,
    PublicTrackResponse,
    PublicStageEventOut,
    TrendPoint,
)

router = APIRouter(prefix="/public", tags=["public"])
_public_rate_limit_window_seconds = 60
_public_rate_limit_by_ip: dict[str, list[float]] = {}

EXPECTED_STAGE_DAYS: dict[str, int] = {
    "INTAKE": 5,
    "DOC_COLLECTION": 14,
    "DOC_VERIFICATION": 7,
    "MASTER_REVIEW": 14,
    "PUBLIC_NOTICE": 21,
    "LIQUIDATION": 30,
    "DISTRIBUTION": 21,
    "FINALISATION": 7,
    "FINALIZATION": 7,
    "CLOSURE": 7,
    "CLOSE": 7,
}


def _expected_days(stage: str | None) -> int:
    if not stage:
        return 14
    normalized = stage.upper().strip()
    if normalized in EXPECTED_STAGE_DAYS:
        return EXPECTED_STAGE_DAYS[normalized]
    for key, value in EXPECTED_STAGE_DAYS.items():
        if normalized.startswith(key):
            return value
    if "MASTER" in normalized:
        return EXPECTED_STAGE_DAYS["MASTER_REVIEW"]
    if normalized.startswith("DOC"):
        return EXPECTED_STAGE_DAYS["DOC_COLLECTION"]
    if normalized.startswith("FINAL") or normalized.startswith("CLOSE"):
        return EXPECTED_STAGE_DAYS["CLOSURE"]
    return 14


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _tracking_pin(case_ref: str, opened_date: date) -> str:
    raw = f"{case_ref}|{opened_date.isoformat()}".encode("utf-8")
    digest = hmac.new(
        settings.public_tracking_pin_salt.encode("utf-8"),
        raw,
        hashlib.sha256,
    ).hexdigest()
    return digest[:8].upper()


def _rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    recent = [ts for ts in _public_rate_limit_by_ip.get(ip, []) if now - ts < _public_rate_limit_window_seconds]
    if len(recent) >= settings.public_tracking_rate_limit_per_minute:
        raise http_error(429, "rate_limited", "Too many tracking requests. Please try again in a minute.")
    recent.append(now)
    _public_rate_limit_by_ip[ip] = recent


@router.get("/track/{case_ref}", response_model=PublicTrackResponse)
def public_track_case(
    case_ref: str,
    request: Request,
    pin: str | None = Query(default=None, description="Optional family tracking pin"),
    session: Session = Depends(get_session),
):
    _rate_limit(request)
    case_row = session.get(Case, case_ref)
    if not case_row:
        raise http_error(404, "not_found", "Case reference not found.")
    if settings.public_tracking_require_pin:
        expected_pin = _tracking_pin(case_row.case_ref, case_row.opened_date)
        if not pin or pin.upper().strip() != expected_pin:
            raise http_error(401, "unauthorized", "Invalid case access credentials.")

    status_row = session.get(CaseStatus, case_ref)
    stages = session.exec(
        select(StageEvent)
        .where(StageEvent.case_ref == case_ref)
        .order_by(StageEvent.stage_start_date.asc(), StageEvent.id.asc())
    ).all()
    docs = session.exec(
        select(Document)
        .where(Document.case_ref == case_ref)
        .order_by(Document.stage_code.asc(), Document.doc_type.asc())
    ).all()
    blockers = session.exec(
        select(CaseBlocker)
        .where(CaseBlocker.case_ref == case_ref)
        .where(CaseBlocker.status == "Open")
        .order_by(CaseBlocker.created_at.desc())
    ).all()

    current_stage = "UNKNOWN"
    if status_row:
        current_stage = status_row.current_stage_code
    elif stages:
        current_stage = stages[-1].stage_code

    milestones = []
    for row in stages:
        expected_days = _expected_days(row.stage_code)
        delayed_by_days = max(int(row.duration_days or 0) - expected_days, 0)
        if row.stage_code == current_stage:
            status_label = "Under review"
        elif row.master_office_involved:
            status_label = "Waiting on court/master"
        else:
            status_label = "Completed"
        milestones.append(
            PublicMilestoneOut(
                stage_code=row.stage_code,
                stage_name=row.stage_name,
                status_label=status_label,
                owner_label="Masters Office" if row.master_office_involved else "Executor Team",
                action_summary=f"{row.stage_name} is being handled by {'Masters Office' if row.master_office_involved else 'executor team'}.",
                started_on=row.stage_start_date,
                ended_on=row.stage_end_date,
                duration_days=row.duration_days,
                expected_days=expected_days,
                delayed_by_days=delayed_by_days,
            )
        )

    action_needed = [
        PublicActionItemOut(
            item_type="DOCUMENT_REQUIRED",
            detail=f"Provide or follow up on: {row.doc_type}",
            due_hint="As soon as possible",
        )
        for row in docs
        if not row.is_received
    ]
    if blockers:
        action_needed.append(
            PublicActionItemOut(
                item_type="BLOCKER_REVIEW",
                detail="There are open blockers on this matter. Contact support with your case reference.",
                due_hint="Immediate",
            )
        )

    expected_note = "Timeline is on track."
    delayed_count = sum(1 for item in milestones if item.delayed_by_days > 0)
    if delayed_count > 0:
        expected_note = f"{delayed_count} stage(s) are delayed beyond typical processing time."

    return PublicTrackResponse(
        case=PublicTrackCaseSummary(
            case_ref=case_row.case_ref,
            province=case_row.province,
            opened_date=case_row.opened_date,
        ),
        current_stage=current_stage,
        is_closed=bool(status_row.is_closed) if status_row else False,
        stages=[
            PublicStageEventOut(
                stage_code=row.stage_code,
                stage_name=row.stage_name,
                stage_start_date=row.stage_start_date,
                stage_end_date=row.stage_end_date,
                duration_days=row.duration_days,
                master_office_involved=row.master_office_involved,
            )
            for row in stages
        ],
        documents=[
            PublicDocumentOut(
                stage_code=row.stage_code,
                doc_type=row.doc_type,
                is_received=row.is_received,
                verification_status=row.verification_status,
            )
            for row in docs
        ],
        milestones=milestones,
        blockers=[
            PublicBlockerOut(
                blocker_type=row.blocker_type,
                reason=row.reason,
                owner_label=row.owner_user_key,
                next_action=row.next_action,
                status=row.status,
            )
            for row in blockers
        ],
        action_needed=action_needed,
        document_receipts=[
            PublicDocumentReceiptOut(
                doc_type=row.doc_type,
                stage_code=row.stage_code,
                received=bool(row.is_received),
                received_date=row.received_date,
            )
            for row in docs
        ],
        expected_timeline_note=expected_note,
    )


@router.get("/masters-performance", response_model=PublicMastersPerformanceResponse)
def public_masters_performance(session: Session = Depends(get_session)):
    master_stage_rows = session.exec(
        select(StageEvent.stage_code).where(
            (StageEvent.master_office_involved == True) | (StageEvent.stage_code.ilike("%MASTER%"))
        )
    ).all()
    master_stage_codes = {row for row in master_stage_rows}

    duration_rows = session.exec(
        select(StageEvent.stage_code, func.avg(StageEvent.duration_days))
        .where((StageEvent.master_office_involved == True) | (StageEvent.stage_code.ilike("%MASTER%")))
        .group_by(StageEvent.stage_code)
        .order_by(StageEvent.stage_code.asc())
    ).all()
    avg_master_stage_durations = [
        AverageStageDurationItem(stage_code=stage_code, avg_duration_days=round(float(avg_days or 0.0), 2))
        for stage_code, avg_days in duration_rows
    ]

    backlog_rows: list[tuple[str, int]] = []
    if master_stage_codes:
        backlog_rows = session.exec(
            select(CaseStatus.current_stage_code, func.count())
            .where(CaseStatus.is_closed == False)
            .where(CaseStatus.current_stage_code.in_(master_stage_codes))
            .group_by(CaseStatus.current_stage_code)
            .order_by(func.count().desc())
        ).all()
    backlog_distribution = {stage: int(count) for stage, count in backlog_rows}

    trend_rows = session.exec(
        select(StageEvent.stage_end_date, StageEvent.duration_days)
        .where((StageEvent.master_office_involved == True) | (StageEvent.stage_code.ilike("%MASTER%")))
        .order_by(StageEvent.stage_end_date.asc())
    ).all()
    trend_buckets: dict[date, list[int]] = defaultdict(list)
    for stage_end, duration_days in trend_rows:
        trend_buckets[_week_start(stage_end)].append(int(duration_days or 0))

    weekly_trend = [
        TrendPoint(
            week_start=week_start,
            avg_cycle_time=None,
            avg_master_review_days=round(sum(values) / len(values), 2) if values else None,
            new_cases_count=0,
            closed_cases_count=0,
        )
        for week_start, values in sorted(trend_buckets.items())
    ]

    open_master_case_rows: list[tuple[str, str]] = []
    if master_stage_codes:
        open_master_case_rows = session.exec(
            select(CaseStatus.case_ref, CaseStatus.current_stage_code)
            .where(CaseStatus.is_closed == False)
            .where(CaseStatus.current_stage_code.in_(master_stage_codes))
        ).all()
    case_refs = [row[0] for row in open_master_case_rows]
    latest_stage_rows: list[tuple[str, date, int]] = []
    if case_refs:
        latest_stage_rows = session.exec(
            select(StageEvent.case_ref, StageEvent.stage_start_date, StageEvent.id)
            .where(StageEvent.case_ref.in_(case_refs))
            .order_by(StageEvent.case_ref.asc(), StageEvent.stage_start_date.desc(), StageEvent.id.desc())
        ).all()
    latest_start_dates: dict[str, date] = {}
    for case_ref, start_date, _event_id in latest_stage_rows:
        if case_ref not in latest_start_dates:
            latest_start_dates[case_ref] = start_date

    today = date.today()
    stuck_count = 0
    for case_ref, current_stage in open_master_case_rows:
        start_date = latest_start_dates.get(case_ref)
        days_in_stage = max((today - start_date).days, 0) if start_date else 0
        if days_in_stage > _expected_days(current_stage):
            stuck_count += 1

    return PublicMastersPerformanceResponse(
        avg_master_stage_durations=avg_master_stage_durations,
        master_backlog_distribution=backlog_distribution,
        weekly_master_review_trend=weekly_trend,
        stuck_count=stuck_count,
    )
