from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, func, select

from ..db import get_session
from ..models import Case, CaseBlocker, CaseStatus, Document, KpiSnapshot, StageEvent, User
from ..services.authz import require_internal_user
from ..schemas import (
    AdvancedStuckCaseItem,
    AtRiskCaseNowItem,
    AverageStageDurationItem,
    BacklogRagSummary,
    BlockerBurdenItem,
    BottleneckHeatmapItem,
    BottleneckHeatmapResponse,
    DocumentCompletenessSummary,
    ExecutorPerformanceInsightsResponse,
    ExecutorPerformanceItem,
    ExecutorPerformanceSummary,
    ExecutorPerformanceResponse,
    MastersMetrics,
    OperationsControlTowerResponse,
    PortfolioAnalytics,
    RiskDistributionItem,
    RiskDistributionResponse,
    StageAgingSummaryItem,
    StuckCaseItem,
    StuckCasesResponse,
    TrendPoint,
    TrendsResponse,
)

router = APIRouter(
    prefix="/analytics",
    tags=["analytics"],
    dependencies=[Depends(require_internal_user)],
)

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


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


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


def _risk_band(score: int | None) -> str:
    value = int(score or 0)
    if value >= 70:
        return "high"
    if value >= 40:
        return "medium"
    return "low"


def _derived_risk_score(dispute_flag: bool, low_liquidity_flag: bool, informal_docs_flag: bool) -> int:
    score = 20
    if dispute_flag:
        score += 40
    if low_liquidity_flag:
        score += 20
    if informal_docs_flag:
        score += 20
    return min(score, 100)


def _latest_stage_start_by_case(session: Session, case_refs: list[str]) -> dict[str, date]:
    if not case_refs:
        return {}
    rows = session.exec(
        select(
            StageEvent.case_ref,
            StageEvent.stage_start_date,
            StageEvent.id,
        )
        .where(StageEvent.case_ref.in_(case_refs))
        .order_by(StageEvent.case_ref.asc(), StageEvent.stage_start_date.desc(), StageEvent.id.desc())
    ).all()
    latest: dict[str, date] = {}
    for case_ref, stage_start, _stage_id in rows:
        if case_ref not in latest:
            latest[case_ref] = stage_start
    return latest


def _derived_cycle_days_by_case(session: Session, case_refs: list[str]) -> dict[str, int]:
    if not case_refs:
        return {}
    rows = session.exec(
        select(StageEvent.case_ref, func.sum(StageEvent.duration_days))
        .where(StageEvent.case_ref.in_(case_refs))
        .group_by(StageEvent.case_ref)
    ).all()
    return {case_ref: int(total_days or 0) for case_ref, total_days in rows}


