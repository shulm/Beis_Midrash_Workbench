from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from common import (
    DAF_LABEL_RE,
    DEFAULT_DB_PATH,
    DEFAULT_EXPORT_ROOT,
    DOCS_DIR,
    SA_COMMENTARY_BY_PART,
    SELECTED_WORKS,
    TALMUD_LINE_COMMENTARIES,
    TUR_COMMENTARY_TITLES,
    connect_db,
    create_schema,
    ensure_dirs,
    normalize_hebrew_text,
    parse_path,
    parse_txt_segments,
    path_key,
    rebuild_library_nodes,
    rebuild_sections,
    relpath,
)

MARKER_TAG_RE = re.compile(r"<i\b[^>]*data-commentator=\"[^\"]+\"[^>]*>", re.IGNORECASE)
ATTR_RE = re.compile(r"([a-zA-Z0-9_-]+)=\"([^\"]*)\"")


def attrs_from_marker(tag: str) -> dict[str, str]:
    return {match.group(1): match.group(2) for match in ATTR_RE.finditer(tag)}


def insert_work(conn: sqlite3.Connection, export_root: Path, work: dict[str, Any], metadata: dict[str, Any]) -> int:
    txt_path = export_root / work["txt_rel"]
    schema_path = metadata.get("schema_path")
    conn.execute(
        """
        INSERT INTO works(title, he_title, categories_json, source_format, source_path, schema_path)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            metadata["title"],
            metadata["he_title"],
            json.dumps(metadata["categories"], ensure_ascii=False),
            "merged.txt display; schema/json assisted",
            str(txt_path),
            str(schema_path) if schema_path else None,
        ),
    )
    return int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def import_segments(conn: sqlite3.Connection, work_id: int, drafts) -> set[str]:
    refs: set[str] = set()
    for draft in drafts:
        text_norm = normalize_hebrew_text(draft.text)
        draft_path_key = path_key(draft.section_path)
        cur = conn.execute(
            """
            INSERT INTO segments(work_id, ref, he_ref, section_path, path_key, segment_order, text, text_norm)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                work_id,
                draft.ref,
                draft.he_ref,
                json.dumps(draft.section_path, ensure_ascii=False),
                draft_path_key,
                draft.segment_order,
                draft.text,
                text_norm,
            ),
        )
        segment_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO segments_fts(rowid, ref, text_norm) VALUES (?, ?, ?)",
            (segment_id, draft.ref, text_norm),
        )
        refs.add(draft.ref)
    return refs


def work_part(title: str) -> str | None:
    if title.startswith("Shulchan Arukh, "):
        return title.split(", ", 1)[1]
    return None


def first_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def marker_order_candidates(order: str) -> list[str]:
    cleaned = order.strip()
    candidates = [cleaned.replace(".", ":")]
    if "." in cleaned:
        candidates.append(cleaned.split(".", 1)[0])
    return list(dict.fromkeys(candidate for candidate in candidates if candidate))


def resolve_sa_marker(
    imported_refs: set[str],
    work_title: str,
    seg_path: list[str | int],
    commentator: str,
    order: str,
) -> str | None:
    part = work_part(work_title)
    siman = first_int(seg_path[0] if seg_path else None)
    if not part or siman is None:
        return None
    target_title = SA_COMMENTARY_BY_PART.get(part, {}).get(commentator)
    if not target_title:
        return None
    for candidate_order in marker_order_candidates(order):
        candidate = f"{target_title} {siman}:{candidate_order}"
        if candidate in imported_refs:
            return candidate
    return None


def resolve_tur_marker(
    imported_refs: set[str],
    seg_path: list[str | int],
    commentator: str,
    order: str,
) -> str | None:
    target_title = TUR_COMMENTARY_TITLES.get(commentator)
    if not target_title or not seg_path:
        return None
    if isinstance(seg_path[0], str) and len(seg_path) >= 2:
        part = seg_path[0]
        siman = first_int(seg_path[1])
    else:
        part = None
        siman = first_int(seg_path[0])
    if siman is None:
        return None
    for candidate_order in marker_order_candidates(order):
        if part:
            candidate = f"{target_title}, {part} {siman}:{candidate_order}"
        else:
            candidate = f"{target_title} {siman}:{candidate_order}"
        if candidate in imported_refs:
            return candidate
    return None


