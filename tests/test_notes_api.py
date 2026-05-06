from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from backend.app.main import app
from tests.qa_helpers import load_golden_cases
from tools.common import create_schema


def test_notes_can_be_created_and_listed(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "notes.sqlite"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    create_schema(conn, reset=True)
    conn.close()

    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)
    case = load_golden_cases()["notes"]

    created = client.post("/api/notes", json=case)
    assert created.status_code == 200
    note = created.json()
    assert note["ref"] == case["ref"]
    assert note["title"] == case["title"]
    assert note["body"] == case["body"]
    assert note["created_at"]
    assert note["updated_at"]

    listed = client.get("/api/notes", params={"ref": case["ref"]})
    assert listed.status_code == 200
    notes = listed.json()
    assert len(notes) == 1
    assert notes[0]["id"] == note["id"]


def test_notes_reject_empty_body(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "notes.sqlite"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    create_schema(conn, reset=True)
    conn.close()

    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    response = TestClient(app).post("/api/notes", json={"ref": "QA Ref", "body": ""})
    assert response.status_code == 400
