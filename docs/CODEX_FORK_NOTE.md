# Codex Fork Note

This folder is the Codex-owned working copy of the Sefaria Workbench.

- Source copied from: `F:\PostDoc\SefariaWorkbench`
- Codex working copy: `F:\PostDoc\SefariaWorkbench_Codex`
- Read-only Sefaria export: `F:\Sefaria-Export-master`
- Backend port: `8011`
- Frontend port: `5177`
- Vite API proxy: `http://127.0.0.1:8011`

The shared original folder should be treated as another workspace from this point forward. New Codex edits should be made here unless explicitly asked otherwise.

Initial review notes:

- Core upgrade files still contained the expected navigation, section, and commentary-anchor implementation before copying.
- The copied SQLite database contained the expected MVP counts: 47 works, 290090 segments, 667013 links, 25840 sections, 29 library nodes, and 196894 commentary anchors.
- The original project is not a git repository, so file provenance cannot be proven beyond content/timestamp inspection and verification checks.
