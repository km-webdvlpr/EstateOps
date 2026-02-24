from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlmodel import Session, select, func

from ..core.security import hash_password
from ..models import Beneficiary, Case, CaseStatus, Cost, Document, KpiSnapshot, StageEvent, User


def _to_date(series):
    return pd.to_datetime(series, errors="coerce").dt.date


def _chunk(df, size=5000):
    for i in range(0, len(df), size):
        yield df.iloc[i : i + size]


def _table_count(session: Session, model) -> int:
    return int(session.exec(select(func.count()).select_from(model)).one() or 0)


def upsert_demo_user(
    session: Session,
    username: str,
    password: str,
    display_name: str,
    role: str,
    org: str | None = None,
    province: str | None = None,
    city: str | None = None,
    active: bool = True,
) -> User:
    user = session.exec(select(User).where(User.username == username)).first()
    if user:
        user.display_name = display_name
        user.role = role
        user.org = org
        user.province = province
        user.city = city
        user.active = active
        user.password_hash = hash_password(password)
    else:
        user = User(
            user_key=username,
            display_name=display_name,
            role=role,
            org=org,
            province=province,
            city=city,
            active=active,
            username=username,
            password_hash=hash_password(password),
        )
        session.add(user)
    session.commit()
    session.refresh(user)
    return user


def ensure_demo_users(session: Session):
    upsert_demo_user(
        session,
        username="analyst",
        password="Password123!",
        display_name="Analyst User",
        role="ANALYST",
        org="DemoOrg",
        province="Gauteng",
        city="Metro North",
        active=True,
    )
    upsert_demo_user(
        session,
        username="admin",
        password="Password123!",
        display_name="Admin User",
        role="ADMIN",
        org="DemoOrg",
        province="Western Cape",
        city="Metro South",
        active=True,
    )


def backfill_case_status_and_documents(session: Session) -> dict[str, int]:
    status_count = len(session.exec(select(CaseStatus.case_ref)).all())
    doc_count = len(session.exec(select(Document.id)).all())

    created_status = 0
    created_docs = 0

    if status_count == 0:
        case_refs = session.exec(select(Case.case_ref)).all()
        for case_ref in case_refs:
            stages = session.exec(
                select(StageEvent)
                .where(StageEvent.case_ref == case_ref)
                .order_by(StageEvent.stage_end_date.desc(), StageEvent.id.desc())
            ).all()
            if not stages:
                continue
            latest = stages[0]
            is_closed = latest.stage_code.upper().startswith("CLOSE") or latest.stage_code.upper().startswith("FINAL")
            session.add(
                CaseStatus(
                    case_ref=case_ref,
                    current_stage_code=latest.stage_code,
                    is_closed=is_closed,
                    last_updated=latest.stage_end_date,
                )
            )
            created_status += 1
        session.commit()

    if doc_count == 0:
        stage_rows = session.exec(select(StageEvent.case_ref, StageEvent.stage_code, StageEvent.stage_end_date)).all()
        for case_ref, stage_code, stage_end_date in stage_rows:
            received = (hash(f"{case_ref}:{stage_code}") % 100) < 82
            verification_status = "Verified" if received else "Not Verified"
            session.add(
                Document(
                    case_ref=case_ref,
                    stage_code=stage_code,
                    doc_type=f"Checklist {stage_code}",
                    is_received=received,
                    received_date=stage_end_date if received else None,
                    verification_status=verification_status,
                    rejection_reason=None,
                )
            )
            created_docs += 1
        session.commit()

    return {"created_status": created_status, "created_docs": created_docs}


