from __future__ import annotations
from typing import Optional
from datetime import date, datetime, timezone
from sqlmodel import SQLModel, Field, Index

class User(SQLModel, table=True):
    __tablename__ = "users"
    user_key: str = Field(primary_key=True, index=True)
    display_name: str
    role: str = Field(index=True)
    org: str
    province: Optional[str] = None
    city: Optional[str] = None
    active: bool = True
    created_at: Optional[date] = None
    username: str = Field(index=True, unique=True)
    password_hash: str

class Case(SQLModel, table=True):
    __tablename__ = "cases"
    case_ref: str = Field(primary_key=True, index=True)
    opened_date: date = Field(index=True)
    province: str = Field(index=True)
    city: str
    channel: str = Field(index=True)
    estate_value_band: str = Field(index=True)
    marital_status: str
    has_will: bool = False
    dispute_flag: bool = False
    low_liquidity_flag: bool = False
    informal_docs_flag: bool = False
    assigned_case_manager_user_key: str = Field(index=True)
    assigned_executor_user_key: str = Field(index=True)
    priority: str = Field(index=True)
    source_system: str = Field(index=True)

class Beneficiary(SQLModel, table=True):
    __tablename__ = "beneficiaries"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    beneficiary_ref: str = Field(index=True)
    display_name: str
    relationship: str
    is_minor: bool = False
    contact_channel_pref: str

class StageEvent(SQLModel, table=True):
    __tablename__ = "stage_events"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    stage_code: str = Field(index=True)
    stage_name: str
    stage_start_date: date = Field(index=True)
    stage_end_date: date = Field(index=True)
    duration_days: int
    status: str
    assigned_user_key: str = Field(index=True)
    master_office_involved: bool = False

class CaseStatus(SQLModel, table=True):
    __tablename__ = "case_status"
    case_ref: str = Field(primary_key=True, index=True)
    current_stage_code: str = Field(index=True)
    is_closed: bool = False
    last_updated: date = Field(index=True)

class Document(SQLModel, table=True):
    __tablename__ = "documents"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    stage_code: str = Field(index=True)
    doc_type: str = Field(index=True)
    is_received: bool = False
    received_date: Optional[date] = None
    verification_status: str = Field(default="Not Verified", index=True)
    rejection_reason: Optional[str] = None

class Cost(SQLModel, table=True):
    __tablename__ = "costs"
    case_ref: str = Field(primary_key=True, index=True)
    estimated_estate_value: float
    executor_fee_estimate: float
    vat_estimate: float
    admin_costs_estimate: float
    memorial_costs_estimate: float
    total_cost_estimate: float
    currency: str = "ZAR"

class KpiSnapshot(SQLModel, table=True):
    __tablename__ = "kpi_snapshot"
    case_ref: str = Field(primary_key=True, index=True)
    cycle_time_days: int = Field(index=True)
    doc_completeness_ratio: float = Field(index=True)
    masters_touchpoints: int = Field(index=True)
    dispute_flag: bool = False
    low_liquidity_flag: bool = False
    informal_docs_flag: bool = False
    source_system: str = Field(index=True)
    risk_score: int = Field(index=True)


class CaseBlocker(SQLModel, table=True):
    __tablename__ = "case_blockers"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    blocker_type: str = Field(index=True)
    reason: str
    owner_user_key: str = Field(index=True)
    next_action: str
    due_date: date = Field(index=True)
    status: str = Field(default="Open", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    resolved_at: Optional[datetime] = Field(default=None, index=True)


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_events"
    id: Optional[int] = Field(default=None, primary_key=True)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    request_id: Optional[str] = Field(default=None, index=True)
    actor_user_key: str = Field(index=True)
    action: str = Field(index=True)
    entity_type: str = Field(index=True)
    entity_id: str = Field(index=True)
    case_ref: Optional[str] = Field(default=None, index=True)
    before_json: Optional[str] = None
    after_json: Optional[str] = None


class DocumentVersion(SQLModel, table=True):
    __tablename__ = "document_versions"
    id: Optional[int] = Field(default=None, primary_key=True)
    doc_id: int = Field(index=True)
    case_ref: str = Field(index=True)
    version_no: int = Field(index=True)
    verification_status: str = Field(index=True)
    rejection_reason: Optional[str] = None
    changed_by_user_key: str = Field(index=True)
    changed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)


class CaseNotificationSubscription(SQLModel, table=True):
    __tablename__ = "case_notification_subscriptions"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    email: str = Field(index=True)
    full_name: Optional[str] = None
    is_active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)


class NotificationDelivery(SQLModel, table=True):
    __tablename__ = "notification_deliveries"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    subscription_email: str = Field(index=True)
    event_type: str = Field(index=True)
    subject: str
    message: str
    status: str = Field(default="queued", index=True)
    error_detail: Optional[str] = None
    request_id: Optional[str] = Field(default=None, index=True)
    sent_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)


class CaseExternalDependency(SQLModel, table=True):
    __tablename__ = "case_external_dependencies"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_ref: str = Field(index=True)
    dependency_type: str = Field(index=True)
    owner_user_key: str = Field(index=True)
    status: str = Field(index=True)
    reference_no: Optional[str] = None
    last_contacted_at: Optional[datetime] = Field(default=None, index=True)
    next_follow_up_due: date = Field(index=True)
    notes: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)

Index("ix_stage_case_stage", StageEvent.case_ref, StageEvent.stage_code)
Index("ix_doc_case_stage", Document.case_ref, Document.stage_code)
Index("ix_blocker_case_status", CaseBlocker.case_ref, CaseBlocker.status, CaseBlocker.due_date)
Index("ix_audit_case_time", AuditEvent.case_ref, AuditEvent.occurred_at)
Index("ix_docver_doc_version", DocumentVersion.doc_id, DocumentVersion.version_no)
Index("ux_case_subscription_email", CaseNotificationSubscription.case_ref, CaseNotificationSubscription.email, unique=True)
Index("ix_notification_case_time", NotificationDelivery.case_ref, NotificationDelivery.sent_at)
Index("ix_external_dependency_case_status", CaseExternalDependency.case_ref, CaseExternalDependency.status)
