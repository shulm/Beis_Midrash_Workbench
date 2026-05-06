# Current App Description

Snapshot taken 2026-05-04 by Claude Code, based on a read-only review of
the repository at `F:\PostDoc\SefariaWorkbench_Codex`.

Anything marked **(inferred)** was deduced from code, schema, or QA logs
rather than stated explicitly. Anything marked **(unknown)** was not
verifiable from the artefacts I read.

---

## 1. Purpose

Local Hebrew/RTL Beis Midrash workbench over a curated Sefaria-Export
subset. Optimised for halakhah study (Shulchan Arukh + Tur + commentaries
+ Mishnah Berurah + Arukh HaShulchan + Kaf HaChayim …) plus a Berakhot
pilot for Talmud + Rashi + Tosafot. Single-user, runs on `localhost`.
Source export at `F:\Sefaria-Export-master` is read-only.

The MVP positioning is unchanged from `README.md` and
`docs/ARCHITECTURE_DECISION.md`: TXT-display-first, schema/json-assisted,
trusted Sefaria CSV links, structural commentary anchors, no AI.

## 2. Current stack

- Backend: Python 3.12, FastAPI, Pydantic, Uvicorn. SQLite as the only
  store, with FTS5 over normalised Hebrew text.
- Frontend: React 18 + Vite + TypeScript. Single `App.tsx` (1,772 lines),
  one CSS file (735 lines), `lucide-react` icons. RTL three-column shell.
- Tools: Python CLIs under `tools/` — `inspect_sefaria_export.py`,
  `import_selected_texts.py`, `import_links.py`, `check_mvp_links.py`,
  `check_commentary_anchors.py`. Shared module `tools/common.py`.
- Tests: `pytest` over `tests/test_*.py` (19 tests), Playwright over
  `frontend/tests/e2e/*.spec.ts` (9 tests). All passing per
  `qa/QA_REPORT.md` (2026-05-05).
- QA harness: `qa/run_qa.ps1` boots both servers, runs all suites,
  writes `qa/QA_REPORT.md`.

## 3. Folder / data assumptions

- Project root: `F:\PostDoc\SefariaWorkbench_Codex`. Not under git
  (no `.git`).
- Data root (read-only source): `F:\Sefaria-Export-master`. Used only
  by importers.
- App database: `data/workbench.sqlite` (~one DB; size unknown but
  populated — see counts below).
- Sugya exports: `workspace/sugyot/<id>-<slug>/source_packet.json`
  (~17 packets currently present from QA runs).
- Logs: `qa/backend.qa.*.log`, `qa/frontend.qa.*.log`,
  `backend.{out,err}.log`, `codex_backend.*`, `codex_frontend.*`.
- Frontend dev port: **5177**. Backend port: **8011**.
- `start.bat` opens both in separate Windows terminals and launches
  the browser to `http://127.0.0.1:5177`.

## 4. Backend structure

`backend/app/main.py` (1,234 lines) is a single-module FastAPI app.
Routes are not split into the `backend/app/routes/` directory (it
exists but is empty).

### CORS
Allowed origins: `http://{localhost,127.0.0.1}:{5173,5177}`. The
canonical dev origin is 5177; 5173 is kept for older clients
(inferred).

### Lifespan
On startup, if the DB exists, `ensure_workspace_schema(conn)` runs.
That helper:
- Creates `recent_refs, favorites, sugyot, sugya_sources` if missing.
- Adds `sugya_id` and `note_type` columns to `notes` (idempotent).
- Recreates indexes on `segments(ref)`,
  `segments(work_id, path_key, segment_order)`, `links(source_ref/
  target_ref)`, `commentary_anchors(base_ref)` and
  `commentary_anchors(base_ref, commentator, marker_order)`. Wraps each
  in try/except so test fixtures that build only workspace tables
  still pass.

### API endpoints
| Method | Path | Notes |
|---|---|---|
| GET | `/api/health` | DB path + counts of all tables |
| GET | `/api/works?q=` | Flat list, filtered by visible categories |
| GET | `/api/library` | Nested category tree from `library_nodes` |
| GET | `/api/categories` | Alias of `/api/library` |
| GET | `/api/works/{id}/sections` | Section tree (parts → simanim/dafim) |
| GET | `/api/works/{id}/segments` | `?section_id=…` or legacy `?section=…` |
| GET | `/api/commentary?ref=…` | Grouped commentary panel for a base ref |
| GET | `/api/commentary?base_ref=…&commentator=…&order=…` | Resolve a single marker |
| GET | `/api/search?q=&limit=` | FTS5 with LIKE fallback |
| GET | `/api/ref?ref=…` | Single segment by exact or normalised ref |
| GET | `/api/preview?ref=…` | Plain-text preview (HTML stripped, ≤400 chars) |
| GET | `/api/links?ref=…` | Raw links table rows touching ref |
| GET | `/api/notes?ref=…` | Notes for a ref or all recent if no ref |
| POST | `/api/notes` | Create source or daily note |
| PATCH | `/api/notes/{id}` | Update note |
| DELETE | `/api/notes/{id}` | Delete |
| GET | `/api/recent-refs` | Recent ref list |
| POST | `/api/recent-refs` | Upsert |
| GET | `/api/favorites` | List |
| POST | `/api/favorites` | Add |
| DELETE | `/api/favorites?ref=…` | Remove |
| GET | `/api/sugyot` | List |
| POST | `/api/sugyot` | Create |
| GET | `/api/sugyot/{id}` | Detail with sources |
| POST | `/api/sugyot/{id}/sources` | Add source |
| DELETE | `/api/sugyot/{id}/sources/{source_id}` | Remove |
| POST | `/api/sugyot/{id}/export-source-packet` | Write JSON to disk |

