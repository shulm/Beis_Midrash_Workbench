from __future__ import annotations

import csv
import html
import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
DEFAULT_DB_PATH = DATA_DIR / "workbench.sqlite"
DEFAULT_EXPORT_ROOT = Path(r"F:\Sefaria-Export-master")
PATH_SEP = "\x1f"

KEY_TERMS = [
    "Shulchan Arukh",
    "Mishnah Berurah",
    "Magen Avraham",
    "Taz",
    "Turei Zahav",
    "Beit Yosef",
    "Tur",
    "Arukh HaShulchan",
    "Kaf HaChayim",
]

CATEGORY_ORDER = [
    "Halakhah",
    "Talmud",
    "Tanakh",
    "Mishnah",
    "Midrash",
    "Kabbalah",
    "Liturgy",
    "Jewish Thought",
    "Tosefta",
    "Chasidut",
    "Musar",
    "Responsa",
    "Second Temple",
    "Reference",
]

CATEGORY_HE = {
    "Halakhah": "הלכה",
    "Talmud": "תלמוד",
    "Tanakh": "תנ״ך",
    "Mishnah": "משנה",
    "Midrash": "מדרש",
    "Kabbalah": "קבלה",
    "Liturgy": "תפילה",
    "Jewish Thought": "מחשבת ישראל",
    "Tosefta": "תוספתא",
    "Chasidut": "חסידות",
    "Musar": "מוסר",
    "Responsa": "שו״ת",
    "Second Temple": "בית שני",
    "Reference": "עזר",
    "Shulchan Arukh": "שולחן ערוך",
    "Tur": "טור",
    "Commentary": "מפרשים",
    "Bavli": "בבלי",
    "Rishonim on Talmud": "ראשונים על תלמוד",
    "Acharonim on Talmud": "אחרונים על תלמוד",
}


def work_def(
    title: str,
    categories: list[str],
    txt_rel: str,
    schema_file: str,
    *,
    json_rel: str | None = None,
    he_title: str = "",
    base_title: str | None = None,
) -> dict[str, Any]:
    if json_rel is None:
        json_rel = txt_rel.replace("txt\\", "json\\", 1).replace("merged.txt", "merged.json")
    return {
        "title": title,
        "he_title": he_title,
        "categories": categories,
        "txt_rel": txt_rel,
        "json_rel": json_rel,
        "schema_file": schema_file,
        "base_title": base_title,
    }


