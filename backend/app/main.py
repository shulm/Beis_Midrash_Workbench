from __future__ import annotations

import json
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from tools.common import PATH_SEP, ensure_column, normalize_hebrew_text, normalize_ref_key, parse_path
from .db import PROJECT_ROOT, connect, get_db_path, row_to_dict


@asynccontextmanager
async def lifespan(app_: FastAPI):
    if get_db_path().exists():
        with connect() as conn:
            ensure_workspace_schema(conn)
            conn.commit()
    yield


app = FastAPI(title="Sefaria Workbench MVP", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5177",
        "http://127.0.0.1:5177",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NoteIn(BaseModel):
    ref: str | None = None
    title: str | None = None
    body: str
    tags: str | None = None
    sugya_id: int | None = None
    note_type: str | None = None


class NoteUpdate(BaseModel):
    title: str | None = None
    body: str | None = None
    tags: str | None = None
    ref: str | None = None
    sugya_id: int | None = None
    note_type: str | None = None


class RecentRefIn(BaseModel):
    ref: str
    he_ref: str | None = None
    work_title: str | None = None


class FavoriteIn(BaseModel):
    ref: str
    title: str | None = None


class SugyaIn(BaseModel):
    title: str
    description: str | None = None
    root_ref: str | None = None
    tags: str | None = None


class SugyaSourceIn(BaseModel):
    ref: str
    he_ref: str | None = None
    work_title: str | None = None
    relation: str = "manual"
    order_index: int | None = None


def parse_json_field(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def fts_query(text: str) -> str:
    norm = normalize_hebrew_text(text)
    tokens = [token.replace('"', "") for token in norm.split() if token.strip()]
    return " AND ".join(f'"{token}"*' for token in tokens)


def safe_count(conn: sqlite3.Connection, table: str) -> int:
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    except sqlite3.OperationalError:
        return 0


VISIBLE_CATEGORIES = ["Halakhah", "Responsa", "Talmud", "Tanakh"]
VISIBLE_CATEGORY_ORDER = {title: index for index, title in enumerate(VISIBLE_CATEGORIES)}
WORKFLOW_GROUP_TITLES = {
    "talmud": "תלמוד",
    "rishonim": "ראשונים",
    "tur_beit_yosef": "טור / בית יוסף",
    "shulchan_arukh": "שולחן ערוך",
    "shulchan_arukh_commentary": "מפרשי השו\"ע",
    "acharonim_responsa": "אחרונים / שו\"ת",
    "other": "אחר",
}


def ensure_workspace_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS recent_refs (
            ref TEXT PRIMARY KEY,
            he_ref TEXT,
            work_title TEXT,
            last_opened_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS favorites (
            ref TEXT PRIMARY KEY,
            title TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sugyot (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            root_ref TEXT,
            tags TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sugya_sources (
            id INTEGER PRIMARY KEY,
            sugya_id INTEGER NOT NULL,
            ref TEXT NOT NULL,
            he_ref TEXT,
            work_title TEXT,
            relation TEXT NOT NULL,
            order_index INTEGER NOT NULL,
            added_at TEXT NOT NULL,
            FOREIGN KEY(sugya_id) REFERENCES sugyot(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_recent_refs_last ON recent_refs(last_opened_at);
        CREATE INDEX IF NOT EXISTS idx_sugya_sources_sugya ON sugya_sources(sugya_id, order_index);
        """
    )
    ensure_column(conn, "notes", "sugya_id", "sugya_id INTEGER")
    ensure_column(conn, "notes", "note_type", "note_type TEXT DEFAULT 'source'")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_sugya ON notes(sugya_id)")
    for sql in [
        "CREATE INDEX IF NOT EXISTS idx_segments_ref ON segments(ref)",
        "CREATE INDEX IF NOT EXISTS idx_segments_work_path_order ON segments(work_id, path_key, segment_order)",
        "CREATE INDEX IF NOT EXISTS idx_links_source_ref ON links(source_ref)",
        "CREATE INDEX IF NOT EXISTS idx_links_target_ref ON links(target_ref)",
        "CREATE INDEX IF NOT EXISTS idx_commentary_anchors_base ON commentary_anchors(base_ref)",
        "CREATE INDEX IF NOT EXISTS idx_commentary_anchors_marker ON commentary_anchors(base_ref, commentator, marker_order)",
    ]:
        try:
            conn.execute(sql)
        except sqlite3.OperationalError:
            # Some tests build only the workspace tables; corpus indexes are optional there.
            pass


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def categories_allowed(categories: list[Any]) -> bool:
    return bool(categories) and str(categories[0]) in VISIBLE_CATEGORY_ORDER


def work_payload(row: sqlite3.Row) -> dict[str, Any]:
    item = row_to_dict(row)
    item["categories"] = parse_json_field(item.pop("categories_json", None), [])
    return item


def note_payload(row: sqlite3.Row) -> dict[str, Any]:
    item = row_to_dict(row)
    if item.get("ref") == "":
        item["ref"] = None
    return item


def plain_preview(text: str | None, limit: int = 400) -> str:
    plain = re.sub(r"<[^>]+>", " ", text or "")
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) <= limit:
        return plain
    return plain[:limit].rstrip() + "…"


def classify_work_role(work_title: str | None, categories: list[Any] | None = None) -> str:
    title = work_title or ""
    cats = [str(item) for item in (categories or [])]
    haystack = " ".join([title, *cats]).lower()
    if "talmud" in haystack or "berakhot" in haystack or "bavli" in haystack:
        return "talmud"
    if any(term in haystack for term in ["rashi", "tosafot", "ramban", "ritva", "ran", "rashba", "rosh"]):
        return "rishonim"
    if "tur" in haystack or "beit yosef" in haystack or "bach" in haystack or "darkhei moshe" in haystack:
        return "tur_beit_yosef"
    if title.startswith("Shulchan Arukh"):
        return "shulchan_arukh"
    if "shulchan arukh" in haystack and "commentary" in haystack:
        return "shulchan_arukh_commentary"
    if any(term in haystack for term in ["responsa", "teshuv", "arukh hashulchan", "mishnah berurah", "kaf hachayim"]):
        return "acharonim_responsa"
    return "other"


def raw_source(raw_json: str | None) -> str:
    raw = parse_json_field(raw_json, {})
    return str(raw.get("source", "unknown")) if isinstance(raw, dict) else "unknown"


def anchors_for_refs(conn: sqlite3.Connection, refs: list[str]) -> dict[str, list[dict[str, Any]]]:
    if not refs:
        return {}
    placeholders = ",".join("?" for _ in refs)
    rows = conn.execute(
        f"""
        SELECT id, base_ref, commentator, marker_order, label, resolved_ref,
               resolved_segment_id, status, raw_json
        FROM commentary_anchors
        WHERE base_ref IN ({placeholders})
        ORDER BY id
        """,
        refs,
    ).fetchall()
    result: dict[str, list[dict[str, Any]]] = {ref: [] for ref in refs}
    for row in rows:
        item = row_to_dict(row)
        item["source"] = raw_source(item.pop("raw_json", None))
        result.setdefault(row["base_ref"], []).append(item)
    return result


def segment_payloads(conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    refs = [row["ref"] for row in rows]
    anchors = anchors_for_refs(conn, refs)
    items = []
    for row in rows:
        item = row_to_dict(row)
        item["commentary_anchors"] = anchors.get(row["ref"], [])
        items.append(item)
    return items


def section_payload(row: sqlite3.Row) -> dict[str, Any]:
    item = row_to_dict(row)
    item["path"] = parse_json_field(item.pop("path_json", None), [])
    item["children"] = []
    return item


def build_section_tree(rows: list[sqlite3.Row]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes = {int(row["id"]): section_payload(row) for row in rows}
    roots: list[dict[str, Any]] = []
    for row in rows:
        node = nodes[int(row["id"])]
        parent_id = row["parent_id"]
        if parent_id and int(parent_id) in nodes:
            nodes[int(parent_id)]["children"].append(node)
        else:
            roots.append(node)
    for node in nodes.values():
        node["children"].sort(key=lambda child: (child["sort_order"], child["title"]))
    roots.sort(key=lambda child: (child["sort_order"], child["title"]))
    flat = sorted(nodes.values(), key=lambda child: (child["sort_order"], child["depth"], child["title"]))
    return roots, flat


def fetch_work(conn: sqlite3.Connection, work_id: int) -> sqlite3.Row:
    work = conn.execute("SELECT * FROM works WHERE id = ?", (work_id,)).fetchone()
    if not work:
        raise HTTPException(status_code=404, detail="Work not found")
    return work


def find_segment_by_ref(conn: sqlite3.Connection, ref: str) -> tuple[sqlite3.Row | None, bool]:
    row = conn.execute(
        """
        SELECT s.*, w.title AS work_title, w.he_title AS work_he_title
             , w.categories_json AS work_categories_json
        FROM segments s
        JOIN works w ON w.id = s.work_id
        WHERE s.ref = ?
        """,
        (ref,),
    ).fetchone()
    if row:
        return row, False
    target_norm = normalize_ref_key(ref)
    for candidate in conn.execute(
        """
        SELECT s.*, w.title AS work_title, w.he_title AS work_he_title
             , w.categories_json AS work_categories_json
        FROM segments s
        JOIN works w ON w.id = s.work_id
        """
    ):
        if normalize_ref_key(candidate["ref"]) == target_norm:
            return candidate, True
    return None, False


def find_segment_exact(conn: sqlite3.Connection, ref: str) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT s.*, w.title AS work_title, w.he_title AS work_he_title,
               w.categories_json AS work_categories_json
        FROM segments s
        JOIN works w ON w.id = s.work_id
        WHERE s.ref = ?
        """,
        (ref,),
    ).fetchone()


def preview_for_ref(conn: sqlite3.Connection, ref: str) -> dict[str, Any]:
    row, normalized = find_segment_by_ref(conn, ref)
    if not row:
        return {
            "ref": ref,
            "he_ref": "",
            "work_title": "",
            "text_preview": "",
            "exists": False,
            "warnings": ["ref is not imported or not yet resolved"],
        }
    warnings = ["normalized ref match"] if normalized else []
    return {
        "ref": row["ref"],
        "he_ref": row["he_ref"] or row["ref"],
        "work_title": row["work_he_title"] or row["work_title"],
        "text_preview": plain_preview(row["text"], 400),
        "exists": True,
        "warnings": warnings,
    }


def preview_for_exact_ref(conn: sqlite3.Connection, ref: str) -> tuple[dict[str, Any], sqlite3.Row | None]:
    row = find_segment_exact(conn, ref)
    if not row:
        return (
            {
                "ref": ref,
                "he_ref": "",
                "work_title": "",
                "text_preview": "",
                "exists": False,
                "warnings": ["ref is not imported or not yet resolved"],
            },
            None,
        )
    return (
        {
            "ref": row["ref"],
            "he_ref": row["he_ref"] or row["ref"],
            "work_title": row["work_he_title"] or row["work_title"],
            "text_preview": plain_preview(row["text"], 400),
            "exists": True,
            "warnings": [],
        },
        row,
    )


def commentary_item_from_ref(
    conn: sqlite3.Connection,
    ref: str,
    *,
    relation: str,
    status: str,
    source: str = "",
    marker: dict[str, Any] | None = None,
) -> dict[str, Any]:
    preview, row = preview_for_exact_ref(conn, ref)
    categories = parse_json_field(row["work_categories_json"], []) if row and "work_categories_json" in row.keys() else []
    work_title = preview["work_title"] or (row["work_title"] if row else "")
    item = {
        "ref": preview["ref"] if preview["exists"] else ref,
        "he_ref": preview["he_ref"],
        "work_title": work_title,
        "relation": relation,
        "status": status if preview["exists"] else "unresolved",
        "text_preview": preview["text_preview"],
        "can_open": bool(preview["exists"]),
        "source": source,
        "role": classify_work_role(work_title or ref, categories),
    }
    if marker:
        item["marker"] = marker
    return item


def empty_commentary_groups() -> list[dict[str, Any]]:
    return [
        {"key": "commentaries", "title": "מפרשים על הסעיף", "items": []},
        {"key": "sefaria_links", "title": "קישורי ספאריה", "items": []},
        {"key": "nearby", "title": "אותו סימן / אותו דף", "items": []},
        {"key": "acharonim_responsa", "title": "אחרונים / שו\"ת", "items": []},
    ]


def grouped_commentary_for_ref(conn: sqlite3.Connection, requested_ref: str, limit: int = 200) -> dict[str, Any]:
    base_row, normalized = find_segment_by_ref(conn, requested_ref)
    normalized_ref = base_row["ref"] if base_row else requested_ref
    diagnostics: dict[str, Any] = {
        "requested_ref": requested_ref,
        "normalized_ref": normalized_ref,
        "normalized": normalized,
        "unresolved_markers": [],
        "missing_refs": [],
    }
    groups = {group["key"]: group for group in empty_commentary_groups()}
    seen: set[str] = set()

    anchor_rows = conn.execute(
        """
        SELECT *
        FROM commentary_anchors
        WHERE base_ref = ?
        ORDER BY id
        LIMIT ?
        """,
        (normalized_ref, limit),
    ).fetchall()
    for anchor in anchor_rows:
        marker = {
            "commentator": anchor["commentator"],
            "order": anchor["marker_order"],
            "label": anchor["label"],
            "status": anchor["status"],
        }
        if not anchor["resolved_ref"]:
            diagnostics["unresolved_markers"].append(marker)
            groups["commentaries"]["items"].append(
                {
                    "ref": f"{anchor['commentator']} {anchor['marker_order']}",
                    "he_ref": anchor["label"] or "",
                    "work_title": anchor["commentator"],
                    "relation": "commentary",
                    "status": "unresolved",
                    "text_preview": "",
                    "can_open": False,
                    "source": raw_source(anchor["raw_json"]),
                    "role": "other",
                    "marker": marker,
                }
            )
            continue
        item = commentary_item_from_ref(
            conn,
            anchor["resolved_ref"],
            relation="commentary",
            status="structural",
            source=raw_source(anchor["raw_json"]),
            marker=marker,
        )
        if not item["can_open"]:
            diagnostics["missing_refs"].append(anchor["resolved_ref"])
        if item["ref"] not in seen:
            groups["commentaries"]["items"].append(item)
            seen.add(item["ref"])

    link_rows = conn.execute(
        """
        SELECT *
        FROM links
        WHERE source_ref = ? OR target_ref = ?
        ORDER BY CASE status WHEN 'structural' THEN 0 WHEN 'sefaria_original' THEN 1 ELSE 2 END, id
        LIMIT ?
        """,
        (normalized_ref, normalized_ref, limit),
    ).fetchall()
    for row in link_rows:
        other_ref = row["target_ref"] if row["source_ref"] == normalized_ref else row["source_ref"]
        if other_ref in seen:
            continue
        status = row["status"] or "unresolved"
        relation = row["link_type"] or "link"
        item = commentary_item_from_ref(
            conn,
            other_ref,
            relation=relation,
            status=status,
            source=row["link_source"] or "",
        )
        if not item["can_open"]:
            diagnostics["missing_refs"].append(other_ref)
        role = item["role"]
        if relation == "commentary" or status == "structural":
            key = "commentaries"
        elif status == "sefaria_original":
            key = "acharonim_responsa" if role == "acharonim_responsa" else "sefaria_links"
        elif role == "acharonim_responsa":
            key = "acharonim_responsa"
        else:
            key = "nearby"
        groups[key]["items"].append(item)
        seen.add(other_ref)

    return {
        "base_ref": normalized_ref,
        "groups": list(groups.values()),
        "diagnostics": diagnostics,
    }


def safe_slug(text: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9\u0590-\u05ff._-]+", "-", text.strip()).strip("-")
    return slug[:80] or "sugya"


@app.get("/api/health")
def health() -> dict[str, Any]:
    db_path = get_db_path()
    if not db_path.exists():
        return {"ok": False, "db_path": str(db_path), "error": "database not found"}
    with connect() as conn:
        ensure_workspace_schema(conn)
        counts = {
            "works": safe_count(conn, "works"),
            "segments": safe_count(conn, "segments"),
            "links": safe_count(conn, "links"),
            "notes": safe_count(conn, "notes"),
            "sections": safe_count(conn, "sections"),
            "library_nodes": safe_count(conn, "library_nodes"),
            "commentary_anchors": safe_count(conn, "commentary_anchors"),
            "recent_refs": safe_count(conn, "recent_refs"),
            "favorites": safe_count(conn, "favorites"),
            "sugyot": safe_count(conn, "sugyot"),
            "sugya_sources": safe_count(conn, "sugya_sources"),
        }
        conn.commit()
    return {"ok": True, "db_path": str(db_path), "counts": counts}


@app.get("/api/works")
def works(q: str = "") -> list[dict[str, Any]]:
    with connect() as conn:
        if q:
            needle = f"%{q}%"
            rows = conn.execute(
                """
                SELECT w.*, COUNT(s.id) AS segment_count
                FROM works w
                LEFT JOIN segments s ON s.work_id = w.id
                WHERE w.title LIKE ? OR w.he_title LIKE ?
                GROUP BY w.id
                ORDER BY w.title
                """,
                (needle, needle),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT w.*, COUNT(s.id) AS segment_count
                FROM works w
                LEFT JOIN segments s ON s.work_id = w.id
                GROUP BY w.id
                ORDER BY w.title
                """
            ).fetchall()
    return [item for row in rows if categories_allowed((item := work_payload(row)).get("categories", []))]


@app.get("/api/library")
def library() -> dict[str, Any]:
    with connect() as conn:
        node_rows = conn.execute(
            "SELECT * FROM library_nodes ORDER BY depth, sort_order, title"
        ).fetchall()
        work_rows = conn.execute(
            """
            SELECT w.*, COUNT(s.id) AS segment_count
            FROM works w
            LEFT JOIN segments s ON s.work_id = w.id
            GROUP BY w.id
            ORDER BY w.title
            """
        ).fetchall()

    root: dict[str, Any] = {
        "id": None,
        "title": "",
        "he_title": "",
        "path": [],
        "children": [],
        "works": [],
    }
    nodes: dict[int, dict[str, Any]] = {}
    nodes_by_path: dict[str, dict[str, Any]] = {}
    for row in node_rows:
        item = row_to_dict(row)
        node = {
            "id": item["id"],
            "title": item["title"],
            "he_title": item["he_title"],
            "path": parse_json_field(item["path_json"], []),
            "sort_order": item["sort_order"],
            "children": [],
            "works": [],
        }
        nodes[int(item["id"])] = node
        nodes_by_path[item["path_key"]] = node

    for row in node_rows:
        node = nodes[int(row["id"])]
        parent_id = row["parent_id"]
        if parent_id and int(parent_id) in nodes:
            nodes[int(parent_id)]["children"].append(node)
        else:
            root["children"].append(node)

    for row in work_rows:
        item = work_payload(row)
        if not categories_allowed(item.get("categories", [])):
            continue
        key = PATH_SEP.join(str(part) for part in item.get("categories", []))
        target = nodes_by_path.get(key, root)
        target["works"].append(item)

    def sort_node(node: dict[str, Any]) -> None:
        node["children"].sort(key=lambda child: (child.get("sort_order", 999999), child["title"]))
        node["works"].sort(key=lambda work: work["title"])
        for child in node["children"]:
            sort_node(child)

    sort_node(root)
    root["children"] = [
        child
        for child in sorted(
            root["children"],
            key=lambda item: VISIBLE_CATEGORY_ORDER.get(item["title"], len(VISIBLE_CATEGORY_ORDER)),
        )
        if child["title"] in VISIBLE_CATEGORY_ORDER
    ]
    return root


@app.get("/api/categories")
def categories() -> dict[str, Any]:
    return library()


@app.get("/api/works/{work_id}/sections")
def work_sections(work_id: int) -> dict[str, Any]:
    with connect() as conn:
        work = fetch_work(conn, work_id)
        rows = conn.execute(
            """
            SELECT *
            FROM sections
            WHERE work_id = ?
            ORDER BY depth, sort_order, title
            """,
            (work_id,),
        ).fetchall()
    roots, flat = build_section_tree(rows)
    return {"work": work_payload(work), "sections": roots, "flat_sections": flat}


def section_filter(conn: sqlite3.Connection, work_id: int, section_id: int | None, section: str | None) -> tuple[str, list[Any], dict[str, Any] | None]:
    if section_id is not None:
        row = conn.execute(
            "SELECT * FROM sections WHERE id = ? AND work_id = ?",
            (section_id, work_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Section not found")
        key = row["path_key"]
        return "(s.path_key = ? OR s.path_key LIKE ?)", [key, f"{key}{PATH_SEP}%"], section_payload(row)
    if section is not None:
        # Legacy first-axis filter kept for old callers.
        rows = conn.execute(
            "SELECT * FROM sections WHERE work_id = ? AND depth = 1 ORDER BY sort_order",
            (work_id,),
        ).fetchall()
        for row in rows:
            path = parse_json_field(row["path_json"], [])
            if str(row["title"]) == str(section) or (path and str(path[0]) == str(section)):
                key = row["path_key"]
                return "(s.path_key = ? OR s.path_key LIKE ?)", [key, f"{key}{PATH_SEP}%"], section_payload(row)
    return "1 = 1", [], None


@app.get("/api/works/{work_id}/segments")
def work_segments(
    work_id: int,
    offset: int = 0,
    limit: int = Query(100, le=3000),
    section_id: int | None = None,
    section: str | None = None,
) -> dict[str, Any]:
    with connect() as conn:
        work = fetch_work(conn, work_id)
        where, where_params, selected_section = section_filter(conn, work_id, section_id, section)
        rows = conn.execute(
            f"""
            SELECT s.*
            FROM segments s
            WHERE s.work_id = ? AND {where}
            ORDER BY s.segment_order
            LIMIT ? OFFSET ?
            """,
            (work_id, *where_params, limit, offset),
        ).fetchall()
        total = conn.execute(
            f"SELECT COUNT(*) FROM segments s WHERE s.work_id = ? AND {where}",
            (work_id, *where_params),
        ).fetchone()[0]
        segments = segment_payloads(conn, rows)
    return {
        "work": work_payload(work),
        "segments": segments,
        "offset": offset,
        "limit": limit,
        "total": total,
        "section": selected_section,
    }


@app.get("/api/commentary")
def commentary(
    commentator: str | None = None,
    order: str | None = None,
    ref: str | None = None,
    base_ref: str | None = None,
    source_ref: str | None = None,
) -> dict[str, Any]:
    if ref:
        with connect() as conn:
            return grouped_commentary_for_ref(conn, ref)
    resolved_base_ref = base_ref or source_ref
    if not resolved_base_ref:
        raise HTTPException(status_code=400, detail="ref or base_ref is required")
    if not commentator or order is None:
        raise HTTPException(status_code=400, detail="commentator and order are required for marker lookup")
    with connect() as conn:
        anchor = conn.execute(
            """
            SELECT *
            FROM commentary_anchors
            WHERE base_ref = ? AND commentator = ? AND marker_order = ?
            ORDER BY CASE status WHEN 'resolved' THEN 0 WHEN 'daf_fallback' THEN 1 ELSE 2 END, id
            LIMIT 1
            """,
            (resolved_base_ref, commentator, str(order)),
        ).fetchone()
        if not anchor:
            raise HTTPException(status_code=404, detail="Commentary anchor not found")
        if not anchor["resolved_ref"]:
            raise HTTPException(status_code=404, detail=f"Commentary anchor unresolved: {commentator} {order}")
        row = conn.execute(
            """
            SELECT s.*, w.title AS work_title, w.he_title AS work_he_title
            FROM segments s
            JOIN works w ON w.id = s.work_id
            WHERE s.ref = ?
            """,
            (anchor["resolved_ref"],),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Commentary segment not imported: {anchor['resolved_ref']}")
        payload = segment_payloads(conn, [row])[0]
    payload["anchor"] = {
        "id": anchor["id"],
        "base_ref": anchor["base_ref"],
        "commentator": anchor["commentator"],
        "marker_order": anchor["marker_order"],
        "label": anchor["label"],
        "status": anchor["status"],
        "source": raw_source(anchor["raw_json"]),
    }
    payload["commentator"] = anchor["commentator"]
    payload["order"] = anchor["marker_order"]
    payload["work_title"] = row["work_title"]
    payload["work_he_title"] = row["work_he_title"]
    return payload


@app.get("/api/search")
def search(q: str = "", limit: int = Query(25, le=100)) -> list[dict[str, Any]]:
    if not q.strip():
        return []
    query = fts_query(q)
    rows: list[sqlite3.Row] = []
    with connect() as conn:
        if query:
            try:
                rows = conn.execute(
                    """
                    SELECT s.id, s.work_id, s.ref, s.he_ref, s.section_path, s.path_key, s.segment_order,
                           s.text, w.title AS work_title, w.he_title AS work_he_title
                    FROM segments_fts f
                    JOIN segments s ON s.id = f.rowid
                    JOIN works w ON w.id = s.work_id
                    WHERE segments_fts MATCH ?
                    LIMIT ?
                    """,
                    (query, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
        if not rows:
            like = f"%{normalize_hebrew_text(q)}%"
            rows = conn.execute(
                """
                SELECT s.id, s.work_id, s.ref, s.he_ref, s.section_path, s.path_key, s.segment_order,
                       s.text, w.title AS work_title, w.he_title AS work_he_title
                FROM segments s
                JOIN works w ON w.id = s.work_id
                WHERE s.text_norm LIKE ?
                ORDER BY s.segment_order
                LIMIT ?
                """,
                (like, limit),
            ).fetchall()
        return segment_payloads(conn, rows)


@app.get("/api/ref")
def by_ref(ref: str) -> dict[str, Any]:
    with connect() as conn:
        row, _normalized = find_segment_by_ref(conn, ref)
        if not row:
            raise HTTPException(status_code=404, detail="Ref not found")
        return segment_payloads(conn, [row])[0]


@app.get("/api/preview")
def preview(ref: str) -> dict[str, Any]:
    with connect() as conn:
        return preview_for_ref(conn, ref)


@app.get("/api/links")
def links(ref: str, limit: int = Query(200, le=500)) -> dict[str, Any]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM links
            WHERE source_ref = ? OR target_ref = ?
            ORDER BY CASE status WHEN 'structural' THEN 0 WHEN 'sefaria_original' THEN 1 ELSE 2 END, id
            LIMIT ?
            """,
            (ref, ref, limit),
        ).fetchall()
    items = []
    for row in rows:
        item = row_to_dict(row)
        item["raw"] = parse_json_field(item.pop("raw_json", None), {})
        item["other_ref"] = item["target_ref"] if item["source_ref"] == ref else item["source_ref"]
        items.append(item)
    return {"ref": ref, "count": len(items), "links": items}


@app.get("/api/notes")
def notes(ref: str | None = None, limit: int = Query(50, le=200)) -> list[dict[str, Any]]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        if ref is None:
            rows = conn.execute(
                "SELECT * FROM notes ORDER BY updated_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notes WHERE ref = ? ORDER BY updated_at DESC, id DESC LIMIT ?",
                (ref, limit),
            ).fetchall()
        conn.commit()
    return [note_payload(row) for row in rows]


@app.post("/api/notes")
def create_note(note: NoteIn) -> dict[str, Any]:
    if not note.body.strip():
        raise HTTPException(status_code=400, detail="body is required")
    stored_ref = (note.ref or "").strip()
    note_type = note.note_type or ("source" if stored_ref else "daily")
    now = utc_now()
    with connect() as conn:
        ensure_workspace_schema(conn)
        cur = conn.execute(
            """
            INSERT INTO notes(ref, sugya_id, note_type, title, body, tags, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (stored_ref, note.sugya_id, note_type, note.title or "", note.body, note.tags or "", now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (cur.lastrowid,)).fetchone()
    return note_payload(row)


@app.patch("/api/notes/{note_id}")
def update_note(note_id: int, update: NoteUpdate) -> dict[str, Any]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Note not found")
        next_ref = row["ref"] if update.ref is None else update.ref
        next_body = row["body"] if update.body is None else update.body
        if not str(next_body or "").strip():
            raise HTTPException(status_code=400, detail="body is required")
        now = utc_now()
        conn.execute(
            """
            UPDATE notes
            SET ref = ?, sugya_id = ?, note_type = ?, title = ?, body = ?, tags = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                next_ref or "",
                row["sugya_id"] if update.sugya_id is None else update.sugya_id,
                row["note_type"] if update.note_type is None else update.note_type,
                row["title"] if update.title is None else update.title,
                next_body,
                row["tags"] if update.tags is None else update.tags,
                now,
                note_id,
            ),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    return note_payload(updated)


@app.delete("/api/notes/{note_id}")
def delete_note(note_id: int) -> dict[str, Any]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Note not found")
    return {"ok": True, "id": note_id}


@app.get("/api/recent-refs")
def recent_refs(limit: int = Query(50, le=100)) -> list[dict[str, Any]]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        rows = conn.execute(
            "SELECT * FROM recent_refs ORDER BY last_opened_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.commit()
    return [row_to_dict(row) for row in rows]


@app.post("/api/recent-refs")
def upsert_recent_ref(item: RecentRefIn) -> dict[str, Any]:
    if not item.ref.strip():
        raise HTTPException(status_code=400, detail="ref is required")
    now = utc_now()
    with connect() as conn:
        ensure_workspace_schema(conn)
        conn.execute(
            """
            INSERT INTO recent_refs(ref, he_ref, work_title, last_opened_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(ref) DO UPDATE SET
                he_ref = excluded.he_ref,
                work_title = excluded.work_title,
                last_opened_at = excluded.last_opened_at
            """,
            (item.ref, item.he_ref or "", item.work_title or "", now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM recent_refs WHERE ref = ?", (item.ref,)).fetchone()
    return row_to_dict(row)


@app.get("/api/favorites")
def favorites() -> list[dict[str, Any]]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        rows = conn.execute("SELECT * FROM favorites ORDER BY created_at DESC").fetchall()
        conn.commit()
    return [row_to_dict(row) for row in rows]


@app.post("/api/favorites")
def add_favorite(item: FavoriteIn) -> dict[str, Any]:
    if not item.ref.strip():
        raise HTTPException(status_code=400, detail="ref is required")
    now = utc_now()
    with connect() as conn:
        ensure_workspace_schema(conn)
        title = item.title or item.ref
        conn.execute(
            """
            INSERT INTO favorites(ref, title, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT(ref) DO UPDATE SET title = excluded.title
            """,
            (item.ref, title, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM favorites WHERE ref = ?", (item.ref,)).fetchone()
    return row_to_dict(row)


@app.delete("/api/favorites")
def delete_favorite(ref: str) -> dict[str, Any]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        cur = conn.execute("DELETE FROM favorites WHERE ref = ?", (ref,))
        conn.commit()
    return {"ok": True, "deleted": cur.rowcount}


def sugya_payload(conn: sqlite3.Connection, row: sqlite3.Row, include_sources: bool = False) -> dict[str, Any]:
    item = row_to_dict(row)
    if include_sources:
        sources = conn.execute(
            """
            SELECT *
            FROM sugya_sources
            WHERE sugya_id = ?
            ORDER BY order_index, id
            """,
            (row["id"],),
        ).fetchall()
        item["sources"] = [row_to_dict(source) for source in sources]
    return item


@app.get("/api/sugyot")
def list_sugyot() -> list[dict[str, Any]]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        rows = conn.execute("SELECT * FROM sugyot ORDER BY updated_at DESC, id DESC").fetchall()
        conn.commit()
    return [sugya_payload(conn, row, include_sources=False) for row in rows]


@app.post("/api/sugyot")
def create_sugya(sugya: SugyaIn) -> dict[str, Any]:
    if not sugya.title.strip():
        raise HTTPException(status_code=400, detail="title is required")
    now = utc_now()
    with connect() as conn:
        ensure_workspace_schema(conn)
        cur = conn.execute(
            """
            INSERT INTO sugyot(title, description, root_ref, tags, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (sugya.title.strip(), sugya.description or "", sugya.root_ref or "", sugya.tags or "", now, now),
        )
        sugya_id = int(cur.lastrowid)
        if sugya.root_ref:
            preview = preview_for_ref(conn, sugya.root_ref)
            conn.execute(
                """
                INSERT INTO sugya_sources(sugya_id, ref, he_ref, work_title, relation, order_index, added_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sugya_id,
                    preview["ref"],
                    preview.get("he_ref", ""),
                    preview.get("work_title", ""),
                    "root",
                    1,
                    now,
                ),
            )
        conn.commit()
        row = conn.execute("SELECT * FROM sugyot WHERE id = ?", (sugya_id,)).fetchone()
        payload = sugya_payload(conn, row, include_sources=True)
    return payload


@app.get("/api/sugyot/{sugya_id}")
def get_sugya(sugya_id: int) -> dict[str, Any]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        row = conn.execute("SELECT * FROM sugyot WHERE id = ?", (sugya_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Sugya not found")
        payload = sugya_payload(conn, row, include_sources=True)
        conn.commit()
    return payload


@app.post("/api/sugyot/{sugya_id}/sources")
def add_sugya_source(sugya_id: int, source: SugyaSourceIn) -> dict[str, Any]:
    if not source.ref.strip():
        raise HTTPException(status_code=400, detail="ref is required")
    now = utc_now()
    with connect() as conn:
        ensure_workspace_schema(conn)
        sugya = conn.execute("SELECT * FROM sugyot WHERE id = ?", (sugya_id,)).fetchone()
        if not sugya:
            raise HTTPException(status_code=404, detail="Sugya not found")
        preview = preview_for_ref(conn, source.ref)
        next_order = source.order_index
        if next_order is None:
            next_order = int(
                conn.execute(
                    "SELECT COALESCE(MAX(order_index), 0) + 1 FROM sugya_sources WHERE sugya_id = ?",
                    (sugya_id,),
                ).fetchone()[0]
            )
        cur = conn.execute(
            """
            INSERT INTO sugya_sources(sugya_id, ref, he_ref, work_title, relation, order_index, added_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sugya_id,
                preview["ref"] if preview["exists"] else source.ref,
                source.he_ref or preview.get("he_ref", ""),
                source.work_title or preview.get("work_title", ""),
                source.relation,
                next_order,
                now,
            ),
        )
        conn.execute("UPDATE sugyot SET updated_at = ? WHERE id = ?", (now, sugya_id))
        conn.commit()
        row = conn.execute("SELECT * FROM sugya_sources WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)


@app.delete("/api/sugyot/{sugya_id}/sources/{source_id}")
def delete_sugya_source(sugya_id: int, source_id: int) -> dict[str, Any]:
    now = utc_now()
    with connect() as conn:
        ensure_workspace_schema(conn)
        cur = conn.execute("DELETE FROM sugya_sources WHERE id = ? AND sugya_id = ?", (source_id, sugya_id))
        conn.execute("UPDATE sugyot SET updated_at = ? WHERE id = ?", (now, sugya_id))
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Sugya source not found")
    return {"ok": True, "id": source_id}


@app.post("/api/sugyot/{sugya_id}/export-source-packet")
def export_source_packet(sugya_id: int) -> dict[str, Any]:
    with connect() as conn:
        ensure_workspace_schema(conn)
        sugya = conn.execute("SELECT * FROM sugyot WHERE id = ?", (sugya_id,)).fetchone()
        if not sugya:
            raise HTTPException(status_code=404, detail="Sugya not found")
        source_rows = conn.execute(
            "SELECT * FROM sugya_sources WHERE sugya_id = ? ORDER BY order_index, id",
            (sugya_id,),
        ).fetchall()
        sources: list[dict[str, Any]] = []
        source_refs = [row["ref"] for row in source_rows]
        for row in source_rows:
            segment, _normalized = find_segment_by_ref(conn, row["ref"])
            text = segment["text"] if segment else ""
            sources.append(
                {
                    "ref": row["ref"],
                    "he_ref": row["he_ref"],
                    "work_title": row["work_title"],
                    "relation": row["relation"],
                    "text": text,
                    "text_preview": plain_preview(text, 400),
                }
            )
        note_rows: list[sqlite3.Row] = []
        if source_refs:
            placeholders = ",".join("?" for _ in source_refs)
            note_rows = conn.execute(
                f"""
                SELECT *
                FROM notes
                WHERE sugya_id = ? OR ref IN ({placeholders})
                ORDER BY updated_at DESC, id DESC
                """,
                (sugya_id, *source_refs),
            ).fetchall()
        else:
            note_rows = conn.execute(
                "SELECT * FROM notes WHERE sugya_id = ? ORDER BY updated_at DESC, id DESC",
                (sugya_id,),
            ).fetchall()
        link_summary: dict[str, int] = {}
        if source_refs:
            placeholders = ",".join("?" for _ in source_refs)
            rows = conn.execute(
                f"""
                SELECT COALESCE(status, 'unresolved') AS status, COUNT(*) AS count
                FROM links
                WHERE source_ref IN ({placeholders}) OR target_ref IN ({placeholders})
                GROUP BY COALESCE(status, 'unresolved')
                """,
                (*source_refs, *source_refs),
            ).fetchall()
            link_summary = {row["status"]: int(row["count"]) for row in rows}
        packet = {
            "sugya": sugya_payload(conn, sugya, include_sources=False),
            "root_ref": sugya["root_ref"] or "",
            "sources": sources,
            "notes": [note_payload(row) for row in note_rows],
            "link_summary": link_summary,
        }
    export_dir = PROJECT_ROOT / "workspace" / "sugyot" / f"{sugya_id}-{safe_slug(sugya['title'])}"
    export_dir.mkdir(parents=True, exist_ok=True)
    export_path = export_dir / "source_packet.json"
    export_path.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(export_path), "packet": packet}
