from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from common import DATA_DIR, DEFAULT_DB_PATH, DOCS_DIR, connect_db, ensure_dirs, normalize_ref_key


def fetch_refs(conn, title: str, limit: int = 30) -> list[str]:
    rows = conn.execute(
        """
        SELECT s.ref
        FROM segments s
        JOIN works w ON w.id = s.work_id
        WHERE w.title = ? AND s.ref LIKE ?
        ORDER BY s.segment_order
        LIMIT ?
        """,
        (title, f"{title} %:%", limit),
    ).fetchall()
    return [row["ref"] for row in rows]


def match_class_from_raw(raw_json: str | None) -> str:
    if not raw_json:
        return "structural"
    try:
        raw = json.loads(raw_json)
    except json.JSONDecodeError:
        return "unknown"
    return raw.get("match_class") or raw.get("source") or "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="Report MVP generated-ref and link-match diagnostics.")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite DB path")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    ensure_dirs()

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"Database not found: {db_path}", file=sys.stderr)
        return 1

    lines: list[str] = ["# MVP Link Match Report", ""]
    summary_path = DATA_DIR / "link_import_summary.json"
    import_summary = {}
    if summary_path.exists():
        import_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    with connect_db(db_path) as conn:
        shulchan_refs = fetch_refs(conn, "Shulchan Arukh, Orach Chayim", 30)
        mb_refs = fetch_refs(conn, "Mishnah Berurah", 30)

        lines.extend(["## 30 Sample Generated Refs: Shulchan Arukh", ""])
        lines.extend(f"{i + 1}. `{ref}`" for i, ref in enumerate(shulchan_refs))
        lines.extend(["", "## 30 Sample Generated Refs: Mishnah Berurah", ""])
        lines.extend(f"{i + 1}. `{ref}`" for i, ref in enumerate(mb_refs))

        imported_refs = {row["ref"] for row in conn.execute("SELECT ref FROM segments")}
        imported_ref_norms = {normalize_ref_key(ref) for ref in imported_refs}

        csv_examples = conn.execute(
            """
            SELECT source_ref, target_ref, link_type, raw_json
            FROM links
            WHERE link_source = 'sefaria_export_csv'
              AND (source_ref LIKE 'Shulchan Arukh, Orach Chayim%'
                   OR target_ref LIKE 'Shulchan Arukh, Orach Chayim%'
                   OR source_ref LIKE 'Mishnah Berurah%'
                   OR target_ref LIKE 'Mishnah Berurah%')
            LIMIT 30
            """
        ).fetchall()
        lines.extend(["", "## CSV Link Examples Compared Against Generated Refs", ""])
        for row in csv_examples:
            source_exact = row["source_ref"] in imported_refs
            target_exact = row["target_ref"] in imported_refs
            source_norm = normalize_ref_key(row["source_ref"]) in imported_ref_norms
            target_norm = normalize_ref_key(row["target_ref"]) in imported_ref_norms
            lines.append(
                f"- `{row['source_ref']}` -> `{row['target_ref']}` | class `{match_class_from_raw(row['raw_json'])}` | "
                f"source exact/norm `{source_exact}/{source_norm}` | target exact/norm `{target_exact}/{target_norm}`"
            )

        counts = Counter(import_summary.get("match_classes", {}))
        if not counts:
            for row in conn.execute("SELECT raw_json, status FROM links"):
                if row["status"] == "structural":
                    continue
                counts[match_class_from_raw(row["raw_json"])] += 1
        lines.extend(["", "## Link Match Counts", ""])
        for key in ["exact", "normalized", "book_only", "unresolved"]:
            lines.append(f"- `{key}`: `{counts[key]:,}`")

        top_refs = conn.execute(
            """
            SELECT linked.ref, COUNT(*) AS link_count
            FROM (
                SELECT source_ref AS ref FROM links
                UNION ALL
                SELECT target_ref AS ref FROM links
            ) linked
            JOIN segments s ON s.ref = linked.ref
            GROUP BY linked.ref
            ORDER BY link_count DESC, linked.ref
            LIMIT 20
            """
        ).fetchall()
        lines.extend(["", "## Top 20 Imported Refs With The Most Links", ""])
        for row in top_refs:
            lines.append(f"- `{row['ref']}`: `{row['link_count']}` links")

        click_refs = conn.execute(
            """
            SELECT s.ref, COUNT(l.id) AS link_count
            FROM segments s
            JOIN links l ON l.source_ref = s.ref OR l.target_ref = s.ref
            GROUP BY s.ref
            ORDER BY link_count DESC, s.segment_order
            LIMIT 20
            """
        ).fetchall()
        lines.extend(["", "## 20 Clicked Segment Refs Expected To Display Sidebar Links", ""])
        for row in click_refs:
            lines.append(f"- `{row['ref']}` -> `/api/links?ref={row['ref']}&limit=500` returns `{row['link_count']}` links")

    report = "\n".join(lines).rstrip() + "\n"
    report_path = DOCS_DIR / "LINK_MATCH_REPORT.md"
    report_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