SELECTED_WORKS: list[dict[str, Any]] = [
    work_def(
        "Shulchan Arukh, Orach Chayim",
        ["Halakhah", "Shulchan Arukh"],
        r"txt\Halakhah\Shulchan Arukh\Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "Shulchan_Arukh,_Orach_Chayim.json",
    ),
    work_def(
        "Shulchan Arukh, Yoreh De'ah",
        ["Halakhah", "Shulchan Arukh"],
        r"txt\Halakhah\Shulchan Arukh\Shulchan Arukh, Yoreh De'ah\Hebrew\merged.txt",
        "Shulchan_Arukh,_Yoreh_De'ah.json",
    ),
    work_def(
        "Shulchan Arukh, Even HaEzer",
        ["Halakhah", "Shulchan Arukh"],
        r"txt\Halakhah\Shulchan Arukh\Shulchan Arukh, Even HaEzer\Hebrew\merged.txt",
        "Shulchan_Arukh,_Even_HaEzer.json",
    ),
    work_def(
        "Shulchan Arukh, Choshen Mishpat",
        ["Halakhah", "Shulchan Arukh"],
        r"txt\Halakhah\Shulchan Arukh\Shulchan Arukh, Choshen Mishpat\Hebrew\merged.txt",
        "Shulchan_Arukh,_Choshen_Mishpat.json",
    ),
    work_def(
        "Mishnah Berurah",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Mishnah Berurah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Mishnah Berurah\Mishnah Berurah\Hebrew\merged.txt",
        "Mishnah_Berurah.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Biur Halacha",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Mishnah Berurah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Mishnah Berurah\Biur Halacha\Hebrew\merged.txt",
        "Biur_Halacha.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Magen Avraham",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Magen Avraham"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Magen Avraham\Magen Avraham\Hebrew\merged.txt",
        "Magen_Avraham.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Ateret Zekenim on Shulchan Arukh, Orach Chayim",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Ateret Zekenim"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Ateret Zekenim\Ateret Zekenim on Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "Ateret_Zekenim_on_Shulchan_Arukh,_Orach_Chayim.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Eshel Avraham on Shulchan Arukh, Orach Chayim",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Eshel Avraham"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Eshel Avraham\Eshel Avraham on Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "Eshel_Avraham_on_Shulchan_Arukh,_Orach_Chayim.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Sha'arei Teshuvah on Shulchan Arukh, Orach Chayim",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Sha'arei Teshuvah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Sha'arei Teshuvah\Sha'arei Teshuvah on Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "Sha'arei_Teshuvah_on_Shulchan_Arukh,_Orach_Chayim.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Kaf HaChayim on Shulchan Arukh, Orach Chayim",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Kaf HaChayim"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Kaf HaChayim\Kaf HaChayim on Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "Kaf_HaChayim_on_Shulchan_Arukh,_Orach_Chayim.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Kaf HaChayim on Shulchan Arukh, Yoreh De'ah",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Kaf HaChayim"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Kaf HaChayim\Kaf HaChayim on Shulchan Arukh, Yoreh De'ah\Hebrew\merged.txt",
        "Kaf_HaChayim_on_Shulchan_Arukh,_Yoreh_De'ah.json",
        base_title="Shulchan Arukh, Yoreh De'ah",
    ),
    work_def(
        "Be'er HaGolah on Shulchan Arukh, Orach Chayim",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Be'er HaGolah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Be'er HaGolah\Be'er HaGolah on Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "Be'er_HaGolah_on_Shulchan_Arukh,_Orach_Chayim.json",
        base_title="Shulchan Arukh, Orach Chayim",
    ),
    work_def(
        "Be'er HaGolah on Shulchan Arukh, Yoreh De'ah",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Be'er HaGolah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Be'er HaGolah\Be'er HaGolah on Shulchan Arukh, Yoreh De'ah\Hebrew\merged.txt",
        "Be'er_HaGolah_on_Shulchan_Arukh,_Yoreh_De'ah.json",
        base_title="Shulchan Arukh, Yoreh De'ah",
    ),
    work_def(
        "Be'er HaGolah on Shulchan Arukh, Even HaEzer",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Be'er HaGolah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Be'er HaGolah\Be'er HaGolah on Shulchan Arukh, Even HaEzer\Hebrew\merged.txt",
        "Be'er_HaGolah_on_Shulchan_Arukh,_Even_HaEzer.json",
        base_title="Shulchan Arukh, Even HaEzer",
    ),
    work_def(
        "Be'er HaGolah on Shulchan Arukh, Choshen Mishpat",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Be'er HaGolah"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Be'er HaGolah\Be'er HaGolah on Shulchan Arukh, Choshen Mishpat\Hebrew\merged.txt",
        "Be'er_HaGolah_on_Shulchan_Arukh,_Choshen_Mishpat.json",
        base_title="Shulchan Arukh, Choshen Mishpat",
    ),
    *[
        work_def(
            f"Ba'er Hetev on Shulchan Arukh, {part}",
            ["Halakhah", "Shulchan Arukh", "Commentary", "Ba'er Hetev"],
            rf"txt\Halakhah\Shulchan Arukh\Commentary\Ba'er Hetev\Ba'er Hetev on Shulchan Arukh, {part}\Hebrew\merged.txt",
            f"Ba'er_Hetev_on_Shulchan_Arukh,_{part.replace(' ', '_')}.json",
            base_title=f"Shulchan Arukh, {part}",
        )
        for part in ["Orach Chayim", "Yoreh De'ah", "Even HaEzer", "Choshen Mishpat"]
    ],
    *[
        work_def(
            f"Turei Zahav on Shulchan Arukh, {part}",
            ["Halakhah", "Shulchan Arukh", "Commentary", "Turei Zahav"],
            rf"txt\Halakhah\Shulchan Arukh\Commentary\Turei Zahav\Turei Zahav on Shulchan Arukh, {part}\Hebrew\merged.txt",
            f"Turei_Zahav_on_Shulchan_Arukh,_{part.replace(' ', '_')}.json",
            base_title=f"Shulchan Arukh, {part}",
        )
        for part in ["Orach Chayim", "Yoreh De'ah", "Even HaEzer", "Choshen Mishpat"]
    ],
    *[
        work_def(
            f"Beur HaGra on Shulchan Arukh, {part}",
            ["Halakhah", "Shulchan Arukh", "Commentary", "Beur HaGra"],
            rf"txt\Halakhah\Shulchan Arukh\Commentary\Beur HaGra\Beur HaGra on Shulchan Arukh, {part}\Hebrew\merged.txt",
            f"Beur_HaGra_on_Shulchan_Arukh,_{part.replace(' ', '_')}.json",
            base_title=f"Shulchan Arukh, {part}",
        )
        for part in ["Orach Chayim", "Yoreh De'ah", "Even HaEzer", "Choshen Mishpat"]
    ],
    work_def(
        "Siftei Kohen on Shulchan Arukh, Yoreh De'ah",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Siftei Kohen"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Siftei Kohen\Siftei Kohen on Shulchan Arukh, Yoreh De'ah\Hebrew\merged.txt",
        "Siftei_Kohen_on_Shulchan_Arukh,_Yoreh_De'ah.json",
        base_title="Shulchan Arukh, Yoreh De'ah",
    ),
    work_def(
        "Siftei Kohen on Shulchan Arukh, Choshen Mishpat",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Siftei Kohen"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Siftei Kohen\Siftei Kohen on Shulchan Arukh, Choshen Mishpat\Hebrew\merged.txt",
        "Siftei_Kohen_on_Shulchan_Arukh,_Choshen_Mishpat.json",
        base_title="Shulchan Arukh, Choshen Mishpat",
    ),
    work_def(
        "Beit Shmuel",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Beit Shmuel"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Beit Shmuel\Beit Shmuel\Hebrew\merged.txt",
        "Beit_Shmuel.json",
        base_title="Shulchan Arukh, Even HaEzer",
    ),
    work_def(
        "Chelkat Mechokek",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Chelkat Mechokek"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Chelkat Mechokek\Chelkat Mechokek\Hebrew\merged.txt",
        "Chelkat_Mechokek.json",
        base_title="Shulchan Arukh, Even HaEzer",
    ),
    *[
        work_def(
            f"Pitchei Teshuva on Shulchan Arukh, {part}",
            ["Halakhah", "Shulchan Arukh", "Commentary", "Pitchei Teshuva"],
            rf"txt\Halakhah\Shulchan Arukh\Commentary\Pitchei Teshuvah\Pitchei Teshuva on Shulchan Arukh, {part}\Hebrew\merged.txt",
            f"Pitchei_Teshuva_on_Shulchan_Arukh,_{part.replace(' ', '_')}.json",
            base_title=f"Shulchan Arukh, {part}",
        )
        for part in ["Yoreh De'ah", "Even HaEzer", "Choshen Mishpat"]
    ],
    work_def(
        "Me'irat Einayim on Shulchan Arukh, Choshen Mishpat",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Me'irat Einayim"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Me'irat Einayim\Me'irat Einayim on Shulchan Arukh, Choshen Mishpat\Hebrew\merged.txt",
        "Me'irat_Einayim_on_Shulchan_Arukh,_Choshen_Mishpat.json",
        base_title="Shulchan Arukh, Choshen Mishpat",
    ),
    work_def(
        "Ketzot HaChoshen on Shulchan Arukh, Choshen Mishpat",
        ["Halakhah", "Shulchan Arukh", "Commentary", "Ketzot HaChoshen"],
        r"txt\Halakhah\Shulchan Arukh\Commentary\Ketzot HaChoshen\Ketzot HaChoshen on Shulchan Arukh, Choshen Mishpat\Hebrew\merged.txt",
        "Ketzot_HaChoshen_on_Shulchan_Arukh,_Choshen_Mishpat.json",
        base_title="Shulchan Arukh, Choshen Mishpat",
    ),
    work_def(
        "Arukh HaShulchan",
        ["Halakhah", "Arukh HaShulchan"],
        r"txt\Halakhah\Arukh HaShulchan\Hebrew\merged.txt",
        "Arukh_HaShulchan.json",
    ),
    work_def(
        "Tur",
        ["Halakhah", "Tur"],
        r"txt\Halakhah\Tur\Tur\Hebrew\merged.txt",
        "Tur.json",
    ),
    *[
        work_def(
            title,
            ["Halakhah", "Tur", "Commentary", title],
            rf"txt\Halakhah\Tur\Commentary\{folder}\Hebrew\merged.txt",
            schema,
            base_title="Tur",
        )
        for title, folder, schema in [
            ("Bach", "Bach", "Bach.json"),
            ("Beit Yosef", "Beit Yosef", "Beit_Yosef.json"),
            ("Darkhei Moshe", "Darkhei Moshe", "Darkhei_Moshe.json"),
            ("Drisha", "Drisha", "Drisha.json"),
            ("Prisha", "Prisha", "Prisha.json"),
        ]
    ],
    work_def(
        "Berakhot",
        ["Talmud", "Bavli", "Seder Zeraim"],
        r"txt\Talmud\Bavli\Seder Zeraim\Berakhot\Hebrew\merged.txt",
        "Berakhot.json",
    ),
    work_def(
        "Rashi on Berakhot",
        ["Talmud", "Bavli", "Rishonim on Talmud", "Rashi"],
        r"txt\Talmud\Bavli\Rishonim on Talmud\Rashi\Seder Zeraim\Rashi on Berakhot\Hebrew\merged.txt",
        "Rashi_on_Berakhot.json",
        base_title="Berakhot",
    ),
    work_def(
        "Tosafot on Berakhot",
        ["Talmud", "Bavli", "Rishonim on Talmud", "Tosafot"],
        r"txt\Talmud\Bavli\Rishonim on Talmud\Tosafot\Seder Zeraim\Tosafot on Berakhot\Hebrew\merged.txt",
        "Tosafot_on_Berakhot.json",
        base_title="Berakhot",
    ),
]

