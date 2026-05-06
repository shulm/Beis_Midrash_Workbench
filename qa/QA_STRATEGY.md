# QA Strategy

This QA harness is deterministic first and AI-assisted second. AI may help generate tests, review logs, and suggest fixes, but the pass/fail oracle must be code, API responses, and stable UI assertions.

## Data QA

- Use the existing curated SQLite database or a small `--limit 10` import, not the full 26GB export.
- Keep `F:\Sefaria-Export-master` read-only.
- Validate that `/api/health` reports nonzero works, segments, sections, links, and commentary anchors.
- Keep golden cases in `tests/golden_cases.yaml` for known search queries, refs, link behavior, and notes behavior.
- Treat unresolved refs and `book_only` links as reportable data quality classes, not automatic test failures unless a golden case requires resolution.

## API QA

- Pytest covers health, library order, ref lookup, search quality, links JSON shape, and notes create/list behavior.
- Notes API tests use an isolated temporary SQLite database so repeated QA runs do not depend on or pollute the imported corpus.
- Links tests require valid JSON for both linked and no-link refs.
- Search tests assert minimum deterministic results for Hebrew queries such as `שמע` and `שבת`.

## UI QA

- Playwright tests run against the local app at `http://127.0.0.1:5177`.
- Tests use stable `data-testid` selectors and data attributes instead of fragile CSS layout paths.
- UI checks cover app load, Hebrew labels, search, result selection, sidebar link updates, notes creation, and inline commentary focus.
- Commentary focus is tested for readability: after clicking an inline marker, the focused commentary panel must be visible in the viewport so the user does not need to scroll and search manually.

## AI-Assisted QA

- AI can inspect `qa/QA_REPORT.md`, Playwright traces, screenshots, and pytest failures.
- AI can propose new golden cases after a human identifies important workflows.
- AI should not be the only oracle for correctness.
- AI-created tests should be reviewed for determinism, data independence, and selectors that reflect stable UI contracts.

## Deterministic Boundaries

- Pass/fail must come from pytest, TypeScript/Vite build, and Playwright assertions.
- Tests should avoid timing assumptions beyond explicit waits for local servers and visible UI states.
- Tests should not require cloud services, remote Sefaria access, embeddings, or AI chat.
- QA should not trigger a full import. Import coverage belongs in focused import scripts and reports.
