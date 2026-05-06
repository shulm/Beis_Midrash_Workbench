# Workspace UX

The workbench now has a two-layer workspace model.

## User-Comfort Layer

- The reader supports multiple in-app tabs.
- A tab can represent reader state, search state, sugya work, or notes.
- Tabs are stored in `localStorage` under `sefaria-workbench-session-v2`.
- Session restore preserves open tabs, active tab id, current refs, selected work/section ids, and best-effort scroll positions.
- Recent refs and favorites are persisted in SQLite app-owned tables:
  - `recent_refs`
  - `favorites`
- Back/forward navigation is handled in the browser session state, not the URL.

## Reader Behavior

- Opening a work from the library uses the current tab.
- Source actions can open refs in the current tab or a new tab.
- Segment clicks continue to select a ref and load links/notes.
- Inline commentary markers focus the matching grouped commentary card in the sidebar, using `scrollIntoView({ block: "start" })` so the card opens in a readable position without hunting through the list.
- Commentary and linked-source cards open in a new tab by default. The secondary `open here` action is kept for replacing the current tab deliberately.

## Hover Previews

`GET /api/preview?ref=...` powers preview popovers for:

- inline commentary markers in the reader
- sidebar links
- recent refs
- favorites

Normal reader text, segment cards, and paragraph spans do not trigger previews. Reader previews are intentionally marker-only, so learning flow stays calm while moving the mouse through the main text.

The client debounces requests and caches previews in memory. Hovering never navigates; the preview provides explicit buttons for:

- `פתח`
- `פתח בטאב חדש`
- `הוסף לסוגיה`

Unresolved refs return a graceful `exists: false` payload.

## Commentary Panel

The linked-source sidebar is grouped around the currently selected base ref rather than a raw dump. The current groups are:

- commentaries on the selected segment
- Sefaria CSV links
- same siman / same daf
- acharonim / responsa
- recently opened refs

Cards are collapsed by default, carry status badges such as `structural`, `sefaria_original`, and `unresolved`, and expose deterministic actions: open in a new tab, open here, and add to sugya. Inline markers focus and expand the corresponding card when the anchor resolves.

The backend endpoint `GET /api/commentary?ref=...` uses commentary anchors first, CSV links second, and structural links third. The local DB now maintains indexes on exact refs, link endpoints, and commentary markers so hover and sidebar lookup stay fast.

## Library Scope

The default library tree is intentionally narrow:

- `Halakhah`
- `Responsa`
- `Talmud`
- `Tanakh`

This keeps the MVP focused on daily Beis Midrash use while the selected corpus and ref repair mature.

## יומן Notes

Notes remain simple and deterministic:

- source note for the current ref
- daily note without a ref
- local draft autosave
- edit and delete with confirmation
- visible save status: `שומר...` / `נשמר`

The existing `notes` table is extended with app-owned metadata while preserving old note behavior.