def _percentile(values: list[int], percentile: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    sorted_values = sorted(values)
    # Linear interpolation between closest ranks keeps output stable across sample sizes.
    rank = (len(sorted_values) - 1) * percentile
    lower = int(rank)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = rank - lower
    return float(sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight)


def _rag_state(days_in_stage: int, expected_days: int) -> str:
    if days_in_stage <= expected_days:
        return "green"
    if days_in_stage <= int(expected_days * 1.5):
        return "amber"
    return "red"


@router.get("/portfolio", response_model=PortfolioAnalytics)
def portfolio_analytics(session: Session = Depends(get_session)):
    backlog_rows = session.exec(
        select(CaseStatus.current_stage_code, func.count())
        .where(CaseStatus.is_closed == False)
        .group_by(CaseStatus.current_stage_code)
        .order_by(func.count().desc())
    ).all()
    backlog_by_stage = {row[0]: int(row[1]) for row in backlog_rows}

    duration_rows = session.exec(
        select(StageEvent.stage_code, func.avg(StageEvent.duration_days))
        .group_by(StageEvent.stage_code)
        .order_by(StageEvent.stage_code.asc())
    ).all()
    avg_stage_durations = [
        AverageStageDurationItem(stage_code=row[0], avg_duration_days=round(float(row[1] or 0), 2))
        for row in duration_rows
    ]

    kpi_count = int(session.exec(select(func.count()).select_from(KpiSnapshot)).one() or 0)
    if kpi_count > 0:
        stuck_rows = session.exec(
            select(
                CaseStatus.case_ref,
                CaseStatus.current_stage_code,
                KpiSnapshot.cycle_time_days,
                KpiSnapshot.risk_score,
            )
            .join(KpiSnapshot, KpiSnapshot.case_ref == CaseStatus.case_ref, isouter=True)
            .where(CaseStatus.is_closed == False)
            .where(KpiSnapshot.cycle_time_days >= 120)
            .order_by(KpiSnapshot.cycle_time_days.desc())
            .limit(25)
        ).all()
        stuck_cases = [
            StuckCaseItem(
                case_ref=row[0],
                current_stage_code=row[1],
                cycle_time_days=int(row[2] or 0),
                risk_score=int(row[3] or 0),
            )
            for row in stuck_rows
        ]
    else:
        derived_stuck_rows = session.exec(
            select(
                CaseStatus.case_ref,
                CaseStatus.current_stage_code,
                func.sum(StageEvent.duration_days).label("cycle_days"),
            )
            .join(StageEvent, StageEvent.case_ref == CaseStatus.case_ref)
            .where(CaseStatus.is_closed == False)
            .group_by(CaseStatus.case_ref, CaseStatus.current_stage_code)
            .having(func.sum(StageEvent.duration_days) >= 120)
            .order_by(func.sum(StageEvent.duration_days).desc())
            .limit(25)
        ).all()
        stuck_cases = [
            StuckCaseItem(
                case_ref=row[0],
                current_stage_code=row[1],
                cycle_time_days=int(row[2] or 0),
                risk_score=0,
            )
            for row in derived_stuck_rows
        ]

    total_docs = int(session.exec(select(func.count()).select_from(Document)).one() or 0)
    received_docs = int(
        session.exec(select(func.count()).select_from(Document).where(Document.is_received == True)).one() or 0
    )
    verified_docs = int(
        session.exec(select(func.count()).select_from(Document).where(Document.verification_status == "Verified")).one()
        or 0
    )
    missing_docs = max(total_docs - received_docs, 0)
    completeness_ratio = (received_docs / total_docs) if total_docs else 0.0

    if kpi_count > 0:
        masters_cases = int(
            session.exec(
                select(func.count()).select_from(KpiSnapshot).where(KpiSnapshot.masters_touchpoints > 0)
            ).one()
            or 0
        )
        avg_touchpoints = float(session.exec(select(func.avg(KpiSnapshot.masters_touchpoints))).one() or 0.0)
        high_masters_friction = int(
            session.exec(
                select(func.count()).select_from(KpiSnapshot).where(KpiSnapshot.masters_touchpoints >= 3)
            ).one()
            or 0
        )
    else:
        masters_cases = int(
            session.exec(
                select(func.count(func.distinct(StageEvent.case_ref))).where(StageEvent.master_office_involved == True)
            ).one()
            or 0
        )
        touchpoints_sq = (
            select(
                StageEvent.case_ref.label("case_ref"),
                func.count().label("touchpoints"),
            )
            .where(StageEvent.master_office_involved == True)
            .group_by(StageEvent.case_ref)
            .subquery("t")
        )
        avg_touchpoints = float(session.exec(select(func.avg(touchpoints_sq.c.touchpoints))).one() or 0.0)
        high_masters_friction = int(
            session.exec(
                select(func.count()).select_from(
                    select(
                        StageEvent.case_ref.label("case_ref"),
                        func.count().label("touchpoints"),
                    )
                    .where(StageEvent.master_office_involved == True)
                    .group_by(StageEvent.case_ref)
                    .having(func.count() >= 3)
                    .subquery("m")
                )
            ).one()
            or 0
        )

    return PortfolioAnalytics(
        backlog_by_stage=backlog_by_stage,
        avg_stage_durations=avg_stage_durations,
        stuck_cases=stuck_cases,
        doc_completeness=DocumentCompletenessSummary(
            total_docs=total_docs,
            received_docs=received_docs,
            verified_docs=verified_docs,
            missing_docs=missing_docs,
            completeness_ratio=round(completeness_ratio, 4),
        ),
        masters_metrics=MastersMetrics(
            cases_with_masters_touchpoint=masters_cases,
            avg_masters_touchpoints=round(avg_touchpoints, 2),
            high_friction_cases=high_masters_friction,
        ),
    )


@router.get("/trends", response_model=TrendsResponse)
def analytics_trends(session: Session = Depends(get_session)):
    weekly: dict[date, dict[str, float | int]] = defaultdict(
        lambda: {
            "cycle_sum": 0.0,
            "cycle_count": 0,
            "master_sum": 0.0,
            "master_count": 0,
            "new_cases_count": 0,
            "closed_cases_count": 0,
        }
    )

    new_case_rows = session.exec(select(Case.opened_date, func.count()).group_by(Case.opened_date)).all()
    for opened_day, count in new_case_rows:
        bucket = weekly[_week_start(opened_day)]
        bucket["new_cases_count"] += int(count or 0)

    closed_rows = session.exec(
        select(CaseStatus.last_updated, func.count())
        .where(CaseStatus.is_closed == True)
        .group_by(CaseStatus.last_updated)
    ).all()
    for close_day, count in closed_rows:
        bucket = weekly[_week_start(close_day)]
        bucket["closed_cases_count"] += int(count or 0)

    kpi_count = int(session.exec(select(func.count()).select_from(KpiSnapshot)).one() or 0)
    if kpi_count > 0:
        cycle_rows = session.exec(
            select(CaseStatus.last_updated, KpiSnapshot.cycle_time_days)
            .join(KpiSnapshot, KpiSnapshot.case_ref == CaseStatus.case_ref)
            .where(CaseStatus.is_closed == True)
        ).all()
    else:
        derived_cycle_sq = (
            select(StageEvent.case_ref.label("case_ref"), func.sum(StageEvent.duration_days).label("cycle_days"))
            .group_by(StageEvent.case_ref)
            .subquery("derived_cycle")
        )
        cycle_rows = session.exec(
            select(CaseStatus.last_updated, derived_cycle_sq.c.cycle_days)
            .join(derived_cycle_sq, derived_cycle_sq.c.case_ref == CaseStatus.case_ref)
            .where(CaseStatus.is_closed == True)
        ).all()

    for close_day, cycle_days in cycle_rows:
        bucket = weekly[_week_start(close_day)]
        bucket["cycle_sum"] += float(cycle_days or 0)
        bucket["cycle_count"] += 1

    master_rows = session.exec(
        select(StageEvent.stage_end_date, StageEvent.duration_days).where(StageEvent.master_office_involved == True)
    ).all()
    for stage_end_day, duration_days in master_rows:
        bucket = weekly[_week_start(stage_end_day)]
        bucket["master_sum"] += float(duration_days or 0)
        bucket["master_count"] += 1

    items: list[TrendPoint] = []
    for week in sorted(weekly.keys()):
        bucket = weekly[week]
        cycle_count = int(bucket["cycle_count"])
        master_count = int(bucket["master_count"])
        items.append(
            TrendPoint(
                week_start=week,
                avg_cycle_time=round(float(bucket["cycle_sum"]) / cycle_count, 2) if cycle_count else None,
                avg_master_review_days=round(float(bucket["master_sum"]) / master_count, 2) if master_count else None,
                new_cases_count=int(bucket["new_cases_count"]),
                closed_cases_count=int(bucket["closed_cases_count"]),
            )
        )

    return TrendsResponse(items=items)


@router.get("/risk-distribution", response_model=RiskDistributionResponse)
def risk_distribution(session: Session = Depends(get_session)):
    kpi_count = int(session.exec(select(func.count()).select_from(KpiSnapshot)).one() or 0)

    if kpi_count > 0:
        rows = session.exec(
            select(
                Case.province,
                Case.source_system,
                Case.assigned_executor_user_key,
                KpiSnapshot.risk_score,
            )
            .join(KpiSnapshot, KpiSnapshot.case_ref == Case.case_ref, isouter=True)
        ).all()
        grouped: dict[tuple[str, str, str, str], int] = defaultdict(int)
        for province, source_system, executor_key, risk_score in rows:
            grouped[(_risk_band(risk_score), province, source_system, executor_key)] += 1
    else:
        rows = session.exec(
            select(
                Case.province,
                Case.source_system,
                Case.assigned_executor_user_key,
                Case.dispute_flag,
                Case.low_liquidity_flag,
                Case.informal_docs_flag,
            )
        ).all()
        grouped = defaultdict(int)
        for province, source_system, executor_key, dispute_flag, low_liquidity_flag, informal_docs_flag in rows:
            score = _derived_risk_score(dispute_flag, low_liquidity_flag, informal_docs_flag)
            grouped[(_risk_band(score), province, source_system, executor_key)] += 1

    user_names = {
        user_key: display_name
        for user_key, display_name in session.exec(select(User.user_key, User.display_name)).all()
    }
    items = [
        RiskDistributionItem(
            risk_band=risk_band,
            province=province,
            source_system=source_system,
            executor=user_names.get(executor_key, executor_key),
            count=count,
        )
        for (risk_band, province, source_system, executor_key), count in grouped.items()
    ]
    items.sort(key=lambda row: (row.province, row.source_system, row.executor, row.risk_band))
    return RiskDistributionResponse(items=items)


@router.get("/executor-performance", response_model=ExecutorPerformanceResponse)
def executor_performance(session: Session = Depends(get_session)):
    active_rows = session.exec(
        select(
            Case.case_ref,
            Case.assigned_executor_user_key,
            CaseStatus.current_stage_code,
            KpiSnapshot.cycle_time_days,
            KpiSnapshot.risk_score,
        )
        .join(CaseStatus, CaseStatus.case_ref == Case.case_ref)
        .join(KpiSnapshot, KpiSnapshot.case_ref == Case.case_ref, isouter=True)
        .where(CaseStatus.is_closed == False)
    ).all()

    case_refs = [row[0] for row in active_rows]
    latest_stage_start = _latest_stage_start_by_case(session, case_refs)
    derived_cycle = _derived_cycle_days_by_case(session, case_refs)
    user_names = {
        user_key: display_name
        for user_key, display_name in session.exec(select(User.user_key, User.display_name)).all()
    }

    today = date.today()
    metrics: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {
            "active_cases": 0,
            "cycle_sum": 0.0,
            "high_risk_count": 0,
            "sla_breach_count": 0,
        }
    )

    for case_ref, executor_key, current_stage, cycle_time_days, risk_score in active_rows:
        days_in_stage = 0
        if case_ref in latest_stage_start:
            days_in_stage = max((today - latest_stage_start[case_ref]).days, 0)
        expected_days = _expected_days(current_stage)

        cycle_days = int(cycle_time_days) if cycle_time_days is not None else int(derived_cycle.get(case_ref, 0))
        risk_value = int(risk_score) if risk_score is not None else 0

        bucket = metrics[executor_key]
        bucket["active_cases"] += 1
        bucket["cycle_sum"] += cycle_days
        bucket["high_risk_count"] += 1 if _risk_band(risk_value) == "high" else 0
        bucket["sla_breach_count"] += 1 if days_in_stage > expected_days else 0

    items: list[ExecutorPerformanceItem] = []
    for executor_key, bucket in metrics.items():
        active_cases = int(bucket["active_cases"])
        if active_cases == 0:
            continue
        items.append(
            ExecutorPerformanceItem(
                executor_name=user_names.get(executor_key, executor_key),
                active_cases=active_cases,
                avg_cycle_time=round(float(bucket["cycle_sum"]) / active_cases, 2),
                high_risk_pct=round((int(bucket["high_risk_count"]) / active_cases) * 100, 2),
                sla_breach_pct=round((int(bucket["sla_breach_count"]) / active_cases) * 100, 2),
            )
        )

    items.sort(key=lambda row: (row.active_cases, row.sla_breach_pct, row.high_risk_pct), reverse=True)
    return ExecutorPerformanceResponse(items=items)


