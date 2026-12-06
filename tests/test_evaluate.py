import polars as pl
import pytest

from pncp_price.evaluate import Scores, baseline_groups, evaluate, pairwise_scores

GOLD = {"a": "x", "b": "x", "c": "y", "d": "y"}


def test_partial_prediction():
    s = pairwise_scores({"a": "1", "b": "1", "c": "1", "d": "2"}, GOLD)
    assert s.precision == pytest.approx(1 / 3)
    assert s.recall == pytest.approx(1 / 2)


def test_identical():
    assert pairwise_scores(GOLD, GOLD) == Scores(1.0, 1.0, 1.0)


def test_all_singletons():
    s = pairwise_scores({k: k for k in GOLD}, GOLD)
    assert (s.precision, s.recall, s.f1) == (1.0, 0.0, 0.0)


def test_no_gold_pairs_recall_one():
    assert pairwise_scores({"a": "1", "b": "1"}, {"a": "x", "b": "y"}).recall == 1.0


def test_baseline_groups_exact_match_within_category():
    df = pl.DataFrame({
        "row_id": ["1", "2", "3", "4"],
        "category": ["copa", "copa", "copa", "limpeza"],
        "description": ["Açúcar  refinado", "acucar refinado", "Café", "Açúcar refinado"],
    })
    g = baseline_groups(df)
    assert g["1"] == g["2"] and g["1"] != g["3"] and g["1"] != g["4"]


def test_evaluate_uses_in_scope_rows_only():
    df = pl.DataFrame({
        "row_id": ["1", "2", "3"],
        "category": ["copa"] * 3,
        "in_scope": ["sim", "sim", "nao"],
        "description": ["a", "a", "a"],
        "gold_group": ["g", "g", "g"],
    })
    res = evaluate(df, {"base": baseline_groups})
    assert res["base"] == Scores(1.0, 1.0, 1.0)


def test_filter_scores_toy():
    from pncp_price.evaluate import filter_scores
    from pncp_price.normalize import load_categories

    df = pl.DataFrame({
        "row_id": ["1", "2", "3", "4"],
        "category": ["copa", "copa", "escritorio", "escritorio"],
        "in_scope": ["sim", "sim", "nao", "nao"],
        "description": ["Acucar refinado 1kg", "Cafe torrado 500g", "Caneta esferografica azul", "Marca texto amarelo"],
        "gold_group": ["a", "b", "", ""],
    })
    s = filter_scores(df, load_categories())
    assert s == {"out_of_scope_rejected": 0.5, "in_scope_kept": 1.0}


def test_pairwise_scores_rejects_mismatched_row_ids():
    with pytest.raises(ValueError, match="row_ids"):
        pairwise_scores({"a": "1"}, {"a": "x", "b": "x"})


def test_gate_needs_precision_and_recall_above_baseline():
    from pncp_price.evaluate import Scores, passes_gate

    base = Scores(1.0, 0.2, 0.33)
    assert passes_gate({"baseline": base, "pipeline": Scores(0.96, 0.8, 0.87)})
    assert not passes_gate({"baseline": base, "pipeline": Scores(0.94, 0.8, 0.86)})
    assert not passes_gate({"baseline": base, "pipeline": Scores(0.99, 0.2, 0.33)})