Helpers worth noting:
- `find_segment_by_ref` (main.py:300) tries exact match first, then
  scans every segment to compare normalised refs. **(Inferred)** this
  is an O(N=290K) fallback every call when the exact form misses;
  tolerable but observable on slow hardware.
- `grouped_commentary_for_ref` (main.py:426) drives the right sidebar.
  It composes 4 groups in a fixed order: `commentaries → sefaria_links
  → nearby → acharonim_responsa`. Anchor rows are walked first; link
  rows second, deduped by ref. `nearby` is anything that isn't a
  commentary or sefaria-original link.
- `classify_work_role` (main.py:212) is a string-match heuristic that
  buckets a work into `talmud / rishonim / tur_beit_yosef /
  shulchan_arukh / shulchan_arukh_commentary / acharonim_responsa /
  other`. Used only for sidebar grouping. **(Inferred)** misclassifies
  some works (e.g. "Mishnah Berurah" matches `acharonim_responsa`
  via the substring rule, but "Magen Avraham" lands in `other` because
  it is neither Tur-related nor explicitly Acharon-tagged).

## 5. Frontend structure

`frontend/src/App.tsx` (1,772 lines) is one component. State sketch:
- Library tree, all works, selected work.
- `sectionRoots`, `flatSections`, `activePart`, `activeSection`.
- `segments`, `totalSegments`, `selectedSegment`, `links`,
  `commentaryGroups`, `commentaryDiagnostics`, `notes`, `focusedCommentary`.
- `searchResults`, `query`, `workQuery`.
- `tabs`, `activeTabId`, `recentRefs`, `favorites`, `historyBack/Forward`.
- `previewState`, `previewCache`, `commentaryGroupCache`,
  `collapsedGroups`, `expandedCommentaryRefs`.
- `sugyot`, `activeSugyaId`, `sugyaTitle`, `sugyaExportPath`.
- `dailyNoteMode`, `saveState`.

Persistence keys in `localStorage`:
- `sefaria-workbench-session-v2` — `{tabs, activeTabId}`
- `sefaria-workbench-expanded-tree-v1` — array of expanded category keys
- `sefaria-workbench-note-draft-v1` — `{title, body}`

Layout:
- **Left**: brand → library search + tree → global search → favorites
  → "יומן" (recent refs).
- **Center**: tabs strip → header (back/forward/star) → optional part
  tabs → optional section dropdown + chip strip → segments → section
  paging.
- **Right**: linked sources panel → focused-commentary card →
  sugyot panel → notes panel → AI placeholder.
- **Floating**: hover preview popover.

`renderSegmentHtml(text, anchors)` parses the segment HTML, replaces
each `<i data-commentator="…" data-order="…">` with a `<sup
class="comment-marker">` carrying:
- `data-preview-kind="commentary-marker"`
- `data-preview-ref="…"` (only when an anchor row resolves)
- `data-commentator`, `data-order`
- short Hebrew label (`shortMarkerLabel` map)

Other HTML tags are filtered against `ALLOWED_TAGS` /
`ALLOWED_ATTRS`.

`handleSegmentClick` distinguishes: marker single-click →
`focusCommentaryPanelItem`; marker double-click → `openRefInNewTab`;
plain segment click → `selectSegment`.

`handleSegmentHover` is bound on the entire `<article>` `onMouseOver`
and uses `closest()` to filter — see journal stage 1 for the proposed
fix.

## 6. Database / corpus tables (live counts as of 2026-05-04)

