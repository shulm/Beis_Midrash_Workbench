# QA Report

- Generated: 2026-05-05T23:03:02.7692461+03:00
- Overall: PASS
- Project: F:\PostDoc\SefariaWorkbench_Codex
- Frontend root: F:\PostDoc\SefariaWorkbench_Codex\frontend
- Backend URL: http://127.0.0.1:8011
- Frontend URL: http://127.0.0.1:5177
- SkipServers: False
- Backend stdout log: F:\PostDoc\SefariaWorkbench_Codex\qa\backend.qa.out.log
- Backend stderr log: F:\PostDoc\SefariaWorkbench_Codex\qa\backend.qa.err.log
- Frontend stdout log: F:\PostDoc\SefariaWorkbench_Codex\qa\frontend.qa.out.log
- Frontend stderr log: F:\PostDoc\SefariaWorkbench_Codex\qa\frontend.qa.err.log

## Preflight

No preflight warnings or errors.

## Database Health

```json
{
    "ok":  true,
    "db_path":  "F:\\PostDoc\\SefariaWorkbench_Codex\\data\\workbench.sqlite",
    "counts":  {
                   "works":  47,
                   "segments":  290090,
                   "links":  667013,
                   "notes":  17,
                   "sections":  25840,
                   "library_nodes":  29,
                   "commentary_anchors":  196894,
                   "recent_refs":  15,
                   "favorites":  0,
                   "sugyot":  16,
                   "sugya_sources":  27
               }
}
```

## Sample Search

```json
[
    {
        "ref":  "Ateret Zekenim on Shulchan Arukh, Orach Chayim 1:1",
        "work_title":  "Ateret Zekenim on Shulchan Arukh, Orach Chayim"
    },
    {
        "ref":  "Ateret Zekenim on Shulchan Arukh, Orach Chayim 1:2",
        "work_title":  "Ateret Zekenim on Shulchan Arukh, Orach Chayim"
    },
    {
        "ref":  "Ateret Zekenim on Shulchan Arukh, Orach Chayim 1:3",
        "work_title":  "Ateret Zekenim on Shulchan Arukh, Orach Chayim"
    }
]
```

## Sample Links

```json
{
    "ref":  "Shulchan Arukh, Orach Chayim 1:1",
    "count":  5,
    "links":  [
                  {
                      "other_ref":  "Be\u0027er HaGolah on Shulchan Arukh, Orach Chayim 1:1",
                      "status":  "structural",
                      "link_type":  "commentary"
                  },
                  {
                      "other_ref":  "Turei Zahav on Shulchan Arukh, Orach Chayim 1:1",
                      "status":  "structural",
                      "link_type":  "commentary"
                  },
                  {
                      "other_ref":  "Ba\u0027er Hetev on Shulchan Arukh, Orach Chayim 1:1",
                      "status":  "structural",
                      "link_type":  "commentary"
                  },
                  {
                      "other_ref":  "Sha\u0027arei Teshuvah on Shulchan Arukh, Orach Chayim 1:1",
                      "status":  "structural",
                      "link_type":  "commentary"
                  },
                  {
                      "other_ref":  "Be\u0027er HaGolah on Shulchan Arukh, Orach Chayim 1:2",
                      "status":  "structural",
                      "link_type":  "commentary"
                  }
              ]
}
```

## Link Source Breakdown

```json
{
    "sefaria_original":  494246,
    "structural":  172767,
    "citation_candidate":  0,
    "ai_candidate":  0,
    "approved":  0,
    "rejected":  0
}
```

## Steps

### Backend pytest: PASS

- Exit code: 0

```text
============================= test session starts =============================
platform win32 -- Python 3.12.4, pytest-8.3.4, pluggy-1.6.0
rootdir: F:\PostDoc\SefariaWorkbench_Codex
plugins: anyio-4.13.0
collected 19 items

tests\test_api.py .                                                      [  5%]
tests\test_api_smoke.py ..                                               [ 15%]
tests\test_common.py ....                                                [ 36%]
tests\test_links_quality.py ..                                           [ 47%]
tests\test_notes_api.py ..                                               [ 57%]
tests\test_search_quality.py ..                                          [ 68%]
tests\test_workspace_features.py ......                                  [100%]

============================= 19 passed in 2.78s ==============================
```

### Frontend build: PASS

- Exit code: 0

```text
> sefaria-workbench-frontend@0.1.0 build
> tsc && vite build

[36mvite v8.0.10 [32mbuilding client environment for production...[36m[39m
[2K
transforming...✓ 1730 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.41 kB │ gzip:  0.27 kB
dist/assets/index-DGtWeFeO.css    8.74 kB │ gzip:  2.48 kB
dist/assets/index-kGHxvPaZ.js   227.49 kB │ gzip: 70.94 kB

[32m✓ built in 342ms[39m
```

### Playwright E2E: PASS

- Exit code: 0

```text
Running 9 tests using 4 workers

  ok 4 [chromium] › tests\e2e\smoke.spec.ts:3:1 › app loads with Hebrew RTL workbench labels (1.7s)
  ok 3 [chromium] › tests\e2e\search.spec.ts:3:1 › user can search Hebrew text and select a result (3.9s)
  ok 1 [chromium] › tests\e2e\reader_links.spec.ts:5:1 › clicking a source updates trusted links in the right sidebar (5.1s)
  ok 2 [chromium] › tests\e2e\notes.spec.ts:3:1 › notes UI creates and lists a note for the selected ref (6.5s)
  ok 5 [chromium] › tests\e2e\workspace.spec.ts:5:1 › reader tabs can open a source in a new tab and restore after reload (6.1s)
  ok 6 [chromium] › tests\e2e\reader_links.spec.ts:16:1 › clicking an inline commentary marker opens readable commentary focus (4.4s)
  ok 7 [chromium] › tests\e2e\workspace.spec.ts:19:1 › hovering an inline commentary marker shows a preview (3.4s)
  ok 8 [chromium] › tests\e2e\reader_links.spec.ts:35:1 › commentary card opens in a new tab by default (3.4s)
  ok 9 [chromium] › tests\e2e\workspace.spec.ts:34:1 › sugya source packet can be created from the current source (3.2s)

  9 passed (17.0s)
```