@router.get("/executor-performance-insights", response_model=ExecutorPerformanceInsightsResponse)
def executor_performance_insights(
    province: str | None = Query(default=None),
    source_system: str | None = Query(default=None),
    risk_band: str | None = Query(default=None),
    q: str | None = Query(default=None),
    session: Session = Depends(get_session),
):
    active_rows = session.exec(
        select(
            Case.case_ref,
            Case.assigned_executor_user_key,
            CaseStatus.current_stage_code,
            KpiSnapshot.cycle_time_days,
            KpiSnapshot.risk_score,
            Case.province,
            Case.source_system,
            Case.dispute_flag,
            Case.low_liquidity_flag,
            Case.informal_docs_flag,
        )
        .join(CaseStatus, CaseStatus.case_ref == Case.case_ref)
        .join(KpiSnapshot, KpiSnapshot.case_ref == Case.case_ref, isouter=True)
        .where(CaseStatus.is_closed == False)
    ).all()

    case_refs = [row[0] for row in active_rows]
    latest_stage_start = _latest_stage_start_by_case(session, case_refs)
    derived_cycle = _derived_cycle_days_by_case(session, case_refs)
    user_names = {
        user_key: display_name
        for user_key, display_name in session.exec(select(User.user_key, User.display_name)).all()
    }

    available_provinces = sorted({row[5] for row in active_rows})
    available_source_systems = sorted({row[6] for row in active_rows})
    available_risk_bands = ["low", "medium", "high"]

    normalized_q = q.strip().lower() if q else None
    normalized_band = risk_band.lower().strip() if risk_band else None
    today = date.today()

    executor_buckets: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {
            "active_cases": 0,
            "cycle_sum": 0.0,
            "high_risk_count": 0,
            "sla_breach_count": 0,
        }
    )
    cycle_samples: list[int] = []
    high_risk_cases = 0
    sla_breach_cases = 0
    total_cases = 0

    for (
        case_ref,
        executor_key,
        current_stage,
        cycle_time_days,
        risk_score,
        case_province,
        case_source_system,
        dispute_flag,
        low_liquidity_flag,
        informal_docs_flag,
    ) in active_rows:
        if province and case_province != province:
            continue
        if source_system and case_source_system != source_system:
            continue

        risk_value = int(risk_score) if risk_score is not None else _derived_risk_score(
            dispute_flag=bool(dispute_flag),
            low_liquidity_flag=bool(low_liquidity_flag),
            informal_docs_flag=bool(informal_docs_flag),
        )
        case_risk_band = _risk_band(risk_value)
        if normalized_band and case_risk_band != normalized_band:
            continue

        executor_name = user_names.get(executor_key, executor_key)
        if normalized_q and normalized_q not in executor_name.lower():
            continue

        cycle_days = int(cycle_time_days) if cycle_time_days is not None else int(derived_cycle.get(case_ref, 0))
        days_in_stage = 0
        if case_ref in latest_stage_start:
            days_in_stage = max((today - latest_stage_start[case_ref]).days, 0)
        expected_days = _expected_days(current_stage)
        sla_breached = days_in_stage > expected_days
        high_risk = case_risk_band == "high"

        bucket = executor_buckets[executor_name]
        bucket["active_cases"] += 1
        bucket["cycle_sum"] += cycle_days
        bucket["high_risk_count"] += 1 if high_risk else 0
        bucket["sla_breach_count"] += 1 if sla_breached else 0

        cycle_samples.append(cycle_days)
        total_cases += 1
        high_risk_cases += 1 if high_risk else 0
        sla_breach_cases += 1 if sla_breached else 0

    items: list[ExecutorPerformanceItem] = []
    for executor_name, bucket in executor_buckets.items():
        active_cases = int(bucket["active_cases"])
        if active_cases == 0:
            continue
        items.append(
            ExecutorPerformanceItem(
                executor_name=executor_name,
                active_cases=active_cases,
                avg_cycle_time=round(float(bucket["cycle_sum"]) / active_cases, 2),
                high_risk_pct=round((int(bucket["high_risk_count"]) / active_cases) * 100, 2),
                sla_breach_pct=round((int(bucket["sla_breach_count"]) / active_cases) * 100, 2),
            )
        )

    items.sort(key=lambda row: (row.active_cases, row.sla_breach_pct, row.high_risk_pct), reverse=True)
    summary = ExecutorPerformanceSummary(
        median_cycle_time=round(float(median(cycle_samples)) if cycle_samples else 0.0, 2),
        average_cycle_time=round((sum(cycle_samples) / len(cycle_samples)) if cycle_samples else 0.0, 2),
        sla_breach_rate=round((sla_breach_cases / total_cases) * 100, 2) if total_cases else 0.0,
        high_risk_rate=round((high_risk_cases / total_cases) * 100, 2) if total_cases else 0.0,
        total_executors=len(items),
    )
    return ExecutorPerformanceInsightsResponse(
        items=items,
        summary=summary,
        available_provinces=available_provinces,
        available_source_systems=available_source_systems,
        available_risk_bands=available_risk_bands,
    )


