from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.db import get_db_path
from backend.app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_CASES = PROJECT_ROOT / "tests" / "golden_cases.yaml"


def load_golden_cases() -> dict[str, Any]:
    # The file is JSON-compatible YAML so tests do not need a YAML dependency.
    return json.loads(GOLDEN_CASES.read_text(encoding="utf-8"))


def live_client() -> TestClient:
    return TestClient(app)


def assert_live_db_exists() -> None:
    db_path = get_db_path()
    assert db_path.exists(), f"Workbench DB is missing: {db_path}"
