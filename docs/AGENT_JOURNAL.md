# Agent Journal

Shared journal for Claude Code and Codex working on the Sefaria Workbench.
Each entry is timestamped and signed. Append, do not rewrite history.

---

## 2026-05-04 — Claude Code — first review pass

### Repository state
- Project root: `F:\PostDoc\SefariaWorkbench_Codex` (separate from sibling
  `F:\PostDoc\SefariaWorkbench`).
- Not under git (no `.git` directory). Branch / dirty state cannot be reported.
- Inferred: this is a Codex fork of the upstream workbench (see
  `docs/CODEX_FORK_NOTE.md` — not opened in this pass).

### Files / docs reviewed in this pass
- `README.md`
- `docs/WORKSPACE_UX.md`
- `docs/SUGYA_SOURCE_PACKET.md`
- `docs/FUTURE_AI_LAYER.md`
- `qa/QA_REPORT.md` (PASS as of 2026-05-05)
- `backend/app/main.py` (1,234 lines, single module — every API route lives here)
- `backend/app/db.py` (25 lines — `connect()` + `get_db_path()`)
- `backend/app/routes/` exists but is empty
- `frontend/src/App.tsx` (1,772 lines, single component)
- `frontend/src/styles.css` (735 lines)
- `frontend/src/components/` exists but is empty
- `frontend/tests/e2e/*.spec.ts` (5 specs, all passing per QA report)
- `tools/common.py` (1,065 lines — `PATH_SEP`, `parse_path`, importer
  schema, normalization helpers)
- DB direct read of schema + counts (see below)

### Database snapshot (read-only)
- `data/workbench.sqlite` is real and populated.
- Tables (16): `works, segments, segments_fts(+aux), sections, library_nodes,
  commentary_anchors, links, notes, recent_refs, favorites, sugyot,
  sugya_sources`.
- Counts: `works=47, segments=290,090, sections=25,840 (parts=28,
  simanim=25,441, dafim=363, intros=8), library_nodes=29,
  commentary_anchors=196,894, links=667,013, notes=18, sugyot=17,
  sugya_sources=29, favorites=0, recent_refs=16`.
- Commentary anchor resolution: `resolved=169,695 (86.2%),
  daf_fallback=3,072 (1.6%), unresolved=24,127 (12.2%)`.
- Anchor sources: `txt_commentary_marker=135,715 (SA),
  tur_txt_commentary_marker=55,963, talmud_line=5,216 (Berakhot synth)`.
- Link statuses: `sefaria_original=494,246 (74%),
  structural=172,767 (26%)`. No AI links — matches the FUTURE_AI policy.
- Visible top-level categories per code: `Halakhah, Responsa, Talmud, Tanakh`.
  Actually populated: `Halakhah` (44 works) and `Talmud` (3 works: Berakhot
  + Rashi on Berakhot + Tosafot on Berakhot). `Responsa` and `Tanakh` are
  declared but empty — UI will show empty branches.

### Current architecture summary (inferred)
- **Backend**: FastAPI single-module monolith. Routes:
  `/api/health, /api/works, /api/library, /api/categories (alias),
  /api/works/{id}/sections, /api/works/{id}/segments?section_id=,
  /api/commentary?ref|base_ref&commentator&order, /api/search,
  /api/ref, /api/preview, /api/links, /api/notes (CRUD+PATCH+DELETE),
  /api/recent-refs, /api/favorites (POST+DELETE), /api/sugyot
  (CRUD+sources+export-source-packet)`.
- **DB connector**: `backend/app/db.py:connect()` opens `data/workbench.sqlite`
  with `foreign_keys=ON, busy_timeout=30000`. No WAL mode set here (importer
  side handles WAL in `tools/common.connect_db`). Lifespan hook ensures
  workspace tables exist on startup.
- **Importer**: `tools/import_selected_texts.py` + `tools/import_links.py`
  + `tools/check_commentary_anchors.py` populate everything. Read-only against
  `F:\Sefaria-Export-master`.
- **Frontend**: React/Vite/TS, one `App.tsx` component. RTL three-column
  shell. State persists in `localStorage` (session, expanded tree, note
  draft). Uses `lucide-react` icons.
