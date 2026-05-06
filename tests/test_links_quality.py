from __future__ import annotations

import pytest

from tests.qa_helpers import assert_live_db_exists, live_client, load_golden_cases


@pytest.mark.parametrize("case", load_golden_cases()["links"], ids=lambda case: case["name"])
def test_links_endpoint_returns_valid_json(case: dict) -> None:
    assert_live_db_exists()
    response = live_client().get("/api/links", params={"ref": case["ref"], "limit": 20})
    assert response.status_code == 200
    payload = response.json()
    assert payload["ref"] == case["ref"]
    assert isinstance(payload["count"], int)
    assert isinstance(payload["links"], list)
    assert payload["count"] >= case["min_links"]

    for link in payload["links"]:
        assert link["source_ref"]
        assert link["target_ref"]
        assert link["other_ref"]
        assert link["status"] in {
            "sefaria_original",
            "structural",
            "citation_candidate",
            "ai_candidate",
            "approved",
            "rejected",
        }
        assert "raw" in link
