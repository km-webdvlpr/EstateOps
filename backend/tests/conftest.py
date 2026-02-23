from __future__ import annotations

import os
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path):
    backend_root = Path(__file__).resolve().parents[1]
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    sys.modules.pop("app", None)

    db_path = tmp_path / "estateops_test.db"
    os.environ["ENV"] = "local"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["JWT_SECRET"] = "local-dev-only-change-me"
    os.environ["AUTO_SEED_ON_STARTUP"] = "false"
    os.environ["RESET_DB_ON_STARTUP"] = "true"
    os.environ["ALLOW_DEMO_USERS"] = "true"
    os.environ["SEED_DATA_ZIP"] = str(tmp_path / "missing-seed.zip")

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
