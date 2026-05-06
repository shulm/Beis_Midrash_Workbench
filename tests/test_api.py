import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import app
from tools.common import create_schema, path_key, rebuild_library_nodes, rebuild_sections


def insert_segment(conn, work_id: int, ref: str, path: list, text: str, order: int) -> int:
    cur = conn.execute(
        """
        INSERT INTO segments(work_id, ref, he_ref, section_path, path_key, segment_order, text, text_norm)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (work_id, ref, ref, json.dumps(path), path_key(path), order, text, text),
    )
    segment_id = int(cur.lastrowid)
    conn.execute("INSERT INTO segments_fts(rowid, ref, text_norm) VALUES (?, ?, ?)", (segment_id, ref, text))
    return segment_id


def make_test_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "workbench.sqlite"
    import sqlite3

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    create_schema(conn, reset=True)
    conn.execute(
        "INSERT INTO works(title, he_title, categories_json, source_format, source_path, schema_path) VALUES (?, ?, ?, ?, ?, ?)",
        ("Shulchan Arukh, Orach Chayim", "שולחן ערוך, אורח חיים", json.dumps(["Halakhah", "Shulchan Arukh"]), "test", "", ""),
    )
    base_work_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        "INSERT INTO works(title, he_title, categories_json, source_format, source_path, schema_path) VALUES (?, ?, ?, ?, ?, ?)",
        ("Magen Avraham", "מגן אברהם", json.dumps(["Halakhah", "Shulchan Arukh", "Commentary"]), "test", "", ""),
    )
    comm_work_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        "INSERT INTO works(title, he_title, categories_json, source_format, source_path, schema_path) VALUES (?, ?, ?, ?, ?, ?)",
        ("Berakhot", "ברכות", json.dumps(["Talmud", "Bavli"]), "test", "", ""),
    )
    berakhot_work_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    base_segment_id = insert_segment(
        conn,
        base_work_id,
        "Shulchan Arukh, Orach Chayim 1:1",
        [1, 1],
        '<i data-commentator="Magen Avraham" data-order="1"></i>שלום',
        1,
    )
    comm_segment_id = insert_segment(conn, comm_work_id, "Magen Avraham 1:1", [1, 1], "פירוש", 1)
    insert_segment(conn, berakhot_work_id, "Berakhot 2a:1", ["2a", 1], "מאימתי", 1)
    rebuild_sections(conn)
    rebuild_library_nodes(conn)
    conn.execute(
        """
        INSERT INTO commentary_anchors(base_segment_id, base_ref, commentator, marker_order, label,
                                       resolved_ref, resolved_segment_id, status, raw_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            base_segment_id,
            "Shulchan Arukh, Orach Chayim 1:1",
            "Magen Avraham",
            "1",
            "מ״א",
            "Magen Avraham 1:1",
            comm_segment_id,
            "resolved",
            json.dumps({"source": "txt_commentary_marker"}),
        ),
    )
    conn.execute(
        "INSERT INTO links(source_ref, target_ref, link_type, link_source, confidence, status, raw_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            "Shulchan Arukh, Orach Chayim 1:1",
            "Magen Avraham 1:1",
            "commentary",
            "txt_commentary_marker",
            0.9,
            "structural",
            "{}",
        ),
    )
    conn.commit()
    conn.close()
    return db_path


def test_api_library_sections_commentary_and_notes(tmp_path: Path, monkeypatch) -> None:
    db_path = make_test_db(tmp_path)
    monkeypatch.setenv("SEFARIA_WORKBENCH_DB", str(db_path))
    client = TestClient(app)

    health = client.get("/api/health").json()
    assert health["ok"] is True
    assert health["counts"]["commentary_anchors"] == 1

    library = client.get("/api/library").json()
    assert [child["title"] for child in library["children"][:2]] == ["Halakhah", "Talmud"]

    sections = client.get("/api/works/1/sections").json()
    section_id = sections["flat_sections"][0]["id"]
    segment_payload = client.get(f"/api/works/1/segments?section_id={section_id}").json()
    assert segment_payload["segments"][0]["commentary_anchors"][0]["commentator"] == "Magen Avraham"

    commentary = client.get(
        "/api/commentary",
        params={"base_ref": "Shulchan Arukh, Orach Chayim 1:1", "commentator": "Magen Avraham", "order": "1"},
    ).json()
    assert commentary["ref"] == "Magen Avraham 1:1"

    note = client.post(
        "/api/notes",
        json={"ref": "Shulchan Arukh, Orach Chayim 1:1", "title": "x", "body": "y"},
    ).json()
    assert note["body"] == "y"
    listed = client.get("/api/notes", params={"ref": "Shulchan Arukh, Orach Chayim 1:1"}).json()
    assert listed[0]["title"] == "x"
