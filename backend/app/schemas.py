from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    org: str


class LoginRequest(BaseModel):
    username: str = Field(min_length=3)
    password: str = Field(min_length=4)


class MeResponse(BaseModel):
    user_key: str
    display_name: str
    role: str
    org: str


class CaseListItem(BaseModel):
    case_ref: str
    opened_date: date
    province: str
    city: str
    channel: str
    estate_value_band: str
    priority: str
    source_system: str
    current_stage_code: str
    is_closed: bool
    risk_score: int | None = None


class CaseListResponse(BaseModel):
    items: list[CaseListItem]
    total: int
    limit: int
    offset: int


class CaseDetail(BaseModel):
    case_ref: str
    opened_date: date
    province: str
    city: str
    channel: str
    estate_value_band: str
    marital_status: str
    has_will: bool
    dispute_flag: bool
    low_liquidity_flag: bool
    informal_docs_flag: bool
    assigned_case_manager_user_key: str
    assigned_executor_user_key: str
    priority: str
    source_system: str


class StageEventOut(BaseModel):
    stage_code: str
    stage_name: str
    stage_start_date: date
    stage_end_date: date
    duration_days: int
    assigned_user_key: str
    master_office_involved: bool


class DocumentOut(BaseModel):
    stage_code: str
    doc_type: str
    is_received: bool
    verification_status: str
    rejection_reason: str | None = None


class AverageStageDurationItem(BaseModel):
    stage_code: str
    avg_duration_days: float


class StuckCaseItem(BaseModel):
    case_ref: str
    current_stage_code: str
    cycle_time_days: int
    risk_score: int


class DocumentCompletenessSummary(BaseModel):
    total_docs: int
    received_docs: int
    verified_docs: int
    missing_docs: int
    completeness_ratio: float


class MastersMetrics(BaseModel):
    cases_with_masters_touchpoint: int
    avg_masters_touchpoints: float
    high_friction_cases: int


class PortfolioAnalytics(BaseModel):
    backlog_by_stage: dict[str, int]
    avg_stage_durations: list[AverageStageDurationItem]
    stuck_cases: list[StuckCaseItem]
    doc_completeness: DocumentCompletenessSummary
    masters_metrics: MastersMetrics


class TrendPoint(BaseModel):
    week_start: date
    avg_cycle_time: float | None = None
    avg_master_review_days: float | None = None
    new_cases_count: int = 0
    closed_cases_count: int = 0


class TrendsResponse(BaseModel):
    items: list[TrendPoint]


class RiskDistributionItem(BaseModel):
    risk_band: str
    province: str
    source_system: str
    executor: str
    count: int


class RiskDistributionResponse(BaseModel):
    items: list[RiskDistributionItem]


class ExecutorPerformanceItem(BaseModel):
    executor_name: str
    active_cases: int
    avg_cycle_time: float
    high_risk_pct: float
    sla_breach_pct: float


class ExecutorPerformanceResponse(BaseModel):
    items: list[ExecutorPerformanceItem]


class AdvancedStuckCaseItem(BaseModel):
    case_ref: str
    stage: str
    days_in_stage: int
    expected_days: int
    risk_score: int


class StuckCasesResponse(BaseModel):
    items: list[AdvancedStuckCaseItem]


class BottleneckHeatmapItem(BaseModel):
    stage: str
    avg_days: float
    expected_days: int
    pressure_ratio: float


class BottleneckHeatmapResponse(BaseModel):
    items: list[BottleneckHeatmapItem]


class BacklogRagSummary(BaseModel):
    total: int
    green: int
    amber: int
    red: int


class StageAgingSummaryItem(BaseModel):
    stage_code: str
    case_count: int
    expected_days: int
    p50_days: float
    p90_days: float
    breach_rate: float


class BlockerBurdenItem(BaseModel):
    blocker_type: str
    open_count: int
    aged_over_14: int
    aged_over_30: int


class AtRiskCaseNowItem(BaseModel):
    case_ref: str
    current_stage_code: str
    days_in_stage: int
    expected_days: int
    risk_score: int
    open_blockers: int
    rag_state: str


class OperationsControlTowerResponse(BaseModel):
    generated_at: datetime
    total_active_cases: int
    backlog_rag: BacklogRagSummary
    stage_aging: list[StageAgingSummaryItem]
    blocker_burden: list[BlockerBurdenItem]
    at_risk_cases: list[AtRiskCaseNowItem]


class ExecutorPerformanceSummary(BaseModel):
    median_cycle_time: float
    average_cycle_time: float
    sla_breach_rate: float
    high_risk_rate: float
    total_executors: int


class ExecutorPerformanceInsightsResponse(BaseModel):
    items: list[ExecutorPerformanceItem]
    summary: ExecutorPerformanceSummary
    available_provinces: list[str]
    available_source_systems: list[str]
    available_risk_bands: list[str]


class PublicTrackCaseSummary(BaseModel):
    case_ref: str
    province: str
    opened_date: date


