from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import app
from tests.test_api import make_test_db
from tests.qa_helpers import assert_live_db_exists, live_client


def test_preview_recent_favorite_and_library_scope(tmp_path: Path, monkeypatch) -> None:
    db_path = make_test_db(tmp_path)
    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)

    library = client.get("/api/library").json()
    assert [child["title"] for child in library["children"]] == ["Halakhah", "Talmud"]

    preview = client.get("/api/preview", params={"ref": "Shulchan Arukh, Orach Chayim 1:1"})
    assert preview.status_code == 200
    payload = preview.json()
    assert payload["exists"] is True
    assert payload["ref"] == "Shulchan Arukh, Orach Chayim 1:1"
    assert payload["text_preview"]

    recent = client.post(
        "/api/recent-refs",
        json={"ref": payload["ref"], "he_ref": payload["he_ref"], "work_title": payload["work_title"]},
    )
    assert recent.status_code == 200
    assert client.get("/api/recent-refs").json()[0]["ref"] == payload["ref"]

    favorite = client.post("/api/favorites", json={"ref": payload["ref"], "title": payload["he_ref"]})
    assert favorite.status_code == 200
    assert client.get("/api/favorites").json()[0]["ref"] == payload["ref"]


def test_notes_can_update_daily_and_delete(tmp_path: Path, monkeypatch) -> None:
    db_path = make_test_db(tmp_path)
    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)

    daily = client.post("/api/notes", json={"title": "Daily", "body": "draft", "note_type": "daily"}).json()
    assert daily["ref"] is None
    assert daily["note_type"] == "daily"

    updated = client.patch(f"/api/notes/{daily['id']}", json={"body": "updated", "tags": "qa"}).json()
    assert updated["body"] == "updated"
    assert updated["tags"] == "qa"

    delete_response = client.delete(f"/api/notes/{daily['id']}")
    assert delete_response.status_code == 200
    assert all(note["id"] != daily["id"] for note in client.get("/api/notes").json())


def test_sugya_create_add_and_export_source_packet(tmp_path: Path, monkeypatch) -> None:
    db_path = make_test_db(tmp_path)
    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)

    created = client.post(
        "/api/sugyot",
        json={"title": "QA Sugya", "root_ref": "Shulchan Arukh, Orach Chayim 1:1"},
    )
    assert created.status_code == 200
    sugya = created.json()
    assert sugya["sources"][0]["relation"] == "root"

    added = client.post(
        f"/api/sugyot/{sugya['id']}/sources",
        json={"ref": "Magen Avraham 1:1", "relation": "commentary"},
    )
    assert added.status_code == 200
    assert added.json()["relation"] == "commentary"

    packet_response = client.post(f"/api/sugyot/{sugya['id']}/export-source-packet")
    assert packet_response.status_code == 200
    packet_payload = packet_response.json()
    assert packet_payload["ok"] is True
    export_path = Path(packet_payload["path"])
    assert export_path.exists()
    packet = json.loads(export_path.read_text(encoding="utf-8"))
    assert packet["sugya"]["title"] == "QA Sugya"
    assert packet["root_ref"] == "Shulchan Arukh, Orach Chayim 1:1"
    assert {source["relation"] for source in packet["sources"]} >= {"root", "commentary"}
    assert isinstance(packet["link_summary"], dict)


def test_grouped_commentary_endpoint_resolves_marker_from_test_db(tmp_path: Path, monkeypatch) -> None:
    db_path = make_test_db(tmp_path)
    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)

    response = client.get("/api/commentary", params={"ref": "Shulchan Arukh, Orach Chayim 1:1"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["base_ref"] == "Shulchan Arukh, Orach Chayim 1:1"
    commentaries = next(group for group in payload["groups"] if group["key"] == "commentaries")
    assert commentaries["items"]
    assert commentaries["items"][0]["ref"] == "Magen Avraham 1:1"
    assert commentaries["items"][0]["status"] == "structural"
    assert commentaries["items"][0]["can_open"] is True


def test_grouped_commentary_reports_unresolved_ref_gracefully(tmp_path: Path, monkeypatch) -> None:
    db_path = make_test_db(tmp_path)
    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)

    response = client.get("/api/commentary", params={"ref": "Missing Ref 9:9"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["base_ref"] == "Missing Ref 9:9"
    assert isinstance(payload["groups"], list)
    assert payload["diagnostics"]["requested_ref"] == "Missing Ref 9:9"


def test_live_grouped_commentary_known_ref_has_openable_item() -> None:
    assert_live_db_exists()
    response = live_client().get("/api/commentary", params={"ref": "Shulchan Arukh, Orach Chayim 1:1"})
    assert response.status_code == 200
    payload = response.json()
    commentaries = next(group for group in payload["groups"] if group["key"] == "commentaries")
    assert any(item["can_open"] and item["status"] == "structural" for item in commentaries["items"])
