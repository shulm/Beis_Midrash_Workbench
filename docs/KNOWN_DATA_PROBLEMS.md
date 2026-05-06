# Known Data Problems

- `books.json` is not present in this local export root; `table_of_contents.json` and `schemas/*.json` are used instead.
- TXT files are the MVP display source, but they are not pure plain text. Shulchan Arukh and Tur include HTML tags and embedded `<i data-commentator>` markers that must be parsed before display.
- JSON `merged.json` shapes differ by work. Base Shulchan Arukh is usually a nested array; Mishnah Berurah and Magen Avraham include intro-node dictionaries plus a default body node; Talmud/commentary files use daf-oriented depth.
- Link CSV headers include the typo `Conection Type`; importers detect both spellings.
- Best-effort refs are intentionally imperfect. Reports classify link matches as `exact`, `normalized`, `book_only`, and `unresolved`.
- `book_only` link matches mean the linked work is imported but the exact segment is not resolved. These rows remain trusted Sefaria link rows, but the UI should not pretend the target segment is guaranteed to be openable.
- Some commentaries use siman-only paragraph order instead of explicit seif markers. The importer resolves these by section/order when possible.
- Shulchan Arukh markers are best-effort integer markers. A large share resolves cleanly, but some marker names point to commentaries outside the current profile or to local numbering that does not match the imported commentary segment.
- Tur decimal markers are preserved as marker labels but resolved by best-effort section/order matching. Decimal marker precision is not yet a reliable canonical ref system.
- Some unresolved marker names come from imported HTML marker labels whose corresponding commentary is not yet in the selected profile, especially technical or less-common marker streams.
- Berakhot Rashi/Tosafot anchors are synthetic line anchors. When an exact line-level commentary segment is absent, the importer may create a `daf_fallback` anchor to the nearest daf-level commentary segment and reports it separately from exact `resolved` anchors.
- `library_nodes` reflects the curated imported profile, not the entire 26GB export tree. The navigation order is intentionally app-facing: `Halakhah`, `Talmud`, then the rest.
- Some imported links point to refs outside the limited MVP subset and are stored as linked refs even when the target text has not yet been imported.
- Commentary grouping now reports unresolved and missing refs through `/api/commentary?ref=...` diagnostics instead of hiding them or treating them as openable.
- Sidebar grouping is heuristic. It classifies linked works into roles such as Talmud, Rishonim, Tur/Beit Yosef, Shulchan Arukh commentaries, Acharonim/Responsa, and Other based on imported work titles/categories. This is for navigation order only, not a scholarly classification guarantee.
- Hover preview in the reader is marker-only. Normal text may contain citations or abbreviations, but those are not preview anchors until a parser/importer has produced an explicit commentary marker or resolved ref.
- Exact ref indexes are app-owned performance helpers inside the local SQLite database. They do not repair unresolved refs; they only make already-imported refs and links fast to query.