SA_COMMENTARY_BY_PART: dict[str, dict[str, str]] = {
    "Orach Chayim": {
        "Ateret Zekenim": "Ateret Zekenim on Shulchan Arukh, Orach Chayim",
        "Ba'er Hetev": "Ba'er Hetev on Shulchan Arukh, Orach Chayim",
        "Be'er HaGolah": "Be'er HaGolah on Shulchan Arukh, Orach Chayim",
        "Beur HaGra": "Beur HaGra on Shulchan Arukh, Orach Chayim",
        "Biur Halacha": "Biur Halacha",
        "Eshel Avraham": "Eshel Avraham on Shulchan Arukh, Orach Chayim",
        "Kaf HaChayim": "Kaf HaChayim on Shulchan Arukh, Orach Chayim",
        "Magen Avraham": "Magen Avraham",
        "Mishnah Berurah": "Mishnah Berurah",
        "Sha'arei Teshuvah": "Sha'arei Teshuvah on Shulchan Arukh, Orach Chayim",
        "Taz": "Turei Zahav on Shulchan Arukh, Orach Chayim",
        "Turei Zahav": "Turei Zahav on Shulchan Arukh, Orach Chayim",
    },
    "Yoreh De'ah": {
        "Ba'er Hetev": "Ba'er Hetev on Shulchan Arukh, Yoreh De'ah",
        "Be'er HaGolah": "Be'er HaGolah on Shulchan Arukh, Yoreh De'ah",
        "Beur HaGra": "Beur HaGra on Shulchan Arukh, Yoreh De'ah",
        "Kaf HaChayim": "Kaf HaChayim on Shulchan Arukh, Yoreh De'ah",
        "Pithei Teshuva": "Pitchei Teshuva on Shulchan Arukh, Yoreh De'ah",
        "Pitchei Teshuva": "Pitchei Teshuva on Shulchan Arukh, Yoreh De'ah",
        "Siftei Kohen": "Siftei Kohen on Shulchan Arukh, Yoreh De'ah",
        "Taz": "Turei Zahav on Shulchan Arukh, Yoreh De'ah",
        "Turei Zahav": "Turei Zahav on Shulchan Arukh, Yoreh De'ah",
    },
    "Even HaEzer": {
        "Ba'er Hetev": "Ba'er Hetev on Shulchan Arukh, Even HaEzer",
        "Be'er HaGolah": "Be'er HaGolah on Shulchan Arukh, Even HaEzer",
        "Beit Shmuel": "Beit Shmuel",
        "Beur HaGra": "Beur HaGra on Shulchan Arukh, Even HaEzer",
        "Chelkat Mechokek": "Chelkat Mechokek",
        "Pithei Teshuva": "Pitchei Teshuva on Shulchan Arukh, Even HaEzer",
        "Pitchei Teshuva": "Pitchei Teshuva on Shulchan Arukh, Even HaEzer",
        "Taz": "Turei Zahav on Shulchan Arukh, Even HaEzer",
        "Turei Zahav": "Turei Zahav on Shulchan Arukh, Even HaEzer",
    },
    "Choshen Mishpat": {
        "Ba'er Hetev": "Ba'er Hetev on Shulchan Arukh, Choshen Mishpat",
        "Be'er HaGolah": "Be'er HaGolah on Shulchan Arukh, Choshen Mishpat",
        "Beur HaGra": "Beur HaGra on Shulchan Arukh, Choshen Mishpat",
        "Ketzot HaChoshen": "Ketzot HaChoshen on Shulchan Arukh, Choshen Mishpat",
        "Me'irat Einayim": "Me'irat Einayim on Shulchan Arukh, Choshen Mishpat",
        "Pithei Teshuva": "Pitchei Teshuva on Shulchan Arukh, Choshen Mishpat",
        "Pitchei Teshuva": "Pitchei Teshuva on Shulchan Arukh, Choshen Mishpat",
        "Siftei Kohen": "Siftei Kohen on Shulchan Arukh, Choshen Mishpat",
        "Taz": "Turei Zahav on Shulchan Arukh, Choshen Mishpat",
        "Turei Zahav": "Turei Zahav on Shulchan Arukh, Choshen Mishpat",
    },
}