- **Workspace tabs**: stored under `sefaria-workbench-session-v2`. Tabs carry
  `{type, title, ref, workId, sectionId, query, scrollTop}` and are switched
  via `switchTab()` which refetches the ref or work.
- **Hover preview**: `previewTimerRef` debounces ~180 ms; `previewCache`
  memoises results. Currently fired by **`onMouseOver` on the entire
  `<article class="segment">`** with a `closest('[data-preview-kind=
  "commentary-marker"][data-preview-ref]')` filter inside the handler.
- **Inline commentary**: `renderSegmentHtml` rewrites `<i data-commentator>`
  into `<sup class="comment-marker">` with `data-preview-kind`,
  `data-preview-ref` (when the anchor is resolved), and `data-commentator/
  data-order`. Click handler `focusCommentaryPanelItem` selects the segment
  and either expands the matching commentary card in the right sidebar or
  falls back to `focusCommentary()` which calls `/api/commentary?
  base_ref=...&commentator=...&order=...`.
- **Right sidebar**: grouped commentary cards from `grouped_commentary_for_ref`
  (groups: `commentaries, sefaria_links, nearby, acharonim_responsa`). Each
  card has `קרא כאן / פתח בטאב חדש / פתח כאן / הוסף לסוגיה`. The `link-title`
  click opens the ref in a **new tab** (good — matches the spec).
- **Sugya**: in-DB sugyot + sources. Export writes
  `workspace/sugyot/<id>-<slug>/source_packet.json`. ~17 QA sugyot already
  exported (see `workspace/sugyot/`).
- **No AI**: no model calls anywhere; the source packet is the AI boundary.

### Suspected UX / data issues (mapped to the user's list)

1. **Hover preview triggers too broadly.**
   - Source: `App.tsx:1116-1126 handleSegmentHover`. The handler is on
     `<article>` `onMouseOver` so every mouse move within a segment fires
     the function. The filter `target.closest('[data-preview-kind=
     "commentary-marker"][data-preview-ref]')` does prevent showing the
     popover on plain text, but the function still runs on every mouse
     move and calls `hidePreview()` (which schedules a 120 ms timer).
   - In practice: the popover doesn't appear over plain text (good), but
     the constant `mouseover→hidePreview` churn can flicker the popover
     when moving from one marker to a neighbour. Worse, the doc
     `docs/WORKSPACE_UX.md` claims previews fire for "sidebar links,
     recent refs, favorites" — those are bound on `onMouseEnter` of the
     row, **but** the segment handler is `onMouseOver` on the whole
     article. Inconsistent and over-broad relative to the doc.
   - Recommended fix: bind `onMouseEnter` / `onMouseLeave` directly on the
     `.comment-marker` `<sup>` via event delegation but **also** gate the
     handler so it returns immediately when target is not a marker, with
     no `hidePreview` from non-markers (the popover should hide only
     on actual leave from the marker or popover itself). Could simplify
     by attaching listeners imperatively in a `useEffect` that walks
     `.comment-marker` per segment.

2. **Sidebar list is not synchronised commentary-only.**
   - `grouped_commentary_for_ref` already produces 4 groups but the
     current UI shows all four equally and the `commentaries` group can
     contain unresolved entries (`status=unresolved`, `can_open=false`)
     which clutter the list.
   - Recommended fix:
     a. Surface a *primary* group that is exactly "commentators that
        match the markers in this base segment" with each commentator
        sorted by `marker_order`, deduped. The current `commentaries`
        group is close but mixes structural-link rows that don't
        correspond to a marker. Use `commentary_anchors` directly for
        the primary panel; relegate the rest to secondary groups.
     b. Hide unresolved markers behind a "show unresolved" toggle.
     c. Keep `nearby / sefaria_links / acharonim_responsa` but fold
        them under a single collapsed "עוד מקורות" header by default.

