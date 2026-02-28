from sqlalchemy import text
from sqlmodel import SQLModel, Session, create_engine

from .core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)


def _apply_runtime_migrations() -> None:
    # Lightweight compatibility migration for older Postgres volumes created
    # before blocker ownership fields were added to the schema.
    if not settings.database_url.startswith("postgresql"):
        return

    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE IF EXISTS case_blockers ADD COLUMN IF NOT EXISTS due_date DATE"))
        conn.execute(
            text(
                "UPDATE case_blockers SET owner_user_key = 'unassigned' "
                "WHERE owner_user_key IS NULL OR btrim(owner_user_key) = ''"
            )
        )
        conn.execute(
            text(
                "UPDATE case_blockers SET next_action = 'Pending follow-up' "
                "WHERE next_action IS NULL OR btrim(next_action) = ''"
            )
        )
        conn.execute(text("UPDATE case_blockers SET due_date = CURRENT_DATE WHERE due_date IS NULL"))
        conn.execute(text("ALTER TABLE IF EXISTS case_blockers ALTER COLUMN owner_user_key SET NOT NULL"))
        conn.execute(text("ALTER TABLE IF EXISTS case_blockers ALTER COLUMN next_action SET NOT NULL"))
        conn.execute(text("ALTER TABLE IF EXISTS case_blockers ALTER COLUMN due_date SET NOT NULL"))
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_blocker_case_status ON case_blockers (case_ref, status, due_date)")
        )


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _apply_runtime_migrations()


def get_session():
    with Session(engine) as session:
        yield session
