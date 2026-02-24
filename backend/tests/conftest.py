from __future__ import annotations

import os
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

backend_root = Path(__file__).resolve().parents[1]
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

# Force tests to import local backend app package, not any installed "app" package.
for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        sys.modules.pop(module_name, None)


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "estateops_test.db"
    os.environ["ENV"] = "local"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["JWT_SECRET"] = "local-dev-only-change-me"
    os.environ["AUTO_SEED_ON_STARTUP"] = "false"
    os.environ["RESET_DB_ON_STARTUP"] = "true"
    os.environ["ALLOW_DEMO_USERS"] = "true"
    os.environ["PUBLIC_TRACKING_ENABLED"] = "true"
    os.environ["PUBLIC_TRACKING_REQUIRE_PIN"] = "false"
    os.environ["PUBLIC_TRACKING_PIN_SALT"] = "local-public-track-salt"
    os.environ["PUBLIC_TRACKING_RATE_LIMIT_PER_MINUTE"] = "30"
    os.environ["EMAIL_NOTIFICATIONS_ENABLED"] = "false"
    os.environ["SMTP_HOST"] = "localhost"
    os.environ["SMTP_PORT"] = "1025"
    os.environ["SMTP_USERNAME"] = ""
    os.environ["SMTP_PASSWORD"] = ""
    os.environ["SMTP_USE_TLS"] = "false"
    os.environ["EMAIL_FROM_ADDRESS"] = "no-reply@estateops.local"
    os.environ["EMAIL_SUBJECT_PREFIX"] = "[EstateOps]"
    os.environ["SEED_DATA_ZIP"] = str(tmp_path / "missing-seed.zip")

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
