from __future__ import annotations

import os
import sys
import importlib

import pytest
from pydantic import ValidationError


@pytest.mark.parametrize(
    "env_overrides",
    [
        {"ENV": "staging", "ALLOW_DEMO_USERS": "true"},
        {"ENV": "staging", "AUTO_SEED_ON_STARTUP": "true"},
        {"ENV": "staging", "RESET_DB_ON_STARTUP": "true"},
        {"ENV": "staging", "PUBLIC_TRACKING_ENABLED": "true", "PUBLIC_TRACKING_REQUIRE_PIN": "false"},
    ],
)
def test_non_local_blocks_unsafe_flags(env_overrides: dict[str, str]):
    original = dict(os.environ)
    try:
        os.environ.update(
            {
                "ENV": "staging",
                "JWT_SECRET": "staging-secret-123",
                "ALLOW_DEMO_USERS": "false",
                "AUTO_SEED_ON_STARTUP": "false",
                "RESET_DB_ON_STARTUP": "false",
                "PUBLIC_TRACKING_ENABLED": "false",
                "PUBLIC_TRACKING_REQUIRE_PIN": "true",
            }
        )
        os.environ.update(env_overrides)

        for module_name in list(sys.modules):
            if module_name == "app.core.config" or module_name.startswith("app.core.config.") or module_name == "app.core":
                sys.modules.pop(module_name, None)

        with pytest.raises(ValidationError):
            importlib.import_module("app.core.config")
    finally:
        os.environ.clear()
        os.environ.update(original)