TUR_COMMENTARY_TITLES = {
    "Bach": "Bach",
    "Beit_Yosef": "Beit Yosef",
    "Beit Yosef": "Beit Yosef",
    "Darchei Moshe": "Darkhei Moshe",
    "Darkhei Moshe": "Darkhei Moshe",
    "Drisha": "Drisha",
    "Prisha": "Prisha",
}

TALMUD_LINE_COMMENTARIES = {
    "Rashi": "Rashi on Berakhot",
    "Tosafot": "Tosafot on Berakhot",
}

COMMENTARY_MARKER_TITLE_MAP = SA_COMMENTARY_BY_PART["Orach Chayim"]

TAG_RE = re.compile(r"<[^>]+>")
NIQQUD_TROP_RE = re.compile(r"[\u0591-\u05BD\u05BF-\u05C7]")
WHITESPACE_RE = re.compile(r"\s+")
STRUCTURAL_MARKER_RE = re.compile(r"^(Siman|Seif|Seif Katan|Daf|Line|Chapter|Mishnah)\s+(.+)$", re.IGNORECASE)
SIMAN_RE = re.compile(r"^Siman\s+(\d+)\s*$", re.IGNORECASE)
SEIF_RE = re.compile(r"^Seif\s+(\d+(?:\.\d+)*)\s*$", re.IGNORECASE)
SEIF_KATAN_RE = re.compile(r"^Seif Katan\s+(\d+(?:\.\d+)*)\s*$", re.IGNORECASE)
DAF_RE = re.compile(r"^Daf\s+([0-9]+[ab])\s*$", re.IGNORECASE)
LINE_RE = re.compile(r"^Line\s+(\d+)\s*$", re.IGNORECASE)
DAF_LABEL_RE = re.compile(r"^\d+[ab]$")
PART_TITLE_MAP = {
    "אורח חיים": "Orach Chayim",
    "Orach Chayim": "Orach Chayim",
    "Orach Chaim": "Orach Chayim",
    "יורה דעה": "Yoreh De'ah",
    "Yoreh De'ah": "Yoreh De'ah",
    "Yoreh Deah": "Yoreh De'ah",
    "אבן העזר": "Even HaEzer",
    "Even HaEzer": "Even HaEzer",
    "חושן משפט": "Choshen Mishpat",
    "Choshen Mishpat": "Choshen Mishpat",
}
PART_NAMES = set(PART_TITLE_MAP.values())


