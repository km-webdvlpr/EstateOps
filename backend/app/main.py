from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import SQLModel, Session

from .core.config import settings
from .core.observability import register_observability
from .db import engine, init_db
from .routers import analytics, auth, cases, documents, stages
from .services.seed import ensure_demo_users, seed_from_zip

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()

    if settings.reset_db_on_startup:
        SQLModel.metadata.drop_all(engine)
        SQLModel.metadata.create_all(engine)

    if settings.auto_seed_on_startup:
        try:
            with Session(engine) as session:
                seed_from_zip(
                    session,
                    settings.seed_data_zip,
                    create_demo_users=settings.allow_demo_users,
                )
        except Exception as exc:
            print(f"[SEED_ERROR] {exc}")

    if settings.allow_demo_users:
        with Session(engine) as session:
            ensure_demo_users(session)

    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
register_observability(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|0\.0\.0\.0|(?:\d{1,3}\.){3}\d{1,3})(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(stages.router)
app.include_router(documents.router)
app.include_router(analytics.router)
