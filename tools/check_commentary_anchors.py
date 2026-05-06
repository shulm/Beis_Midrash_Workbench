from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from common import DEFAULT_DB_PATH, DOCS_DIR, connect_db, ensure_dirs


def raw_source(raw_json: str | None) -> str:
    if not raw_json:
        return "unknown"
    try:
        return json.loads(raw_json).get("source", "unknown")
    except json.JSONDecodeError:
        return "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="Report commentary marker and anchor diagnostics.")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite DB path")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    ensure_dirs()

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"Database not found: {db_path}", file=sys.stderr)
        return 1

    lines: list[str] = ["# Commentary Anchor Report", ""]
    with connect_db(db_path) as conn:
        totals = Counter()
        for row in conn.execute("SELECT status, raw_json FROM commentary_anchors"):
            totals[row["status"]] += 1
            totals[f"source:{raw_source(row['raw_json'])}"] += 1

        lines.extend(
            [
                "## Summary",
                "",
                f"- Total anchors: `{sum(v for k, v in totals.items() if not str(k).startswith('source:')):,}`",
                f"- Resolved: `{totals['resolved']:,}`",
                f"- Daf fallback: `{totals['daf_fallback']:,}`",
                f"- Unresolved: `{totals['unresolved']:,}`",
                f"- TXT markers: `{totals['source:txt_commentary_marker'] + totals['source:tur_txt_commentary_marker']:,}`",
                f"- Talmud line anchors: `{totals['source:talmud_line']:,}`",
                "",
                "## Counts By Work / Commentator / Status",
                "",
            ]
        )

        counts = conn.execute(
            """
            SELECT w.title AS work_title, a.commentator, a.status, COUNT(*) AS n
            FROM commentary_anchors a
            JOIN segments s ON s.id = a.base_segment_id
            JOIN works w ON w.id = s.work_id
            GROUP BY w.title, a.commentator, a.status
            ORDER BY n DESC
            LIMIT 80
            """
        ).fetchall()
        for row in counts:
            lines.append(f"- `{row['work_title']}` / `{row['commentator']}` / `{row['status']}`: `{row['n']:,}`")

        sample_specs = [
            ("Shulchan Arukh", "w.title LIKE 'Shulchan Arukh,%'"),
            ("Tur", "w.title = 'Tur'"),
            ("Berakhot", "w.title = 'Berakhot'"),
        ]
        for label, where in sample_specs:
            rows = conn.execute(
                f"""
                SELECT a.base_ref, a.commentator, a.marker_order, a.label, a.resolved_ref, a.status
                FROM commentary_anchors a
                JOIN segments s ON s.id = a.base_segment_id
                JOIN works w ON w.id = s.work_id
                WHERE {where} AND a.resolved_ref IS NOT NULL
                ORDER BY a.id
                LIMIT 15
                """
            ).fetchall()
            lines.extend(["", f"## Sample Resolved Anchors: {label}", ""])
            if not rows:
                lines.append("- No resolved samples.")
            for row in rows:
                lines.append(
                    f"- `{row['base_ref']}` [{row['commentator']} {row['marker_order']}] -> "
                    f"`{row['resolved_ref']}` (`{row['status']}`)"
                )

        unresolved = conn.execute(
            """
            SELECT a.base_ref, a.commentator, a.marker_order, a.label, w.title AS work_title
            FROM commentary_anchors a
            JOIN segments s ON s.id = a.base_segment_id
            JOIN works w ON w.id = s.work_id
            WHERE a.status = 'unresolved'
            ORDER BY a.id
            LIMIT 40
            """
        ).fetchall()
        lines.extend(["", "## Sample Unresolved Anchors", ""])
        if not unresolved:
            lines.append("- No unresolved anchors.")
        for row in unresolved:
            lines.append(
                f"- `{row['work_title']}` `{row['base_ref']}` [{row['commentator']} {row['marker_order']}]"
            )

    report = "\n".join(lines).rstrip() + "\n"
    report_path = DOCS_DIR / "COMMENTARY_ANCHOR_REPORT.md"
    report_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