@router.get("/stuck-cases", response_model=StuckCasesResponse)
def stuck_cases(session: Session = Depends(get_session)):
    rows = session.exec(
        select(
            CaseStatus.case_ref,
            CaseStatus.current_stage_code,
            KpiSnapshot.risk_score,
        )
        .join(KpiSnapshot, KpiSnapshot.case_ref == CaseStatus.case_ref, isouter=True)
        .where(CaseStatus.is_closed == False)
    ).all()

    case_refs = [row[0] for row in rows]
    latest_stage_start = _latest_stage_start_by_case(session, case_refs)
    today = date.today()

    stuck: list[AdvancedStuckCaseItem] = []
    for case_ref, current_stage, risk_score in rows:
        stage_start = latest_stage_start.get(case_ref)
        days_in_stage = max((today - stage_start).days, 0) if stage_start else 0
        expected_days = _expected_days(current_stage)
        if days_in_stage > expected_days:
            stuck.append(
                AdvancedStuckCaseItem(
                    case_ref=case_ref,
                    stage=current_stage,
                    days_in_stage=days_in_stage,
                    expected_days=expected_days,
                    risk_score=int(risk_score or 0),
                )
            )

    stuck.sort(key=lambda row: (row.days_in_stage - row.expected_days, row.risk_score), reverse=True)
    return StuckCasesResponse(items=stuck[:100])


