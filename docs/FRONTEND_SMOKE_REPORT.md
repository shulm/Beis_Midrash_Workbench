# Frontend Smoke Report

Date: 2026-05-04

URL: `http://127.0.0.1:5173`

Backend health during smoke:

- works: 47
- segments: 290090
- links: 667013
- sections: 25840
- library_nodes: 29
- commentary_anchors: 196894

Checks:

- Opened the app and verified the left library tree shows `הלכה` before `תלמוד`.
- Verified the Shulchan Arukh reader exposes part/section controls.
- Clicked `Shulchan Arukh, Orach Chayim 1:1` marker `Magen Avraham` order `2`; the right sidebar displayed `Magen Avraham 1:2` in commentary focus mode.
- Opened `?ref=Berakhot 2a:1`; clicked the synthetic Rashi/Tosafot inline marker and verified the right sidebar displayed the resolved Berakhot commentary.
- Opened the 20 high-link refs from `LINK_MATCH_REPORT.md` through the UI deep-link path, clicked the selected segment, and verified right-sidebar link rows appeared.
- Ran `npm run build` successfully.

## 20 Sidebar Checks

- `Tur, Even HaEzer 141:1`: 500 rows
- `Tur, Even HaEzer 169:1`: 500 rows
- `Tur, Even HaEzer 17:1`: 498 rows
- `Tur, Yoreh De'ah 267:1`: 391 rows
- `Tur, Even HaEzer 177:1`: 370 rows
- `Tur, Even HaEzer 4:1`: 343 rows
- `Shulchan Arukh, Orach Chayim 253:1`: 334 rows
- `Tur, Even HaEzer 93:1`: 333 rows
- `Tur, Yoreh De'ah 331:1`: 322 rows
- `Tur, Even HaEzer 90:1`: 309 rows
- `Tur, Even HaEzer 38:1`: 300 rows
- `Tur, Even HaEzer 154:1`: 300 rows
- `Shulchan Arukh, Choshen Mishpat 163:3`: 297 rows
- `Shulchan Arukh, Yoreh De'ah 70:6`: 294 rows
- `Shulchan Arukh, Choshen Mishpat 46:37`: 293 rows
- `Shulchan Arukh, Orach Chayim 447:5`: 293 rows
- `Tur, Even HaEzer 118:1`: 284 rows
- `Tur, Yoreh De'ah 190:1`: 281 rows
- `Tur, Yoreh De'ah 234:1`: 277 rows
- `Tur, Even HaEzer 143:1`: 273 rows