class PublicStageEventOut(BaseModel):
    stage_code: str
    stage_name: str
    stage_start_date: date
    stage_end_date: date
    duration_days: int
    master_office_involved: bool


class PublicDocumentOut(BaseModel):
    stage_code: str
    doc_type: str
    is_received: bool
    verification_status: str


class PublicMilestoneOut(BaseModel):
    stage_code: str
    stage_name: str
    status_label: str
    owner_label: str
    action_summary: str
    started_on: date
    ended_on: date
    duration_days: int
    expected_days: int
    delayed_by_days: int


class PublicBlockerOut(BaseModel):
    blocker_type: str
    reason: str
    owner_label: str
    next_action: str
    status: str


class PublicActionItemOut(BaseModel):
    item_type: str
    detail: str
    due_hint: str | None = None


class PublicDocumentReceiptOut(BaseModel):
    doc_type: str
    stage_code: str
    received: bool
    received_date: date | None = None


class PublicTrackResponse(BaseModel):
    case: PublicTrackCaseSummary
    current_stage: str
    is_closed: bool
    stages: list[PublicStageEventOut]
    documents: list[PublicDocumentOut]
    milestones: list[PublicMilestoneOut] = []
    blockers: list[PublicBlockerOut] = []
    action_needed: list[PublicActionItemOut] = []
    document_receipts: list[PublicDocumentReceiptOut] = []
    expected_timeline_note: str | None = None


class ReadyResponse(BaseModel):
    status: str
    db_connected: bool
    seeded: bool
    case_count: int


class PublicMastersPerformanceResponse(BaseModel):
    avg_master_stage_durations: list[AverageStageDurationItem]
    master_backlog_distribution: dict[str, int]
    weekly_master_review_trend: list[TrendPoint]
    stuck_count: int


class CaseBlockerCreate(BaseModel):
    case_ref: str
    blocker_type: str
    reason: str
    owner_user_key: str
    next_action: str = Field(min_length=3)
    due_date: date


class CaseBlockerUpdate(BaseModel):
    status: str | None = None
    reason: str | None = None
    owner_user_key: str | None = None
    next_action: str | None = None
    due_date: date | None = None


class CaseBlockerOut(BaseModel):
    id: int
    case_ref: str
    blocker_type: str
    reason: str
    owner_user_key: str
    next_action: str
    due_date: date
    status: str
    created_at: datetime
    resolved_at: datetime | None = None


class WorkQueueItem(BaseModel):
    case_ref: str
    current_stage_code: str
    owner_user_key: str
    days_in_stage: int
    expected_days: int
    sla_state: str
    blocker_count: int
    is_closed: bool


class WorkQueueResponse(BaseModel):
    items: list[WorkQueueItem]


class AuditEventOut(BaseModel):
    id: int
    occurred_at: datetime
    request_id: str | None = None
    actor_user_key: str
    action: str
    entity_type: str
    entity_id: str
    case_ref: str | None = None
    before_json: str | None = None
    after_json: str | None = None


class DocumentVersionOut(BaseModel):
    id: int
    doc_id: int
    case_ref: str
    version_no: int
    verification_status: str
    rejection_reason: str | None = None
    changed_by_user_key: str
    changed_at: datetime


class CaseNotificationSubscriptionCreate(BaseModel):
    case_ref: str
    email: str
    full_name: str | None = None


class CaseNotificationSubscriptionUpdate(BaseModel):
    is_active: bool | None = None
    full_name: str | None = None


class CaseNotificationSubscriptionOut(BaseModel):
    id: int
    case_ref: str
    email: str
    full_name: str | None = None
    is_active: bool
    created_at: datetime


class CaseStatusChangeRequest(BaseModel):
    current_stage_code: str
    is_closed: bool | None = None
    note: str | None = None


class CaseStatusChangeResponse(BaseModel):
    case_ref: str
    current_stage_code: str
    is_closed: bool
    last_updated: date
    notified_count: int


class CaseExternalDependencyCreate(BaseModel):
    case_ref: str
    dependency_type: str
    owner_user_key: str = Field(min_length=2)
    status: str
    reference_no: str | None = None
    last_contacted_at: datetime | None = None
    next_follow_up_due: date
    notes: str = ""


class CaseExternalDependencyUpdate(BaseModel):
    owner_user_key: str | None = None
    status: str | None = None
    reference_no: str | None = None
    last_contacted_at: datetime | None = None
    next_follow_up_due: date | None = None
    notes: str | None = None


class CaseExternalDependencyOut(BaseModel):
    id: int
    case_ref: str
    dependency_type: str
    owner_user_key: str
    status: str
    reference_no: str | None = None
    last_contacted_at: datetime | None = None
    next_follow_up_due: date
    notes: str
    created_at: datetime
    updated_at: datetime


class NotificationDeliveryOut(BaseModel):
    id: int
    case_ref: str
    subscription_email: str
    event_type: str
    subject: str
    status: str
    error_detail: str | None = None
    request_id: str | None = None
    sent_at: datetime


class NotificationReliabilitySummary(BaseModel):
    total: int
    sent: int
    failed: int
    skipped: int
