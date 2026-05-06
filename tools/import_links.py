from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from common import DATA_DIR, DOCS_DIR, DEFAULT_DB_PATH, DEFAULT_EXPORT_ROOT, connect_db, ensure_dirs, iter_link_csv_paths, normalize_ref_key


def citation_touches_imported_title(citation: str, title_prefixes: tuple[str, ...]) -> bool:
    return any(citation == title or citation.startswith(title + " ") or citation.startswith(title + ",") for title in title_prefixes)


def classify_row(
    row: dict[str, str],
    imported_refs: set[str],
    imported_ref_norms: set[str],
    imported_titles: set[str],
    title_prefixes: tuple[str, ...],
) -> str:
    citations = [row.get("Citation 1", ""), row.get("Citation 2", "")]
    text_titles = {row.get("Text 1", ""), row.get("Text 2", "")}
    touches_imported_book = bool(imported_titles.intersection(text_titles)) or any(
        citation_touches_imported_title(citation, title_prefixes) for citation in citations
    )
    if not touches_imported_book:
        return "unresolved"
    if any(citation in imported_refs for citation in citations):
        return "exact"
    if any(normalize_ref_key(citation) in imported_ref_norms for citation in citations):
        return "normalized"
    return "book_only"


def load_imported_state(conn: sqlite3.Connection) -> tuple[set[str], set[str], set[str]]:
    refs = {row["ref"] for row in conn.execute("SELECT ref FROM segments")}
    ref_norms = {normalize_ref_key(ref) for ref in refs}
    titles = {row["title"] for row in conn.execute("SELECT title FROM works")}
    return refs, ref_norms, titles


def import_link_file(
    conn: sqlite3.Connection,
    path: Path,
    imported_refs: set[str],
    imported_ref_norms: set[str],
    imported_titles: set[str],
    title_prefixes: tuple[str, ...],
) -> Counter:
    counts: Counter = Counter()
    processed = 0
    pending: list[tuple[str, str, str, str, float, str, str]] = []
    print(f"Scanning {path.name}...", flush=True)

    def flush_pending() -> None:
        if not pending:
            return
        conn.executemany(
            """
            INSERT INTO links(source_ref, target_ref, link_type, link_source, confidence, status, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            pending,
        )
        conn.commit()
        pending.clear()

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            processed += 1
            row = {str(k): "" if v is None else str(v) for k, v in row.items()}
            match_class = classify_row(row, imported_refs, imported_ref_norms, imported_titles, title_prefixes)
            counts[match_class] += 1
            if match_class == "unresolved":
                if processed % 10000 == 0:
                    imported = counts["exact"] + counts["normalized"] + counts["book_only"]
                    print(f"  {path.name}: {processed:,} rows scanned, {imported:,} imported", flush=True)
                continue
            raw = dict(row)
            raw["match_class"] = match_class
            link_type = row.get("Connection Type") or row.get("Conection Type") or ""
            pending.append(
                (
                    row.get("Citation 1", ""),
                    row.get("Citation 2", ""),
                    link_type or "unclassified",
                    "sefaria_export_csv",
                    1.0,
                    "sefaria_original",
                    json.dumps(raw, ensure_ascii=False),
                )
            )
            if len(pending) >= 1000:
                flush_pending()
            if processed % 10000 == 0:
                imported = counts["exact"] + counts["normalized"] + counts["book_only"]
                print(f"  {path.name}: {processed:,} rows scanned, {imported:,} imported", flush=True)
    flush_pending()
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Import trusted Sefaria links touching the selected local subset.")
    parser.add_argument("--root", default=str(DEFAULT_EXPORT_ROOT), help="Path to Sefaria-Export root")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite DB path")
    parser.add_argument("--append", action="store_true", help="Append CSV links instead of replacing prior CSV imports")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    ensure_dirs()

    root = Path(args.root)
    if not root.exists():
        print(f"Export root does not exist: {root}", file=sys.stderr)
        return 1

    with connect_db(Path(args.db)) as conn:
        imported_refs, imported_ref_norms, imported_titles = load_imported_state(conn)
        title_prefixes = tuple(sorted(imported_titles, key=len, reverse=True))
        if not imported_refs:
            print("No imported segments found. Run import_selected_texts.py first.", file=sys.stderr)
            return 1
        if not args.append:
            deleted = conn.execute("DELETE FROM links WHERE link_source = 'sefaria_export_csv'").rowcount
            conn.commit()
            print(f"Cleared prior Sefaria CSV links: {deleted:,}", flush=True)
        totals: Counter = Counter()
        for path in iter_link_csv_paths(root):
            counts = import_link_file(conn, path, imported_refs, imported_ref_norms, imported_titles, title_prefixes)
            totals.update(counts)
            conn.commit()
            imported = counts["exact"] + counts["normalized"] + counts["book_only"]
            print(f"{path.name}: imported {imported:,}; exact={counts['exact']:,}, normalized={counts['normalized']:,}, book_only={counts['book_only']:,}, unresolved={counts['unresolved']:,}")

        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_links_source_ref ON links(source_ref);
            CREATE INDEX IF NOT EXISTS idx_links_target_ref ON links(target_ref);
            """
        )
        conn.commit()

    imported_total = totals["exact"] + totals["normalized"] + totals["book_only"]
    summary = {
        "imported_csv_links": imported_total,
        "match_classes": {
            "exact": totals["exact"],
            "normalized": totals["normalized"],
            "book_only": totals["book_only"],
            "unresolved": totals["unresolved"],
        },
    }
    (DATA_DIR / "link_import_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    report = "\n".join(
        [
            "# Link Import Report",
            "",
            f"- Imported CSV links: `{imported_total:,}`",
            f"- `exact`: `{totals['exact']:,}`",
            f"- `normalized`: `{totals['normalized']:,}`",
            f"- `book_only`: `{totals['book_only']:,}`",
            f"- `unresolved`: `{totals['unresolved']:,}`",
            "",
        ]
    )
    (DOCS_DIR / "LINK_IMPORT_REPORT.md").write_text(report, encoding="utf-8")
    print("")
    print(f"Imported CSV links: {imported_total:,}")
    print(f"Match classes: exact={totals['exact']:,}, normalized={totals['normalized']:,}, book_only={totals['book_only']:,}, unresolved={totals['unresolved']:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