3. **Some markers don't open useful content.**
   - 24,127 unresolved + 24,127×0 missing ref previews — those click as
     `unresolved` cards. The user is right.
   - Causes worth checking (deferred to implementation):
     - missing target works (e.g. Sha'arei Teshuvah on YD/EH/CM not
       imported, only OC).
     - decimal-order Tur markers where `<i data-order="1.1">` resolves
       to `Title 1:1` only when imported, sometimes the Tur seif is
       imported as `1` (depth-2) and the marker expects `1:1` (depth-3).
       Confirmed by skim of `import_selected_texts.py`/anchor stats:
       `tur_txt_commentary_marker=55,963` total, `unresolved=24,127`
       overall — many of the unresolved are from Tur. Need to read
       `tools/import_selected_texts.py` more carefully before fixing.
     - `talmud_line=5,216` synthetic Rashi/Tosafot anchors with
       `daf_fallback=3,072` — the daf-fallback rows do open content
       (the daf root) but not the line. Acceptable for now but the user
       should be told that opens a daf, not a line.

4. **Opening commentary should default to a new tab.**
   - The right-sidebar `link-title` click already calls
     `openRefInNewTab(item.ref)` (App.tsx:1529). Good.
   - But: clicking an inline marker in the reader does **not** open in
     a new tab — it expands the matching card in the right sidebar
     (`focusCommentaryPanelItem`). Double-click on the marker opens a
     new tab (`event.detail >= 2`). That's a hidden interaction the
     user might not discover. The user's stated UX wants "open in new
     tab by default". Suggested middle ground: single-click opens the
     hover popover with explicit "פתח / פתח בטאב חדש / קרא כאן"
     buttons (matches the doc) **and** the right-sidebar card focuses;
     keep double-click as the express "new tab" shortcut and add a
     visible hint.

5. **Tabs don't feel like browser tabs.**
   - Implemented as plain buttons at the top of the reader pane (no
     reordering, no middle-click close, no Ctrl+W, no overflow scroll
     once tabs exceed available width, no favicons / type icons).
   - Suggested staged improvements: (a) horizontal overflow scroll +
     wrap fallback; (b) middle-click close + keyboard shortcut;
     (c) drag-to-reorder; (d) per-tab type icon
     (`reader/search/sugya/note`); (e) compact close button visible on
     hover only. Defer drag/keyboard until the basic visual fix is in.

6. **Click latency.**
   - Each `selectSegment` fires three parallel fetches: links + grouped
     commentary + notes. `loadCommentaryGroups` caches by ref already
     (good). `links` and `notes` are not cached — clicking the same
     segment twice refetches. Hover triggers `/api/preview` per ref
     unless cached.
   - Inferred bottlenecks: (a) `find_segment_by_ref` falls back to a
     full `segments` table scan for ref normalisation (line 314) — fine
     when the exact ref hits, but the fallback is O(N=290K) per call;
     this is hit any time the cached ref form differs (hebrew
     normalisation issues). (b) `grouped_commentary_for_ref` does two
     queries with `LIMIT 200` — fine. (c) The frontend `selectSegment`
     starts three fetches without abort signals; rapid clicks queue up
     and the *last completed* response wins, causing brief flashes.
   - Suggested fixes (deferred): per-call AbortController; cache
     `links` and `notes` by ref alongside commentary groups; on
     `find_segment_by_ref` fallback, hard-limit the scan and use an
     indexed normalised-ref column instead.

7. **Future learning workflow `Talmud → Rishonim → Tur/BY → SA → SA-comm
   → Responsa`.**
   - The data is there for the first half of the chain (Berakhot +
     Rashi + Tosafot, Tur + Beit Yosef + Bach + Darkhei Moshe + Drisha
     + Prisha, full SA + ~14 SA commentaries, Mishnah Berurah +
     Biur Halacha + Arukh HaShulchan + Kaf HaChayim).
   - Responsa: 0 works imported. The category is declared visible but
     empty. Either import a small responsa pilot or hide the empty
     branch in the tree until populated.
   - The chain can already be navigated by hand via the library tree
     and links sidebar. A guided "מסע למידה" / "learning path" UX is
     the real ask but is out of scope for the first review.

8. **AI: do not add.** Honoured. No new AI in any plan below.

### Proposed staged plan (for the next, *implementation* round)

Stage 0 (this round) — **review + docs only**.
- Append this journal entry. ✔
- Write `docs/CURRENT_APP_DESCRIPTION.md`. ✔
- No code changes.

