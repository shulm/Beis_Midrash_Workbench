# Architecture Decision: Schema-Assisted TXT Display Workbench

## Decision

Use Hebrew `merged.txt` as the display/import source, with `schemas/*.json` and selected `merged.json` as the metadata and ref-repair layer. Use `links/*.csv` as trusted Sefaria links. Treat TXT commentary markers and Talmud daf/line structure as structural anchors, not as trusted Sefaria-original links.

This remains intentionally limited. The importer builds a curated Beis Midrash profile instead of importing the full export.

## Internal Model

- `Work`: imported text/commentary with Hebrew title, categories, source paths, and schema path.
- `LibraryNode`: ordered category tree; `Halakhah` and `Talmud` are first for this workbench.
- `Section`: navigable prefix over segment paths, such as part, siman, intro, or daf.
- `Segment`: smallest imported display/search unit with `ref`, `he_ref`, `section_path`, display text, normalized text, and order.
- `CommentaryAnchor`: inline/synthetic marker from a base segment to a resolved commentary segment when possible.
- `Link`: existing Sefaria CSV link or structural marker link with source/status/raw payload.
- `Note`: local note attached to a ref.
- `Calendar event` and `AI annotation`: future modules.

## Source Structures

Different Sefaria texts have different depths:

- Tanakh: book/chapter/verse.
- Mishnah: masechta/chapter/mishnah.
- Talmud: daf/amud/line or segment.
- Halakhah: part/siman/seif/segment.
- Commentaries: base ref/commentary segment, often siman/seif katan.

The parser handles `Siman`, `Seif`, `Seif Katan`, `Daf`, and `Line`, then falls back to paragraph order. The section index stores prefixes so the frontend can switch parts/simanim/dafim without guessing from raw refs.

## Commentary Anchors

- Shulchan Arukh markers use `<i data-commentator data-order>` and resolve by part, siman, and order.
- Tur markers preserve decimal orders like `1.1`; resolution tries exact decimal-as-colon and first-number fallback.
- Berakhot has synthetic Rashi/Tosafot anchors generated from daf/line commentary; daf fallback is allowed and reported.
- Structural marker links are stored with `status=structural`; trusted CSV rows remain `status=sefaria_original`.

## Link Types And Status

Link sources:

- Existing Sefaria CSV links.
- Structural commentary links.
- Citation-extracted links later.
- AI candidate links later.
- User-approved links later.

Statuses:

- `sefaria_original`
- `structural`
- `citation_candidate`
- `ai_candidate`
- `approved`
- `rejected`

AI-created links must remain candidate links until reviewed.

## Search And AI Boundaries

MVP search supports Hebrew FTS5 text search, ref lookup, connected-text browsing, and right-sidebar commentary focus. Later semantic search must retrieve local sources first.

Codex/Claude writes software only. Future AI side-chat should answer only from retrieved current sources and cite refs. Future AI link generation must create `ai_candidate` rows, never trusted links.