def seed_from_zip(session: Session, zip_path: str, *, create_demo_users: bool = True) -> dict:
    zp = Path(zip_path)
    if not zp.exists():
        return {"seeded": False, "reason": f"Seed zip not found at {zip_path}"}

    existing_case = session.exec(select(Case.case_ref).limit(1)).first()

    with zipfile.ZipFile(zp, "r") as z:

        def read_csv(name: str) -> pd.DataFrame:
            with z.open(name) as f:
                return pd.read_csv(io.TextIOWrapper(f, encoding="utf-8"))

        users = read_csv("users.csv")
        cases = read_csv("cases.csv")
        beneficiaries = read_csv("beneficiaries.csv")
        stage_events = read_csv("stage_events.csv")
        status = read_csv("case_status.csv")
        documents = read_csv("documents.csv")
        costs = read_csv("costs.csv")
        kpis = read_csv("kpi_snapshot.csv")

    users["username"] = users["user_key"].str.lower()
    users["password_hash"] = users["role"].apply(lambda _r: hash_password("Password123!"))
    users["created_at"] = _to_date(users["created_at"])

    for part in _chunk(users, 1000):
        payload = [
            {
                "user_key": str(r.user_key),
                "display_name": str(r.display_name),
                "role": str(r.role),
                "org": str(r.org),
                "province": (str(r.province) if pd.notna(r.province) else None),
                "city": (str(r.city) if pd.notna(r.city) else None),
                "active": bool(r.active),
                "created_at": (r.created_at if isinstance(r.created_at, date) else None),
                "username": str(r.username),
                "password_hash": str(r.password_hash),
            }
            for r in part.itertuples(index=False)
        ]
        stmt = pg_insert(User).values(payload).on_conflict_do_nothing(index_elements=["user_key"])
        session.exec(stmt)
        session.commit()

    cases["opened_date"] = _to_date(cases["opened_date"])
    for part in _chunk(cases, 1000):
        payload = [
            {
                "case_ref": str(r.case_ref),
                "opened_date": (r.opened_date if isinstance(r.opened_date, date) else None),
                "province": str(r.province),
                "city": str(r.city),
                "channel": str(r.channel),
                "estate_value_band": str(r.estate_value_band),
                "marital_status": str(r.marital_status),
                "has_will": bool(r.has_will),
                "dispute_flag": bool(r.dispute_flag),
                "low_liquidity_flag": bool(r.low_liquidity_flag),
                "informal_docs_flag": bool(r.informal_docs_flag),
                "assigned_case_manager_user_key": str(r.assigned_case_manager_user_key),
                "assigned_executor_user_key": str(r.assigned_executor_user_key),
                "priority": str(r.priority),
                "source_system": str(r.source_system),
            }
            for r in part.itertuples(index=False)
        ]
        stmt = pg_insert(Case).values(payload).on_conflict_do_nothing(index_elements=["case_ref"])
        session.exec(stmt)
        session.commit()

    beneficiaries_count_before = _table_count(session, Beneficiary)
    if beneficiaries_count_before == 0:
        for part in _chunk(beneficiaries, 10000):
            session.add_all(
                [
                    Beneficiary(
                        case_ref=str(r.case_ref),
                        beneficiary_ref=str(r.beneficiary_ref),
                        display_name=str(r.display_name),
                        relationship=str(r.relationship),
                        is_minor=bool(r.is_minor),
                        contact_channel_pref=str(r.contact_channel_pref),
                    )
                    for r in part.itertuples(index=False)
                ]
            )
            session.commit()

    stage_events["stage_start_date"] = _to_date(stage_events["stage_start_date"])
    stage_events["stage_end_date"] = _to_date(stage_events["stage_end_date"])
    stage_events_count_before = _table_count(session, StageEvent)
    if stage_events_count_before == 0:
        for part in _chunk(stage_events, 10000):
            session.add_all(
                [
                    StageEvent(
                        case_ref=str(r.case_ref),
                        stage_code=str(r.stage_code),
                        stage_name=str(r.stage_name),
                        stage_start_date=r.stage_start_date,
                        stage_end_date=r.stage_end_date,
                        duration_days=int(r.duration_days),
                        status=str(r.status),
                        assigned_user_key=str(r.assigned_user_key),
                        master_office_involved=bool(r.master_office_involved),
                    )
                    for r in part.itertuples(index=False)
                ]
            )
            session.commit()

    status["last_updated"] = _to_date(status["last_updated"])
    status = status.drop_duplicates(subset=["case_ref"], keep="last")
    for part in _chunk(status, 1000):
        payload = [
            {
                "case_ref": str(r.case_ref),
                "current_stage_code": str(r.current_stage_code),
                "is_closed": bool(r.is_closed),
                "last_updated": (
                    r.last_updated if isinstance(r.last_updated, date) else date.today()
                ),
            }
            for r in part.itertuples(index=False)
        ]
        stmt = pg_insert(CaseStatus).values(payload).on_conflict_do_nothing(
            index_elements=["case_ref"]
        )
        session.exec(stmt)
        session.commit()

    documents_count_before = _table_count(session, Document)
    if documents_count_before == 0:
        for part in _chunk(documents, 20000):
            session.add_all(
                [
                    Document(
                        case_ref=str(r.case_ref),
                        stage_code=str(r.stage_code),
                        doc_type=str(r.doc_type),
                        is_received=bool(r.is_received),
                        received_date=None,
                        verification_status=str(r.verification_status),
                        rejection_reason=None
                        if pd.isna(getattr(r, "rejection_reason", None))
                        else str(r.rejection_reason),
                    )
                    for r in part.itertuples(index=False)
                ]
            )
            session.commit()

    for part in _chunk(costs, 5000):
        payload = [
            {
                "case_ref": str(r.case_ref),
                "estimated_estate_value": float(r.estimated_estate_value),
                "executor_fee_estimate": float(r.executor_fee_estimate),
                "vat_estimate": float(r.vat_estimate),
                "admin_costs_estimate": float(r.admin_costs_estimate),
                "memorial_costs_estimate": float(r.memorial_costs_estimate),
                "total_cost_estimate": float(r.total_cost_estimate),
                "currency": str(r.currency),
            }
            for r in part.itertuples(index=False)
        ]
        stmt = pg_insert(Cost).values(payload).on_conflict_do_nothing(index_elements=["case_ref"])
        session.exec(stmt)
        session.commit()

    for part in _chunk(kpis, 5000):
        payload = [
            {
                "case_ref": str(r.case_ref),
                "cycle_time_days": int(r.cycle_time_days),
                "doc_completeness_ratio": float(r.doc_completeness_ratio),
                "masters_touchpoints": int(r.masters_touchpoints),
                "dispute_flag": bool(r.dispute_flag),
                "low_liquidity_flag": bool(r.low_liquidity_flag),
                "informal_docs_flag": bool(r.informal_docs_flag),
                "source_system": str(r.source_system),
                "risk_score": int(r.risk_score),
            }
            for r in part.itertuples(index=False)
        ]
        stmt = pg_insert(KpiSnapshot).values(payload).on_conflict_do_nothing(index_elements=["case_ref"])
        session.exec(stmt)
        session.commit()

    backfill = backfill_case_status_and_documents(session)

    if create_demo_users:
        ensure_demo_users(session)

    return {"seeded": not bool(existing_case), "zip_path": str(zp), **backfill}