Stage 1 — **hover scope + click latency** (small, high-leverage).
- Replace the `<article onMouseOver>` handler with a
  `useEffect` that delegates `mouseenter / mouseleave` from
  `.comment-marker` only. Plain-text hover never enters the handler.
- Add per-fetch `AbortController` in `selectSegment` and
  `loadCommentaryGroups`.
- Add a small in-memory cache for `/api/links` and `/api/notes`
  keyed by ref (already done for commentary groups).
- Acceptance: Playwright `workspace.spec.ts` keeps passing; manual
  test confirms no preview appears over plain text and rapid segment
  clicks don't flash stale content.

Stage 2 — **commentary panel reshape**.
- Rebuild the primary right-sidebar group from `commentary_anchors`
  rows directly (filtered to the selected base ref), grouped by
  commentator and ordered by `marker_order`. Drop unresolved items
  behind a toggle.
- Move `nearby + sefaria_links + acharonim_responsa` under one
  collapsed parent.
- Acceptance: `e2e/reader_links.spec.ts` keeps passing; new test
  verifies the marker order in the sidebar matches the marker order
  in the base segment.

Stage 3 — **inline-marker default = new tab**.
- Single-click on a marker: opens the preview popover (already does)
  AND highlights the matching sidebar card.
- The popover's primary CTA becomes `פתח בטאב חדש` (already exists
  but is the third button — promote to first).
- Add a tooltip: "double-click to open in a new tab immediately".
- Acceptance: existing E2E tests pass; new test asserts a single
  click does NOT replace the current tab's text.

Stage 4 — **tabs feel like browser tabs**.
- Horizontal overflow scroll + middle-click close + Ctrl+W shortcut +
  per-type icon.
- Defer drag-reorder.
- Acceptance: existing tab tests pass; new test for middle-click
  close + Ctrl+W.

Stage 5 — **anchor resolution improvements**.
- Read `tools/import_selected_texts.py` to confirm the Tur decimal-order
  bug is real, then patch the resolution layer (not the importer where
  possible — better to have a fallback in `commentary_item_from_ref`).
- Hide the empty `Responsa` and `Tanakh` library branches until
  populated, OR add a small Responsa pilot import.
- Acceptance: `commentary_anchors.unresolved` count drops; QA report
  rerun green.

Stage 6 — **future-AI surface (no AI calls yet)**.
- Add a `/api/sugyot/{id}/source-packet` GET (read-only) so an external
  AI can pull a sugya without triggering the export-to-disk side
  effect. The disk export remains.
- Document in `docs/FUTURE_AI_LAYER.md` how a downstream consumer
  should request the packet.

### Risks
- The single-file `App.tsx` (1,772 lines) is fragile to edit. I will
  split it into small components in stages 1–4 only when the change is
  cheap; bigger restructure should be its own dedicated stage.
- `find_segment_by_ref` full-scan fallback (backend main.py:314) can
  block requests for hundreds of ms under load. Touching it requires
  schema-level change (normalised-ref column + index) which is a
  separate stage with its own QA gate.
- Playwright tests rely on existing `data-testid` values throughout
  `App.tsx`. Any rename will break tests; preserve testids during
  refactors.
- Codex's parallel work: another agent edits the same files. Until
  we both sign each entry here, the only conflict-prevention is
  reading the latest journal first.

### Acceptance checks (for the *next* implementation round)
- `qa\run_qa.ps1` reports `Overall: PASS` (backend pytest, frontend
  build, Playwright E2E).
- DB health endpoint counts unchanged or strictly better
  (more resolved anchors, ≤24,127 unresolved).
- Manual smoke test:
  - Hovering over plain Hebrew text: **no** preview popover.
  - Hovering an inline marker: popover appears within ~200 ms;
    moving away closes it.
  - Single-click marker: sidebar card focuses; reader text is **not**
    replaced.
  - Double-click marker: new tab opens in the workspace.
  - Tabs: middle-click closes; horizontal overflow scrolls.

### Sign-off
Stage 0 complete (review + docs only). No code modified.

— Claude Code
