import json
from pathlib import Path

import pytest

from pncp_price.stats import Stats, price_stats

CASES = json.loads((Path(__file__).parent / "fixtures" / "stats_cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=[str(c["prices"]) for c in CASES])
def test_price_stats_matches_fixture(case):
    got = price_stats(case["prices"])
    exp = case["expected"]
    if exp is None:
        assert got is None
        return
    assert isinstance(got, Stats)
    assert got.n == exp["n"]
    assert got.outliers == exp["outliers"]
    for k in ("median", "p25", "p75"):
        assert getattr(got, k) == pytest.approx(exp[k], rel=1e-12)


def test_fixture_has_the_required_cases():
    by_prices = {tuple(c["prices"]): c["expected"] for c in CASES}
    assert by_prices[(10, 11, 12, 13, 100)] == {"median": 11.5, "p25": 10.75, "p75": 12.25, "n": 4, "outliers": [4]}
    assert by_prices[(5, 5, 5, 5)]["outliers"] == [] and by_prices[(5, 5, 5, 5)]["median"] == 5
    assert by_prices[(1, 2)] is None


def test_none_when_fewer_than_three_remain():
    assert price_stats([]) is None
    assert price_stats([3.0, 3.1]) is None


def test_rejects_non_positive_prices():
    with pytest.raises(ValueError):
        price_stats([1.0, 0.0, 2.0])
    with pytest.raises(ValueError):
        price_stats([1.0, -5.0, 2.0])
