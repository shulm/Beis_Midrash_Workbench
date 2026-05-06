from __future__ import annotations

from tests.qa_helpers import assert_live_db_exists, live_client, load_golden_cases


def _flatten_library(node: dict) -> tuple[list[str], list[str]]:
    node_titles = [node.get("title", "")]
    work_titles = [work.get("title", "") for work in node.get("works", [])]
    for child in node.get("children", []):
        child_nodes, child_works = _flatten_library(child)
        node_titles.extend(child_nodes)
        work_titles.extend(child_works)
    return node_titles, work_titles


def test_health_and_library_shape() -> None:
    assert_live_db_exists()
    client = live_client()

    health = client.get("/api/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["ok"] is True
    assert payload["counts"]["works"] > 0
    assert payload["counts"]["segments"] > 0
    assert payload["counts"]["sections"] > 0

    library = client.get("/api/library")
    assert library.status_code == 200
    tree = library.json()
    top_titles = [child["title"] for child in tree["children"]]
    assert top_titles[:2] == ["Halakhah", "Talmud"]

    golden = load_golden_cases()["library"]
    node_titles, work_titles = _flatten_library(tree)
    assert any(title in node_titles for title in golden["expected_top_level_any"])
    assert any(title in work_titles for title in golden["expected_work_any"])


def test_sample_refs_do_not_crash() -> None:
    assert_live_db_exists()
    client = live_client()
    for case in load_golden_cases()["refs"]:
        response = client.get("/api/ref", params={"ref": case["ref"]})
        assert response.status_code == 200, case
        segment = response.json()
        assert segment["ref"] == case["ref"]
        assert segment["text"]