@dataclass(frozen=True)
class SegmentDraft:
    ref: str
    he_ref: str
    section_path: list[str | int]
    segment_order: int
    text: str


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)


def relpath(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(path)


def read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_work_metadata(export_root: Path, work: dict[str, Any]) -> dict[str, Any]:
    schema_path = export_root / "schemas" / work["schema_file"]
    json_path = export_root / work["json_rel"]
    schema = read_json(schema_path) or {}
    version = read_json(json_path) or {}
    title = schema.get("title") or version.get("title") or work["title"]
    he_title = schema.get("heTitle") or work.get("he_title") or title
    categories = schema.get("categories") or work.get("categories") or []
    if not categories:
        categories = work.get("categories") or []
    return {
        "title": title,
        "he_title": he_title,
        "categories": categories,
        "schema": schema,
        "schema_path": schema_path if schema_path.exists() else None,
        "json_path": json_path if json_path.exists() else None,
    }


def schema_intro_titles(schema: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    root = schema.get("schema") if isinstance(schema.get("schema"), dict) else schema
    for node in root.get("nodes", []) if isinstance(root, dict) else []:
        if node.get("default") or node.get("key") == "default":
            continue
        en = node.get("title") or node.get("key")
        he = node.get("heTitle")
        if en:
            result[str(en)] = str(en)
        if he and en:
            result[str(he)] = str(en)
    return result


def strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    return html.unescape(TAG_RE.sub(" ", text))


def normalize_hebrew_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", strip_html(text))
    text = NIQQUD_TROP_RE.sub("", text)
    replacements = {
        "\u05be": " ",
        "\u05c0": " ",
        "\u05f3": "'",
        "\u05f4": '"',
        "׳": "'",
        "״": '"',
        "–": "-",
        "—": "-",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = re.sub(r"[.,;:!?()\[\]{}<>]", " ", text)
    return WHITESPACE_RE.sub(" ", text).strip()


def normalize_ref_key(ref: str) -> str:
    ref = unicodedata.normalize("NFKC", ref or "")
    ref = ref.replace("׳", "'").replace("״", '"').replace("\u05f3", "'").replace("\u05f4", '"')
    ref = ref.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    ref = re.sub(r"\s*,\s*", ", ", ref)
    ref = re.sub(r"\s*:\s*", ":", ref)
    ref = re.sub(r"\s+", " ", ref)
    return ref.strip().casefold()


def ref_book_title(ref: str, titles: Iterable[str]) -> str | None:
    ref_norm = normalize_ref_key(ref)
    for title in sorted(titles, key=len, reverse=True):
        title_norm = normalize_ref_key(title)
        if ref_norm == title_norm or ref_norm.startswith(title_norm + " "):
            return title
    return None


def path_key(path: list[str | int]) -> str:
    return PATH_SEP.join(str(part) for part in path)


def parse_path(value: str | None) -> list[str | int]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []
    return parsed if isinstance(parsed, list) else []


def parse_number_path(value: str) -> list[int]:
    return [int(part) for part in value.split(".") if part.isdigit()]


def body_start_index(lines: list[str], title: str, he_title: str) -> int:
    candidates = {title.strip(), he_title.strip()}
    for i, line in enumerate(lines[:80]):
        stripped = line.strip()
        if i >= 4 and stripped in candidates and not stripped.startswith("-"):
            return i + 1
    for i, line in enumerate(lines):
        if STRUCTURAL_MARKER_RE.match(line.strip()) or line.strip() in PART_TITLE_MAP:
            return i
    return 0


def clean_segment_text(lines: list[str] | str) -> str:
    if isinstance(lines, list):
        text = "\n".join(line.rstrip() for line in lines)
    else:
        text = lines
    return text.strip()


def make_ref(title: str, he_title: str, path: list[str | int]) -> tuple[str, str]:
    if not path:
        return title, he_title
    if isinstance(path[0], str) and DAF_LABEL_RE.match(path[0]):
        tail = str(path[0])
        if len(path) > 1:
            tail = f"{tail}:{':'.join(str(part) for part in path[1:])}"
        return f"{title} {tail}", f"{he_title} {tail}"
    if isinstance(path[0], str) and not str(path[0]).isdigit():
        head = str(path[0])
        rest = path[1:]
        if head in PART_NAMES and rest:
            tail = f"{head} {':'.join(str(part) for part in rest)}"
            return f"{title}, {tail}", f"{he_title}, {tail}"
        tail = " ".join(str(part) for part in path)
    else:
        tail = ":".join(str(part) for part in path)
    return f"{title} {tail}", f"{he_title} {tail}"


def parse_txt_segments(export_root: Path, work: dict[str, Any]) -> tuple[dict[str, Any], list[SegmentDraft], list[str]]:
    metadata = load_work_metadata(export_root, work)
    title = metadata["title"]
    he_title = metadata["he_title"]
    txt_path = export_root / work["txt_rel"]
    warnings: list[str] = []
    if not txt_path.exists():
        return metadata, [], [f"Missing TXT file: {txt_path}"]

    lines = txt_path.read_text(encoding="utf-8", errors="replace").splitlines()
    start = body_start_index(lines, title, he_title)
    body = lines[start:]
    schema_titles = schema_intro_titles(metadata["schema"])
    has_explicit_leaf = any(SEIF_RE.match(line.strip()) or SEIF_KATAN_RE.match(line.strip()) for line in body)
    has_explicit_line = any(LINE_RE.match(line.strip()) for line in body)

    drafts: list[SegmentDraft] = []
    segment_order = 0
    current_siman: int | None = None
    current_leaf_path: list[int] | None = None
    current_daf: str | None = None
    current_line: int | None = None
    current_intro: str | None = None
    current_part: str | None = None
    intro_order = 0
    buffer: list[str] = []

    def emit(path: list[str | int], text_lines: list[str] | str) -> None:
        nonlocal segment_order
        text = clean_segment_text(text_lines)
        if not text:
            return
        ref, he_ref = make_ref(title, he_title, path)
        segment_order += 1
        drafts.append(SegmentDraft(ref=ref, he_ref=he_ref, section_path=path, segment_order=segment_order, text=text))

    def flush_explicit() -> None:
        nonlocal buffer
        if current_siman is not None and current_leaf_path and buffer:
            path = ([current_part] if current_part else []) + [current_siman] + current_leaf_path
            emit(path, buffer)
        elif current_daf is not None and current_line is not None and buffer:
            emit([current_daf, current_line], buffer)
        buffer = []

    for raw_line in body:
        stripped = raw_line.strip()

        if stripped in PART_TITLE_MAP:
            flush_explicit()
            current_part = PART_TITLE_MAP[stripped]
            current_siman = None
            current_leaf_path = None
            current_daf = None
            current_line = None
            current_intro = None
            intro_order = 0
            continue

        siman_match = SIMAN_RE.match(stripped)
        if siman_match:
            flush_explicit()
            current_siman = int(siman_match.group(1))
            current_leaf_path = []
            current_daf = None
            current_line = None
            current_intro = None
            continue

        daf_match = DAF_RE.match(stripped)
        if daf_match:
            flush_explicit()
            current_daf = daf_match.group(1)
            current_line = 0
            current_siman = None
            current_leaf_path = None
            current_intro = None
            continue

        leaf_match = SEIF_KATAN_RE.match(stripped) or SEIF_RE.match(stripped)
        if leaf_match and current_siman is not None:
            flush_explicit()
            current_leaf_path = parse_number_path(leaf_match.group(1))
            continue

        line_match = LINE_RE.match(stripped)
        if line_match and current_daf is not None:
            flush_explicit()
            current_line = int(line_match.group(1))
            continue

        if not stripped:
            if buffer:
                buffer.append("")
            continue

        if current_siman is not None:
            if has_explicit_leaf:
                if not current_leaf_path:
                    current_leaf_path = [1]
                buffer.append(raw_line)
            else:
                current_leaf_path = [(current_leaf_path[0] if current_leaf_path else 0) + 1]
                path = ([current_part] if current_part else []) + [current_siman] + current_leaf_path
                emit(path, raw_line)
            continue

        if current_daf is not None:
            if has_explicit_line:
                if current_line is None:
                    current_line = 1
                buffer.append(raw_line)
            else:
                current_line = (current_line or 0) + 1
                emit([current_daf, current_line], raw_line)
            continue

        if stripped in schema_titles:
            current_intro = schema_titles[stripped]
            intro_order = 0
            continue

        if stripped in {title, he_title, "merged"} or stripped.startswith("http"):
            continue

        if current_intro is None and len(stripped) < 80 and not re.search(r"[.:;]$", stripped):
            current_intro = stripped
            intro_order = 0
            continue

        intro_order += 1
        intro_key = current_intro or "Introduction"
        intro_path = ([current_part] if current_part else []) + [intro_key, intro_order]
        emit(intro_path, raw_line)

    flush_explicit()
    if not drafts:
        warnings.append(f"No segments parsed from {txt_path}")
    return metadata, drafts, warnings


def ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def create_schema(conn: sqlite3.Connection, reset: bool = False) -> None:
    if reset:
        conn.executescript(
            """
            DROP TABLE IF EXISTS segments_fts;
            DROP TABLE IF EXISTS commentary_anchors;
            DROP TABLE IF EXISTS sections;
            DROP TABLE IF EXISTS library_nodes;
            DROP TABLE IF EXISTS sugya_sources;
            DROP TABLE IF EXISTS sugyot;
            DROP TABLE IF EXISTS favorites;
            DROP TABLE IF EXISTS recent_refs;
            DROP TABLE IF EXISTS notes;
            DROP TABLE IF EXISTS links;
            DROP TABLE IF EXISTS segments;
            DROP TABLE IF EXISTS works;
            """
        )
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS works (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            he_title TEXT,
            categories_json TEXT,
            source_format TEXT,
            source_path TEXT,
            schema_path TEXT
        );

        CREATE TABLE IF NOT EXISTS segments (
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL,
            ref TEXT NOT NULL,
            he_ref TEXT,
            section_path TEXT,
            path_key TEXT,
            segment_order INTEGER NOT NULL,
            text TEXT,
            text_norm TEXT,
            FOREIGN KEY(work_id) REFERENCES works(id)
        );

        CREATE TABLE IF NOT EXISTS library_nodes (
            id INTEGER PRIMARY KEY,
            parent_id INTEGER,
            title TEXT NOT NULL,
            he_title TEXT,
            path_json TEXT NOT NULL,
            path_key TEXT NOT NULL UNIQUE,
            depth INTEGER NOT NULL,
            sort_order INTEGER NOT NULL,
            FOREIGN KEY(parent_id) REFERENCES library_nodes(id)
        );

        CREATE TABLE IF NOT EXISTS sections (
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL,
            parent_id INTEGER,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            he_title TEXT,
            path_json TEXT NOT NULL,
            path_key TEXT NOT NULL,
            depth INTEGER NOT NULL,
            sort_order INTEGER NOT NULL,
            first_segment_order INTEGER NOT NULL,
            segment_count INTEGER NOT NULL,
            FOREIGN KEY(work_id) REFERENCES works(id),
            FOREIGN KEY(parent_id) REFERENCES sections(id)
        );

        CREATE TABLE IF NOT EXISTS commentary_anchors (
            id INTEGER PRIMARY KEY,
            base_segment_id INTEGER NOT NULL,
            base_ref TEXT NOT NULL,
            commentator TEXT NOT NULL,
            marker_order TEXT NOT NULL,
            label TEXT,
            resolved_ref TEXT,
            resolved_segment_id INTEGER,
            status TEXT NOT NULL,
            raw_json TEXT,
            FOREIGN KEY(base_segment_id) REFERENCES segments(id),
            FOREIGN KEY(resolved_segment_id) REFERENCES segments(id)
        );

        CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY,
            source_ref TEXT NOT NULL,
            target_ref TEXT NOT NULL,
            link_type TEXT,
            link_source TEXT,
            confidence REAL,
            status TEXT,
            raw_json TEXT
        );

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY,
            ref TEXT NOT NULL,
            sugya_id INTEGER,
            note_type TEXT DEFAULT 'source',
            title TEXT,
            body TEXT,
            tags TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recent_refs (
            ref TEXT PRIMARY KEY,
            he_ref TEXT,
            work_title TEXT,
            last_opened_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS favorites (
            ref TEXT PRIMARY KEY,
            title TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sugyot (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            root_ref TEXT,
            tags TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sugya_sources (
            id INTEGER PRIMARY KEY,
            sugya_id INTEGER NOT NULL,
            ref TEXT NOT NULL,
            he_ref TEXT,
            work_title TEXT,
            relation TEXT NOT NULL,
            order_index INTEGER NOT NULL,
            added_at TEXT NOT NULL,
            FOREIGN KEY(sugya_id) REFERENCES sugyot(id) ON DELETE CASCADE
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS segments_fts
        USING fts5(ref, text_norm, content='segments', content_rowid='id', tokenize='unicode61');

        CREATE INDEX IF NOT EXISTS idx_works_title ON works(title);
        CREATE INDEX IF NOT EXISTS idx_segments_work_order ON segments(work_id, segment_order);
        CREATE INDEX IF NOT EXISTS idx_segments_path_key ON segments(work_id, path_key);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_segments_ref ON segments(ref);
        CREATE INDEX IF NOT EXISTS idx_library_nodes_parent ON library_nodes(parent_id, sort_order);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_sections_work_path ON sections(work_id, path_key);
        CREATE INDEX IF NOT EXISTS idx_sections_parent ON sections(parent_id, sort_order);
        CREATE INDEX IF NOT EXISTS idx_anchors_base ON commentary_anchors(base_ref, commentator, marker_order);
        CREATE INDEX IF NOT EXISTS idx_anchors_resolved ON commentary_anchors(resolved_ref);
        CREATE INDEX IF NOT EXISTS idx_links_source_ref ON links(source_ref);
        CREATE INDEX IF NOT EXISTS idx_links_target_ref ON links(target_ref);
        CREATE INDEX IF NOT EXISTS idx_notes_ref ON notes(ref);
        CREATE INDEX IF NOT EXISTS idx_notes_sugya ON notes(sugya_id);
        CREATE INDEX IF NOT EXISTS idx_recent_refs_last ON recent_refs(last_opened_at);
        CREATE INDEX IF NOT EXISTS idx_sugya_sources_sugya ON sugya_sources(sugya_id, order_index);
        """
    )
    ensure_column(conn, "segments", "path_key", "path_key TEXT")
    ensure_column(conn, "notes", "sugya_id", "sugya_id INTEGER")
    ensure_column(conn, "notes", "note_type", "note_type TEXT DEFAULT 'source'")


def connect_db(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


def section_kind(path: list[str | int]) -> str:
    if not path:
        return "root"
    last = path[-1]
    if len(path) == 1 and isinstance(last, str) and last in PART_NAMES:
        return "part"
    if isinstance(last, str) and DAF_LABEL_RE.match(last):
        return "daf"
    if isinstance(last, str):
        return "intro"
    if len(path) >= 2 and isinstance(path[-2], str) and DAF_LABEL_RE.match(str(path[-2])):
        return "line"
    return "siman" if len(path) <= 2 else "section"


def section_title(path: list[str | int]) -> tuple[str, str]:
    kind = section_kind(path)
    last = path[-1] if path else ""
    if kind == "part":
        return str(last), str(last)
    if kind == "daf":
        return f"Daf {last}", f"דף {last}"
    if kind == "intro":
        return str(last), str(last)
    if kind == "siman":
        return str(last), f"סימן {last}"
    return str(last), str(last)


def section_prefixes(path: list[str | int]) -> list[list[str | int]]:
    if len(path) < 2:
        return []
    return [path[:i] for i in range(1, len(path))]


def rebuild_sections(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM sections")
    stats: dict[tuple[int, str], dict[str, Any]] = {}
    for row in conn.execute("SELECT id, work_id, section_path, path_key, segment_order FROM segments ORDER BY work_id, segment_order"):
        seg_path = parse_path(row["section_path"])
        for prefix in section_prefixes(seg_path):
            key = (int(row["work_id"]), path_key(prefix))
            item = stats.setdefault(
                key,
                {
                    "work_id": int(row["work_id"]),
                    "path": prefix,
                    "first_order": int(row["segment_order"]),
                    "count": 0,
                },
            )
            item["first_order"] = min(item["first_order"], int(row["segment_order"]))
            item["count"] += 1

    inserted: dict[tuple[int, str], int] = {}
    ordered = sorted(stats.values(), key=lambda item: (item["work_id"], len(item["path"]), item["first_order"], path_key(item["path"])))
    for item in ordered:
        prefix = item["path"]
        parent_id = None
        if len(prefix) > 1:
            parent_id = inserted.get((item["work_id"], path_key(prefix[:-1])))
        title, he_title = section_title(prefix)
        cur = conn.execute(
            """
            INSERT INTO sections(work_id, parent_id, kind, title, he_title, path_json, path_key,
                                 depth, sort_order, first_segment_order, segment_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["work_id"],
                parent_id,
                section_kind(prefix),
                title,
                he_title,
                json.dumps(prefix, ensure_ascii=False),
                path_key(prefix),
                len(prefix),
                item["first_order"],
                item["first_order"],
                item["count"],
            ),
        )
        inserted[(item["work_id"], path_key(prefix))] = int(cur.lastrowid)


def category_sort_value(category: str, depth: int) -> int:
    if depth == 1 and category in CATEGORY_ORDER:
        return CATEGORY_ORDER.index(category) * 1000
    return 100000 + sum(ord(ch) for ch in category[:20])


def rebuild_library_nodes(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM library_nodes")
    inserted: dict[str, int] = {}
    rows = conn.execute("SELECT categories_json FROM works ORDER BY id").fetchall()
    for row in rows:
        try:
            categories = json.loads(row["categories_json"] or "[]")
        except json.JSONDecodeError:
            categories = []
        current_path: list[str] = []
        parent_id = None
        for category in categories:
            current_path.append(str(category))
            key = path_key(current_path)
            if key in inserted:
                parent_id = inserted[key]
                continue
            cur = conn.execute(
                """
                INSERT INTO library_nodes(parent_id, title, he_title, path_json, path_key, depth, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    parent_id,
                    str(category),
                    CATEGORY_HE.get(str(category), str(category)),
                    json.dumps(current_path, ensure_ascii=False),
                    key,
                    len(current_path),
                    category_sort_value(str(category), len(current_path)),
                ),
            )
            parent_id = int(cur.lastrowid)
            inserted[key] = parent_id


def iter_link_csv_paths(export_root: Path) -> list[Path]:
    links_dir = export_root / "links"
    return sorted(path for path in links_dir.glob("links*.csv") if re.fullmatch(r"links\d+\.csv", path.name))


def read_csv_samples(path: Path, limit: int = 3) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for row in reader:
            rows.append({str(k): str(v) for k, v in row.items()})
            if len(rows) >= limit:
                break
        return reader.fieldnames or [], rows
