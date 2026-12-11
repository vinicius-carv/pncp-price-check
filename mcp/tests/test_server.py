import json
from pathlib import Path

import pytest

from pncp_price_mcp.server import price_stats, search

CASES = json.loads((Path(__file__).parents[2] / "tests/fixtures/stats_cases.json").read_text())


@pytest.mark.parametrize("case", CASES)
def test_stats_match_site_fixture(case):
    s = price_stats(case["prices"])
    exp = case["expected"]
    if exp is None:
        assert s is None
        return
    for k in ("median", "p25", "p75"):
        assert abs(s[k] - exp[k]) < 1e-9
    assert s["n"] == exp["n"] and s["outliers"] == exp["outliers"]


def test_rejects_non_positive():
    with pytest.raises(ValueError):
        price_stats([1, 0, 3])


IDX = [
    {"id": "a", "name": "cafe torrado moido", "display_name": "Café torrado", "synonyms": [], "n": 5},
    {"id": "b", "name": "caneta esferografica azul", "display_name": "caneta esferográfica azul", "synonyms": [], "n": 9},
    {"id": "c", "name": "caneta marca texto", "display_name": "Caneta marca-texto", "synonyms": [], "n": 20},
]


def test_search_like_site():
    assert search("café", IDX)[0]["id"] == "a"
    assert [e["id"] for e in search("CANETA", IDX)] == ["c", "b"]
    assert [e["id"] for e in search("caneta azul", IDX)] == ["b"]
    assert search("xyz", IDX) == []