def insert_anchor(
    conn: sqlite3.Connection,
    *,
    base_segment_id: int,
    base_ref: str,
    commentator: str,
    marker_order: str,
    label: str,
    resolved_ref: str | None,
    status: str,
    raw: dict[str, Any],
    ref_to_segment_id: dict[str, int],
) -> None:
    resolved_segment_id = ref_to_segment_id.get(resolved_ref or "")
    conn.execute(
        """
        INSERT INTO commentary_anchors(base_segment_id, base_ref, commentator, marker_order, label,
                                       resolved_ref, resolved_segment_id, status, raw_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            base_segment_id,
            base_ref,
            commentator,
            marker_order,
            label,
            resolved_ref,
            resolved_segment_id,
            status,
            json.dumps(raw, ensure_ascii=False),
        ),
    )


def insert_structural_link_for_anchor(conn: sqlite3.Connection, anchor_id: int) -> bool:
    row = conn.execute("SELECT * FROM commentary_anchors WHERE id = ?", (anchor_id,)).fetchone()
    if not row or not row["resolved_ref"]:
        return False
    raw = json.loads(row["raw_json"] or "{}")
    source = raw.get("source", "txt_commentary_marker")
    conn.execute(
        """
        INSERT INTO links(source_ref, target_ref, link_type, link_source, confidence, status, raw_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            row["base_ref"],
            row["resolved_ref"],
            "commentary",
            source,
            0.9 if row["status"] == "resolved" else 0.65,
            "structural",
            json.dumps(
                {
                    "source": source,
                    "commentator": row["commentator"],
                    "order": row["marker_order"],
                    "base_ref": row["base_ref"],
                    "resolved_ref": row["resolved_ref"],
                    "anchor_status": row["status"],
                },
                ensure_ascii=False,
            ),
        ),
    )
    return True


def create_embedded_commentary_anchors(conn: sqlite3.Connection, imported_refs: set[str]) -> tuple[Counter, int]:
    counts: Counter = Counter()
    structural_links = 0
    ref_to_segment_id = {row["ref"]: int(row["id"]) for row in conn.execute("SELECT id, ref FROM segments")}
    rows = conn.execute(
        """
        SELECT s.id, s.ref, s.section_path, s.text, w.title AS work_title
        FROM segments s
        JOIN works w ON w.id = s.work_id
        WHERE w.title LIKE 'Shulchan Arukh,%' OR w.title = 'Tur'
        ORDER BY s.id
        """
    ).fetchall()
    for row in rows:
        seg_path = parse_path(row["section_path"])
        for tag in MARKER_TAG_RE.findall(row["text"] or ""):
            attrs = attrs_from_marker(tag)
            commentator = attrs.get("data-commentator", "")
            order = attrs.get("data-order", "")
            if not commentator or not order:
                continue
            label = attrs.get("data-label") or order
            if row["work_title"].startswith("Shulchan Arukh,"):
                resolved_ref = resolve_sa_marker(imported_refs, row["work_title"], seg_path, commentator, order)
                source = "txt_commentary_marker"
            else:
                resolved_ref = resolve_tur_marker(imported_refs, seg_path, commentator, order)
                source = "tur_txt_commentary_marker"
            status = "resolved" if resolved_ref else "unresolved"
            raw = {"source": source, "attrs": attrs, "work_title": row["work_title"]}
            insert_anchor(
                conn,
                base_segment_id=int(row["id"]),
                base_ref=row["ref"],
                commentator=commentator,
                marker_order=order,
                label=label,
                resolved_ref=resolved_ref,
                status=status,
                raw=raw,
                ref_to_segment_id=ref_to_segment_id,
            )
            anchor_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            counts[(row["work_title"], commentator, status)] += 1
            if resolved_ref and insert_structural_link_for_anchor(conn, anchor_id):
                structural_links += 1
    return counts, structural_links


def create_talmud_line_anchors(conn: sqlite3.Connection, imported_refs: set[str]) -> tuple[Counter, int]:
    counts: Counter = Counter()
    structural_links = 0
    ref_to_segment_id = {row["ref"]: int(row["id"]) for row in conn.execute("SELECT id, ref FROM segments")}
    commentary_refs_by_daf: dict[tuple[str, str], list[str]] = {}
    for ref in imported_refs:
        for commentator, title in TALMUD_LINE_COMMENTARIES.items():
            prefix = f"{title} "
            if ref.startswith(prefix):
                daf = ref[len(prefix) :].split(":", 1)[0]
                if DAF_LABEL_RE.match(daf):
                    commentary_refs_by_daf.setdefault((commentator, daf), []).append(ref)
    for refs in commentary_refs_by_daf.values():
        refs.sort()

    rows = conn.execute(
        """
        SELECT s.id, s.ref, s.section_path, w.title AS work_title
        FROM segments s
        JOIN works w ON w.id = s.work_id
        WHERE w.title = 'Berakhot'
        ORDER BY s.segment_order
        """
    ).fetchall()
    for row in rows:
        seg_path = parse_path(row["section_path"])
        if len(seg_path) < 2 or not isinstance(seg_path[0], str):
            continue
        daf = seg_path[0]
        line = first_int(seg_path[1])
        if line is None:
            continue
        for commentator, title in TALMUD_LINE_COMMENTARIES.items():
            exact_ref = f"{title} {daf}:{line}"
            resolved_ref = exact_ref if exact_ref in imported_refs else None
            status = "resolved"
            if not resolved_ref:
                fallback = commentary_refs_by_daf.get((commentator, daf), [])
                resolved_ref = fallback[0] if fallback else None
                status = "daf_fallback" if resolved_ref else "unresolved"
            if not resolved_ref:
                continue
            label = "רש״י" if commentator == "Rashi" else "תוס׳"
            raw = {"source": "talmud_line", "daf": daf, "line": line, "target_title": title}
            insert_anchor(
                conn,
                base_segment_id=int(row["id"]),
                base_ref=row["ref"],
                commentator=commentator,
                marker_order=str(line),
                label=label,
                resolved_ref=resolved_ref,
                status=status,
                raw=raw,
                ref_to_segment_id=ref_to_segment_id,
            )
            anchor_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            counts[(row["work_title"], commentator, status)] += 1
            if insert_structural_link_for_anchor(conn, anchor_id):
                structural_links += 1
    return counts, structural_links