| Table | Rows | Purpose |
|---|---:|---|
| `works` | 47 | Imported Halakhah (44) + Talmud (3 — Berakhot, Rashi on Berakhot, Tosafot on Berakhot) |
| `segments` | 290,090 | Display + normalised text per smallest unit |
| `segments_fts` | (virtual) | FTS5 over `text_norm` (tokenize=unicode61) |
| `sections` | 25,840 | `parts=28, simanim=25,441, dafim=363, intros=8` |
| `library_nodes` | 29 | Category tree, e.g. `Halakhah → Shulchan Arukh → Commentary → …` |
| `commentary_anchors` | 196,894 | `resolved=169,695 (86.2%), daf_fallback=3,072 (1.6%), unresolved=24,127 (12.2%)`. Sources: `txt_commentary_marker=135,715 (SA)`, `tur_txt_commentary_marker=55,963`, `talmud_line=5,216` |
| `links` | 667,013 | `sefaria_original=494,246 (74%) + structural=172,767 (26%)`. No `ai_candidate`, no `approved/rejected`. |
| `notes` | 18 | App-owned notes with `sugya_id`, `note_type` columns added by lifespan |
| `recent_refs` | 16 | `ref → last_opened_at` |
| `favorites` | 0 | Empty |
| `sugyot` | 17 | Mostly QA-generated |
| `sugya_sources` | 29 | Sources attached to those sugyot |

`segments` columns: `id, work_id, ref, he_ref, section_path, path_key,
segment_order, text, text_norm`.

`sections` columns: `id, work_id, parent_id, kind, title, he_title,
path_json, path_key, depth, sort_order, first_segment_order,
segment_count`.

`commentary_anchors` columns: `id, base_segment_id, base_ref,
commentator, marker_order, label, resolved_ref, resolved_segment_id,
status, raw_json`.

Visible top-level categories per backend code:
`Halakhah, Responsa, Talmud, Tanakh`. Currently populated:
**Halakhah** and **Talmud** only. The other two are declared but
empty — they will appear in the tree as empty branches (inferred from
`/api/library` filter logic).

## 7. Workspace / session model

- Tabs are `{id, type, title, ref?, workId?, sectionId?, query?,
  scrollTop?, sidebarMode?}`. Types: `reader / search / sugya / note`.
- A new tab is created with `createTab(type, title)`. Default type is
  `reader`.
- `switchTab(tab)` saves the current tab's `scrollTop`, then refetches
  the new tab's content (work + section, or ref, or search query).
- "Open in new tab" (sidebar / segment action / preview action) calls
  `openRefInNewTab` which creates a tab and resolves the ref into it.
- Tabs are persisted to `localStorage` on every change.
- Recent refs are persisted in **SQLite** (server-side) so they survive
  cache wipes. Favorites likewise.
- `historyBack/Forward` are in-memory stacks (50 entries) for ref
  navigation within the current session — separate from tabs.

## 8. Reader behaviour

- Opening a work loads `/api/works/{id}/sections`, picks a default
  section via `chooseSection`, and loads it via
  `/api/works/{id}/segments?section_id=…&limit=3000`.
- The first non-`part` section under the first part is the default
  for multi-part works (SA OC has 4 parts; Berakhot has dafim).
- Segments render with `dangerouslySetInnerHTML` after sanitisation.
- Each segment has a header (`he_ref`) and small action buttons
  (`טאב חדש`, `הוסף לסוגיה`).
- Search results replace the segment list when a search tab is
  active.
- Section paging: prev/next siman or daf at the bottom of the reader.
- Inline markers, when clicked, focus the matching commentary card in
  the right sidebar (single click) or open the resolved ref in a new
  tab (double click).

## 9. Commentary / link behaviour

- The right sidebar's primary list is **grouped** commentary, not raw
  links. Groups: `commentaries on the selected segment`, `Sefaria CSV
  links`, `same siman / same daf`, `acharonim / responsa`. A
  computed-on-the-fly fifth group `נפתחו לאחרונה` appears under those.
- Each card has a status badge (`structural`, `sefaria_original`,
  `unresolved`, `recent`) and four actions: `קרא כאן` (expand
  inline preview), `פתח בטאב חדש`, `פתח כאן`, `הוסף לסוגיה`.