@router.get("/bottleneck-heatmap", response_model=BottleneckHeatmapResponse)
def bottleneck_heatmap(session: Session = Depends(get_session)):
    rows = session.exec(
        select(StageEvent.stage_code, func.avg(StageEvent.duration_days), func.count())
        .group_by(StageEvent.stage_code)
        .order_by(StageEvent.stage_code.asc())
    ).all()

    items: list[BottleneckHeatmapItem] = []
    for stage_code, avg_days, _count in rows:
        expected_days = _expected_days(stage_code)
        avg_value = float(avg_days or 0.0)
        pressure_ratio = (avg_value / expected_days) if expected_days else 0.0
        items.append(
            BottleneckHeatmapItem(
                stage=stage_code,
                avg_days=round(avg_value, 2),
                expected_days=expected_days,
                pressure_ratio=round(pressure_ratio, 2),
            )
        )

    items.sort(key=lambda row: row.pressure_ratio, reverse=True)
    return BottleneckHeatmapResponse(items=items)


@router.get("/operations-control-tower", response_model=OperationsControlTowerResponse)
def operations_control_tower(session: Session = Depends(get_session)):
    active_rows = session.exec(
        select(
            CaseStatus.case_ref,
            CaseStatus.current_stage_code,
            KpiSnapshot.risk_score,
            Case.dispute_flag,
            Case.low_liquidity_flag,
            Case.informal_docs_flag,
        )
        .join(Case, Case.case_ref == CaseStatus.case_ref)
        .join(KpiSnapshot, KpiSnapshot.case_ref == CaseStatus.case_ref, isouter=True)
        .where(CaseStatus.is_closed == False)
    ).all()

    case_refs = [row[0] for row in active_rows]
    latest_stage_start = _latest_stage_start_by_case(session, case_refs)

    open_blocker_rows = session.exec(
        select(CaseBlocker.case_ref, func.count())
        .where(CaseBlocker.status == "Open")
        .group_by(CaseBlocker.case_ref)
    ).all()
    open_blockers_by_case = {case_ref: int(count) for case_ref, count in open_blocker_rows}

    blocker_rows = session.exec(
        select(CaseBlocker.blocker_type, CaseBlocker.created_at)
        .where(CaseBlocker.status == "Open")
    ).all()

    today = date.today()
    rag_counts: dict[str, int] = {"green": 0, "amber": 0, "red": 0}
    stage_days: dict[str, list[int]] = defaultdict(list)
    stage_breaches: dict[str, int] = defaultdict(int)
    at_risk: list[tuple[int, AtRiskCaseNowItem]] = []

    for (
        case_ref,
        current_stage,
        risk_score,
        dispute_flag,
        low_liquidity_flag,
        informal_docs_flag,
    ) in active_rows:
        expected_days = _expected_days(current_stage)
        stage_start = latest_stage_start.get(case_ref)
        days_in_stage = max((today - stage_start).days, 0) if stage_start else 0
        rag_state = _rag_state(days_in_stage, expected_days)
        rag_counts[rag_state] += 1

        stage_key = current_stage or "UNKNOWN"
        stage_days[stage_key].append(days_in_stage)
        if days_in_stage > expected_days:
            stage_breaches[stage_key] += 1

        derived_risk = _derived_risk_score(
            dispute_flag=bool(dispute_flag),
            low_liquidity_flag=bool(low_liquidity_flag),
            informal_docs_flag=bool(informal_docs_flag),
        )
        risk_value = int(risk_score) if risk_score is not None else derived_risk
        open_blockers = int(open_blockers_by_case.get(case_ref, 0))
        overdue_days = max(days_in_stage - expected_days, 0)

        if rag_state != "green" or risk_value >= 70 or open_blockers > 0:
            severity = (overdue_days * 2) + risk_value + (open_blockers * 10)
            at_risk.append(
                (
                    severity,
                    AtRiskCaseNowItem(
                        case_ref=case_ref,
                        current_stage_code=stage_key,
                        days_in_stage=days_in_stage,
                        expected_days=expected_days,
                        risk_score=risk_value,
                        open_blockers=open_blockers,
                        rag_state=rag_state,
                    ),
                )
            )

    stage_aging: list[StageAgingSummaryItem] = []
    for stage_code, days_list in stage_days.items():
        expected_days = _expected_days(stage_code)
        case_count = len(days_list)
        breach_count = stage_breaches.get(stage_code, 0)
        stage_aging.append(
            StageAgingSummaryItem(
                stage_code=stage_code,
                case_count=case_count,
                expected_days=expected_days,
                p50_days=round(_percentile(days_list, 0.5), 2),
                p90_days=round(_percentile(days_list, 0.9), 2),
                breach_rate=round((breach_count / case_count) * 100, 2) if case_count else 0.0,
            )
        )
    stage_aging.sort(key=lambda row: (row.breach_rate, row.p90_days, row.case_count), reverse=True)

    blocker_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"open_count": 0, "aged_over_14": 0, "aged_over_30": 0})
    for blocker_type, created_at in blocker_rows:
        bucket = blocker_buckets[blocker_type or "OTHER"]
        bucket["open_count"] += 1
        blocker_age_days = max((today - created_at.date()).days, 0)
        if blocker_age_days > 14:
            bucket["aged_over_14"] += 1
        if blocker_age_days > 30:
            bucket["aged_over_30"] += 1
    blocker_burden = [
        BlockerBurdenItem(
            blocker_type=blocker_type,
            open_count=values["open_count"],
            aged_over_14=values["aged_over_14"],
            aged_over_30=values["aged_over_30"],
        )
        for blocker_type, values in blocker_buckets.items()
    ]
    blocker_burden.sort(key=lambda row: (row.aged_over_30, row.open_count), reverse=True)

    at_risk.sort(key=lambda entry: entry[0], reverse=True)
    at_risk_cases = [row for _severity, row in at_risk[:25]]

    total_active_cases = len(active_rows)
    return OperationsControlTowerResponse(
        generated_at=datetime.now(timezone.utc),
        total_active_cases=total_active_cases,
        backlog_rag=BacklogRagSummary(
            total=total_active_cases,
            green=rag_counts["green"],
            amber=rag_counts["amber"],
            red=rag_counts["red"],
        ),
        stage_aging=stage_aging[:12],
        blocker_burden=blocker_burden[:10],
        at_risk_cases=at_risk_cases,
    )