def rebuild_commentary_anchors(conn: sqlite3.Connection, imported_refs: set[str]) -> tuple[Counter, int]:
    conn.execute("DELETE FROM commentary_anchors")
    conn.execute("DELETE FROM links WHERE status = 'structural'")
    embedded_counts, embedded_links = create_embedded_commentary_anchors(conn, imported_refs)
    talmud_counts, talmud_links = create_talmud_line_anchors(conn, imported_refs)
    embedded_counts.update(talmud_counts)
    return embedded_counts, embedded_links + talmud_links


def selected_works(limit: int | None) -> list[dict[str, Any]]:
    if limit is None or limit <= 0:
        return SELECTED_WORKS
    return SELECTED_WORKS[:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description="Import a limited schema-assisted TXT display subset into SQLite.")
    parser.add_argument("--root", default=str(DEFAULT_EXPORT_ROOT), help="Path to Sefaria-Export root")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite DB path")
    parser.add_argument("--limit", type=int, default=0, help="Max selected works to import; 0 imports the full curated profile")
    parser.add_argument("--no-reset", action="store_true", help="Do not reset existing DB tables")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    ensure_dirs()
    root = Path(args.root)
    db_path = Path(args.db)
    if not root.exists():
        print(f"Export root does not exist: {root}", file=sys.stderr)
        return 1

    log_lines = ["# Import Log", ""]
    imported_refs: set[str] = set()
    imported_work_count = 0
    imported_segment_count = 0
    works = selected_works(args.limit)

    with connect_db(db_path) as conn:
        create_schema(conn, reset=not args.no_reset)
        for work in works:
            metadata, drafts, warnings = parse_txt_segments(root, work)
            for warning in warnings:
                log_lines.append(f"- {warning}")
            if not drafts:
                log_lines.append(f"- Skipped `{work['title']}`: no parsed segments.")
                continue
            work_id = insert_work(conn, root, work, metadata)
            refs = import_segments(conn, work_id, drafts)
            imported_refs.update(refs)
            imported_work_count += 1
            imported_segment_count += len(drafts)
            source_path = root / work["txt_rel"]
            log_lines.append(f"- Imported `{metadata['title']}` from `{relpath(source_path, root)}`: `{len(drafts):,}` segments.")

        rebuild_sections(conn)
        rebuild_library_nodes(conn)
        anchor_counts, structural_count = rebuild_commentary_anchors(conn, imported_refs)
        conn.commit()

    resolved = sum(count for (*_, status), count in anchor_counts.items() if status in {"resolved", "daf_fallback"})
    unresolved = sum(count for (*_, status), count in anchor_counts.items() if status == "unresolved")
    log_lines.extend(
        [
            "",
            f"- Imported works: `{imported_work_count}`",
            f"- Imported segments: `{imported_segment_count:,}`",
            f"- Commentary anchors resolved/fallback: `{resolved:,}`",
            f"- Commentary anchors unresolved: `{unresolved:,}`",
            f"- Structural links from commentary anchors: `{structural_count:,}`",
            f"- Database: `{db_path}`",
            "",
            "## Anchor Counts By Work / Commentator / Status",
            "",
        ]
    )
    for (work_title, commentator, status), count in anchor_counts.most_common(80):
        log_lines.append(f"- `{work_title}` / `{commentator}` / `{status}`: `{count:,}`")
    log = "\n".join(log_lines) + "\n"
    (DOCS_DIR / "IMPORT_LOG.md").write_text(log, encoding="utf-8")
    print(log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
