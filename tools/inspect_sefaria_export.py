from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from common import DOCS_DIR, KEY_TERMS, SELECTED_WORKS, DEFAULT_EXPORT_ROOT, ensure_dirs, parse_txt_segments, read_csv_samples, read_json, relpath


def count_files(root: Path, pattern: str) -> int:
    return sum(1 for _ in root.rglob(pattern)) if root.exists() else 0


def likely_paths(root: Path, base: str, terms: list[str], limit: int = 80) -> list[str]:
    folder = root / base
    if not folder.exists():
        return []
    found: list[str] = []
    lowered = [(term, term.lower()) for term in terms]
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        text = str(path)
        low = text.lower()
        if any(term_low in low for _, term_low in lowered):
            found.append(relpath(path, root))
            if len(found) >= limit:
                break
    return found


def json_shape(value: object, depth: int = 0) -> object:
    if depth > 4:
        return "..."
    if isinstance(value, dict):
        return {"dict_keys": list(value.keys())[:8], "first": {k: json_shape(v, depth + 1) for k, v in list(value.items())[:2]}}
    if isinstance(value, list):
        return {"list_len": len(value), "first": json_shape(value[0], depth + 1) if value else None}
    if isinstance(value, str):
        return {"str_len": len(value), "sample": value[:120].replace("\n", "\\n")}
    return type(value).__name__


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect a local Sefaria-Export dataset without modifying it.")
    parser.add_argument("--root", default=str(DEFAULT_EXPORT_ROOT), help="Path to Sefaria-Export root")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(args.root)
    ensure_dirs()

    lines: list[str] = ["# Sefaria Export Inspection Report", ""]
    exists = root.exists()
    lines.append(f"- Root: `{root}`")
    lines.append(f"- Root exists: `{exists}`")
    if not exists:
        report = "\n".join(lines) + "\n"
        (DOCS_DIR / "INSPECTION_REPORT.md").write_text(report, encoding="utf-8")
        print(report)
        return 1

    lines.extend(["", "## Top-Level Contents", ""])
    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        kind = "dir" if child.is_dir() else "file"
        size = "" if child.is_dir() else f" ({child.stat().st_size:,} bytes)"
        lines.append(f"- `{child.name}` {kind}{size}")

    required = ["books.json", "table_of_contents.json", "json", "txt", "schemas", "links"]
    lines.extend(["", "## Required Paths", ""])
    for name in required:
        lines.append(f"- `{name}`: `{'present' if (root / name).exists() else 'missing'}`")

    counts = {
        "JSON merged files": count_files(root / "json", "merged.json"),
        "TXT merged files": count_files(root / "txt", "merged.txt"),
        "Schema JSON files": count_files(root / "schemas", "*.json"),
        "Links CSV files": count_files(root / "links", "*.csv"),
    }
    lines.extend(["", "## Counts", ""])
    for label, value in counts.items():
        lines.append(f"- {label}: `{value:,}`")

    lines.extend(["", "## Likely Halakhah Paths", ""])
    for base in ["txt", "json", "schemas"]:
        paths = likely_paths(root, base, KEY_TERMS, limit=60)
        lines.append(f"### `{base}`")
        if not paths:
            lines.append("- No matching paths found.")
        for path in paths[:60]:
            lines.append(f"- `{path}`")
        lines.append("")

    lines.extend(["## Parsed Samples", ""])
    for work in SELECTED_WORKS[:4]:
        metadata, drafts, warnings = parse_txt_segments(root, work)
        lines.append(f"### {work['title']}")
        lines.append(f"- TXT: `{work['txt_rel']}`")
        lines.append(f"- Schema: `{work['schema_file']}`")
        lines.append(f"- Parsed segments in sample importer: `{len(drafts):,}`")
        if warnings:
            for warning in warnings:
                lines.append(f"- Warning: {warning}")
        for draft in drafts[:3]:
            sample = draft.text.replace("\n", " ")[:260]
            lines.append(f"- `{draft.ref}`: {sample}")
        json_path = root / work["json_rel"]
        json_data = read_json(json_path)
        if json_data:
            shape = json.dumps(json_shape(json_data.get("text")), ensure_ascii=False)
            lines.append(f"- selected `merged.json` text shape: `{shape[:1000]}`")
        lines.append("")

    lines.extend(["## Link CSV Samples", ""])
    for path in sorted((root / "links").glob("*.csv"))[:6]:
        try:
            headers, rows = read_csv_samples(path, limit=3)
        except Exception as exc:
            lines.append(f"### `{relpath(path, root)}`")
            lines.append(f"- Could not read: {exc}")
            continue
        lines.append(f"### `{relpath(path, root)}`")
        lines.append(f"- Headers: `{headers}`")
        for row in rows:
            lines.append(f"- `{json.dumps(row, ensure_ascii=False)}`")
        lines.append("")

    report = "\n".join(lines).rstrip() + "\n"
    report_path = DOCS_DIR / "INSPECTION_REPORT.md"
    report_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nWrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

