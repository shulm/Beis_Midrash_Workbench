from __future__ import annotations

import pytest

from tests.qa_helpers import assert_live_db_exists, live_client, load_golden_cases


@pytest.mark.parametrize("case", load_golden_cases()["search"], ids=lambda case: case["name"])
def test_golden_search_queries_return_results(case: dict) -> None:
    assert_live_db_exists()
    response = live_client().get("/api/search", params={"q": case["query"], "limit": case["limit"]})
    assert response.status_code == 200
    results = response.json()
    assert isinstance(results, list)
    assert len(results) >= case["min_results"]
    for result in results:
        assert result["ref"]
        assert result["text"]
        assert result["work_title"]
