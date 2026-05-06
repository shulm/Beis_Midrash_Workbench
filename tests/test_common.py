from pathlib import Path

from tools.common import normalize_hebrew_text, normalize_ref_key, parse_txt_segments


def test_normalize_hebrew_text_strips_markup_and_vowels() -> None:
    assert normalize_hebrew_text("<b>שָׁלוֹם</b>־עולם") == "שלום עולם"


def test_normalize_ref_key_handles_spacing_and_quotes() -> None:
    assert normalize_ref_key("Mishnah Berurah 1 : 1") == normalize_ref_key("Mishnah Berurah 1:1")
    assert normalize_ref_key("ט״ז") == normalize_ref_key('ט"ז')


def test_parse_shulchan_arukh_sample(tmp_path: Path) -> None:
    root = tmp_path
    txt = root / "txt/Halakhah/Shulchan Arukh/Shulchan Arukh, Orach Chayim/Hebrew"
    schema = root / "schemas"
    json_dir = root / "json/Halakhah/Shulchan Arukh/Shulchan Arukh, Orach Chayim/Hebrew"
    txt.mkdir(parents=True)
    schema.mkdir(parents=True)
    json_dir.mkdir(parents=True)
    (schema / "Shulchan_Arukh,_Orach_Chayim.json").write_text(
        '{"title":"Shulchan Arukh, Orach Chayim","heTitle":"שולחן ערוך, אורח חיים","categories":["Halakhah"],"schema":{"nodeType":"JaggedArrayNode"}}',
        encoding="utf-8",
    )
    (json_dir / "merged.json").write_text('{"title":"Shulchan Arukh, Orach Chayim","text":[]}', encoding="utf-8")
    (txt / "merged.txt").write_text(
        "\n".join(
            [
                "Shulchan Arukh, Orach Chayim",
                "שולחן ערוך, אורח חיים",
                "merged",
                "https://www.sefaria.org/Shulchan_Arukh,_Orach_Chayim",
                "",
                "שולחן ערוך, אורח חיים",
                "",
                "Siman 1",
                "<b>פתיחה</b> סעיף ראשון",
                "סעיף שני",
            ]
        ),
        encoding="utf-8",
    )
    work = {
        "title": "Shulchan Arukh, Orach Chayim",
        "he_title": "שולחן ערוך, אורח חיים",
        "categories": ["Halakhah"],
        "txt_rel": r"txt\Halakhah\Shulchan Arukh\Shulchan Arukh, Orach Chayim\Hebrew\merged.txt",
        "json_rel": r"json\Halakhah\Shulchan Arukh\Shulchan Arukh, Orach Chayim\Hebrew\merged.json",
        "schema_file": "Shulchan_Arukh,_Orach_Chayim.json",
    }
    _, drafts, warnings = parse_txt_segments(root, work)
    assert warnings == []
    assert [draft.ref for draft in drafts] == [
        "Shulchan Arukh, Orach Chayim 1:1",
        "Shulchan Arukh, Orach Chayim 1:2",
    ]


def test_parse_seif_katan_and_daf_refs(tmp_path: Path) -> None:
    root = tmp_path
    tur_txt = root / "txt/Halakhah/Tur/Commentary/Bach/Hebrew"
    berakhot_txt = root / "txt/Talmud/Bavli/Seder Zeraim/Berakhot/Hebrew"
    (root / "schemas").mkdir(parents=True)
    (root / "json/Halakhah/Tur/Commentary/Bach/Hebrew").mkdir(parents=True)
    (root / "json/Talmud/Bavli/Seder Zeraim/Berakhot/Hebrew").mkdir(parents=True)
    tur_txt.mkdir(parents=True)
    berakhot_txt.mkdir(parents=True)
    (root / "schemas/Bach.json").write_text(
        '{"title":"Bach","heTitle":"ב״ח","categories":["Halakhah"]}',
        encoding="utf-8",
    )
    (root / "schemas/Berakhot.json").write_text(
        '{"title":"Berakhot","heTitle":"ברכות","categories":["Talmud"]}',
        encoding="utf-8",
    )
    (root / "json/Halakhah/Tur/Commentary/Bach/Hebrew/merged.json").write_text("{}", encoding="utf-8")
    (root / "json/Talmud/Bavli/Seder Zeraim/Berakhot/Hebrew/merged.json").write_text("{}", encoding="utf-8")
    (tur_txt / "merged.txt").write_text(
        "\n".join(["Bach", "ב״ח", "merged", "", "אורח חיים", "Siman 1", "Seif Katan 2", "דיבור"]),
        encoding="utf-8",
    )
    (berakhot_txt / "merged.txt").write_text(
        "\n".join(["Berakhot", "ברכות", "merged", "", "Daf 2a", "שורה ראשונה", "שורה שניה"]),
        encoding="utf-8",
    )
    _, tur_drafts, _ = parse_txt_segments(
        root,
        {
            "title": "Bach",
            "he_title": "ב״ח",
            "categories": ["Halakhah"],
            "txt_rel": r"txt\Halakhah\Tur\Commentary\Bach\Hebrew\merged.txt",
            "json_rel": r"json\Halakhah\Tur\Commentary\Bach\Hebrew\merged.json",
            "schema_file": "Bach.json",
        },
    )
    _, bavli_drafts, _ = parse_txt_segments(
        root,
        {
            "title": "Berakhot",
            "he_title": "ברכות",
            "categories": ["Talmud"],
            "txt_rel": r"txt\Talmud\Bavli\Seder Zeraim\Berakhot\Hebrew\merged.txt",
            "json_rel": r"json\Talmud\Bavli\Seder Zeraim\Berakhot\Hebrew\merged.json",
            "schema_file": "Berakhot.json",
        },
    )
    assert tur_drafts[0].ref == "Bach, Orach Chayim 1:2"
    assert [draft.ref for draft in bavli_drafts] == ["Berakhot 2a:1", "Berakhot 2a:2"]
