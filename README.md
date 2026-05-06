# Sefaria Workbench

Local Hebrew/RTL Beis Midrash workbench for a curated halakhah corpus plus a Berakhot Talmud pilot.

The current MVP is **TXT-display-first, schema/json-assisted**:

- Reader text comes from Hebrew `merged.txt`.
- Metadata/ref repair comes from `schemas/*.json` and selected `merged.json`.
- Trusted links come from `links/*.csv`.
- Inline commentary anchors come from TXT markers and Talmud daf/line structure.
- The source export at `F:\Sefaria-Export-master` is read-only.

## Windows Setup

Run from `F:\PostDoc\SefariaWorkbench_Codex`:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
cd frontend
npm install
npx playwright install chromium
cd ..
```

## Inspect And Import

```powershell
.\.venv\Scripts\python tools\inspect_sefaria_export.py --root "F:\Sefaria-Export-master"
.\.venv\Scripts\python tools\import_selected_texts.py --root "F:\Sefaria-Export-master"
.\.venv\Scripts\python tools\import_links.py --root "F:\Sefaria-Export-master"
.\.venv\Scripts\python tools\check_mvp_links.py
.\.venv\Scripts\python tools\check_commentary_anchors.py
```

For a smaller parser test import:

```powershell
.\.venv\Scripts\python tools\import_selected_texts.py --root "F:\Sefaria-Export-master" --limit 10
```

Reports are written under `docs\`, including `IMPORT_LOG.md`, `LINK_MATCH_REPORT.md`, and `COMMENTARY_ANCHOR_REPORT.md`.

## Run Backend

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011 --reload
```

Checks:

```powershell
Invoke-RestMethod "http://127.0.0.1:8011/api/health"
Invoke-RestMethod "http://127.0.0.1:8011/api/library"
Invoke-RestMethod "http://127.0.0.1:8011/api/search?q=שמע&limit=5"
Invoke-RestMethod "http://127.0.0.1:8011/api/links?ref=Shulchan%20Arukh%2C%20Orach%20Chayim%201%3A1"
```

## Run Frontend

```powershell
cd frontend
npm run dev -- --host 127.0.0.1
```

Open:

```text
http://127.0.0.1:5177
```

## Build And Tests

```powershell
.\.venv\Scripts\python -m pytest
cd frontend
npm run build
npx playwright test
cd ..
```

Full QA harness:

```powershell
.\qa\run_qa.ps1
```

The QA runner writes `qa\QA_REPORT.md` with PASS/FAIL status, DB counts, sample search output, sample links output, backend pytest output, frontend build output, and Playwright output.

## Current Scope

Implemented:

- Ordered library tree with `Halakhah` and `Talmud` first.
- Section navigation for parts, simanim, introductions, and Talmud dafim.
- Shulchan Arukh all four parts, selected marker-resolvable commentaries, Tur with core commentaries, Mishnah Berurah/Biur Halacha, Arukh HaShulchan, and Berakhot with Rashi/Tosafot pilot.
- SQLite tables for `works`, `segments`, `library_nodes`, `sections`, `commentary_anchors`, `links`, and `notes`.
- FastAPI endpoints under `/api`, including `/api/library`, `/api/works/{id}/sections`, and `/api/commentary`.
- Hebrew RTL React UI with right-sidebar commentary focus.
- Workspace tabs with local session restore.
- Hover previews through `/api/preview`.
- Recent refs, favorites, editable יומן notes, and grouped linked-source panels.
- Deterministic sugyot/source bundles with `workspace\sugyot\...\source_packet.json` export.

Not implemented:

- AI link generation.
- AI side-chat.
- Embeddings.
- Full Hebrew calendar.
- Full 26GB dataset import.