- The card title click opens the ref in a **new tab** (matches the UX
  doc's "open in new tab by default" rule for sidebar items).
- The "מפרשים" sub-section under the sidebar holds the
  `focused-commentary` card — used when the user lands in the
  fallback `/api/commentary?base_ref=…&commentator=…&order=…` path
  (i.e. when the marker resolves on the server but no anchor row was
  cached on the client).
- Diagnostics row at the bottom of the sidebar shows the count of
  unresolved markers + missing refs for the active base ref.

## 10. Notes / יומן

- Two modes: source note (attached to the selected ref) and daily
  note (no ref).
- Title + body fields, autosaving draft to `localStorage`.
- Save state indicator: `שומר…` / `נשמר`.
- Edit and delete in place; delete asks for confirmation.
- Notes are stored in the `notes` SQLite table with `note_type`
  (`source` / `daily`) and optional `sugya_id`. Created/updated
  timestamps are UTC ISO.

## 11. Sugya / source-packet system

- A sugya has `id, title, description, root_ref, tags, created_at,
  updated_at`. Sources are `{ref, he_ref, work_title, relation,
  order_index}` with `relation ∈ {root, commentary, sefaria_link,
  structural_link, nearby, search_hit, manual}`.
- Sources are added from segment cards, sidebar cards, or hover
  popovers.
- Export writes `workspace/sugyot/<id>-<slug>/source_packet.json`
  containing the sugya, the resolved sources with display text +
  preview, attached notes (by ref or by `sugya_id`), and a
  `link_summary` map of status → count.
- `workspace/sugyot/` already has 17 packets from prior QA runs.

## 12. Future-AI boundary

`docs/FUTURE_AI_LAYER.md` defines the rules. Current code obeys them:
- **No AI calls anywhere.** No `requests.post` / `httpx.post` to any
  model API in `backend/app` or `tools/`. Verified by file scan.
- AI-generated link statuses (`citation_candidate, ai_candidate,
  approved, rejected`) are not yet produced — link counts confirm
  this. The schema reserves the columns.
- The sugya source packet is the intended hand-off shape: bounded,
  ref-aware, includes display text + notes + link summary. A
  downstream AI layer is expected to consume those JSON files.

## 13. Current QA commands

From `README.md` and `qa/run_qa.ps1`:

```powershell
.\qa\run_qa.ps1                                        # full PASS/FAIL harness
.\.venv\Scripts\python -m pytest                       # backend
cd frontend; npm run build                             # TS + Vite build
cd frontend; npx playwright test                       # 9 specs

# Manual servers
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011 --reload
cd frontend; npm run dev -- --host 127.0.0.1          # serves on 5177
```

`qa/QA_REPORT.md` (2026-05-05): Overall **PASS**. Backend pytest 19/19,
frontend build OK, Playwright E2E 9/9.

## 14. Known limitations

- `Responsa` and `Tanakh` library categories are declared visible but
  contain zero works, so users will see empty branches.
- 24,127 commentary anchors (~12%) are unresolved. Many appear to come
  from Tur decimal-order markers and from commentaries that weren't
  imported (e.g. Sha'arei Teshuvah only on OC; some Pri Megadim
  variants absent).
- Hover preview is bound on the entire reader article, so the handler
  fires constantly during normal reading even though the popover
  itself is gated to markers — wastes JS work, can flicker.
- Inline marker single-click does **not** open a new tab (it focuses
  the sidebar card). Double-click is the only marker-shortcut for
  "open in new tab", and the user has no on-screen hint.
- Tabs are static buttons — no overflow scroll, no middle-click close,
  no keyboard shortcut, no per-type icon, no drag-reorder.
- `/api/links` and `/api/notes` are not cached client-side, so rapid
  segment clicks can refetch.
- `find_segment_by_ref` falls back to a full scan when the exact ref
  misses, which can be O(290K) per call.
- App is one giant `App.tsx` — refactoring is risky against the
  Playwright `data-testid` expectations.
- Single-user, no auth, no multi-device sync.
- AI: intentionally not implemented.

## 15. Recommended next improvements

In priority order (cheapest meaningful wins first). All of these are
small enough to ship behind preserved Playwright IDs.

1. **Hover scope fix**: bind `mouseenter/leave` directly on
   `.comment-marker` (delegated). Plain text never enters the JS
   handler. Eliminates flicker and JS cost.
2. **Click latency**: cache `/api/links` and `/api/notes` per ref
   client-side; cancel in-flight fetches with `AbortController` on
   rapid clicks.
3. **Commentary panel reshape**: drive the primary list directly from
   `commentary_anchors` for the active ref, ordered by `marker_order`,
   deduped by commentator; collapse the rest under one header; hide
   unresolved behind a toggle.
4. **Marker click default = preview popover with new-tab CTA**: keep
   single-click as "show source quickly", make `פתח בטאב חדש` the
   primary CTA, document double-click as the express new-tab
   shortcut.
5. **Tab affordances**: overflow scroll, middle-click close, Ctrl+W,
   per-type icon. Defer drag-reorder.
6. **Tree clean-up**: hide empty top-level categories until populated.
7. **Anchor resolution**: investigate Tur decimal-order rows and
   non-OC commentaries; add a fallback resolver in
   `commentary_item_from_ref` so unresolved counts drop.
8. **`find_segment_by_ref` index**: add a normalised-ref column +
   index to remove the O(N) fallback.
9. **Refactor `App.tsx` into components** (Library, ReaderHeader,
   Reader, RightPanel, Tabs, Notes, Sugya, PreviewPopover) without
   changing behaviour or testids.
10. **Future-AI surface (no AI calls)**: add a GET version of the
    source-packet endpoint so consumers don't need to trigger a disk
    write to fetch.
