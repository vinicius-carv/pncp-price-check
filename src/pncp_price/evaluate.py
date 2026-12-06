"""Pairwise grouping eval against the frozen, owner-reviewed eval/labels.csv. Offline only."""
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import polars as pl

from pncp_price.group import group_items
from pncp_price.normalize import assign_category, load_categories, normalize_text
from pncp_price.units import match_item

LABELS_PATH = Path(__file__).resolve().parents[2] / "eval" / "labels.csv"


@dataclass(frozen=True)
class Scores:
    precision: float
    recall: float
    f1: float


def _pairs(groups: dict[str, str]) -> set[frozenset]:
    by_group = defaultdict(list)
    for rid, g in groups.items():
        by_group[g].append(rid)
    return {frozenset(p) for ids in by_group.values() for p in combinations(ids, 2)}


def pairwise_scores(pred: dict[str, str], gold: dict[str, str]) -> Scores:
    if pred.keys() != gold.keys():
        raise ValueError(f"predictor row_ids differ from gold row_ids ({len(pred)} vs {len(gold)})")
    pp, gp = _pairs(pred), _pairs(gold)
    tp = len(pp & gp)
    precision = tp / len(pp) if pp else 1.0
    recall = tp / len(gp) if gp else 1.0
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return Scores(precision, recall, f1)


def baseline_groups(df: pl.DataFrame) -> dict[str, str]:
    abbr = load_categories().get("abbreviations", {})
    return {
        r["row_id"]: f"{r['category']}|{normalize_text(r['description'], abbr)}"
        for r in df.iter_rows(named=True)
    }


def pipeline_groups(df: pl.DataFrame) -> dict[str, str]:
    out = group_items(df)
    return dict(zip(out["row_id"], out["group_id"]))


def passes_gate(scores: dict[str, Scores]) -> bool:
    p, b = scores["pipeline"], scores["baseline"]
    return p.precision >= 0.95 and p.recall > b.recall


def evaluate(labels: pl.DataFrame, predictors: dict[str, Callable[[pl.DataFrame], dict[str, str]]]) -> dict[str, Scores]:
    """Score each predictor on in-scope rows; pairs span the whole in-scope set."""
    df = labels.filter(pl.col("in_scope") == "sim")
    gold = dict(zip(df["row_id"], df["gold_group"]))
    return {name: pairwise_scores(fn(df), gold) for name, fn in predictors.items()}


def filter_scores(labels: pl.DataFrame, categories: dict) -> dict[str, float]:
    """Share of out-of-scope rows rejected and in-scope rows kept by assign_category + match_item."""
    def kept(r) -> bool:
        cat = assign_category(r["description"], None, categories)
        return cat is not None and cat == r["category"] and match_item(r["description"], cat, categories) is not None

    flags = [(r["in_scope"], kept(r)) for r in labels.iter_rows(named=True)]
    nao = [k for s, k in flags if s == "nao"]
    sim = [k for s, k in flags if s == "sim"]
    return {
        "out_of_scope_rejected": nao.count(False) / len(nao) if nao else 1.0,
        "in_scope_kept": sim.count(True) / len(sim) if sim else 1.0,
    }


def main() -> int:
    labels = pl.read_csv(LABELS_PATH, schema_overrides={"row_id": pl.Utf8})
    n_in = labels.filter(pl.col("in_scope") == "sim").height
    print(f"filter precision: {n_in / labels.height:.3f} ({n_in}/{labels.height} labelled rows in scope)")
    fs = filter_scores(labels, load_categories())
    print(f"filtro: fora de escopo rejeitados {fs['out_of_scope_rejected']:.3f}")
    print(f"filtro: em escopo mantidos {fs['in_scope_kept']:.3f}")
    print(f"{'grouper':<10} {'precision':>9} {'recall':>7} {'f1':>6}")
    scores = evaluate(labels, {"baseline": baseline_groups, "pipeline": pipeline_groups})
    for name, s in scores.items():
        print(f"{name:<10} {s.precision:>9.3f} {s.recall:>7.3f} {s.f1:>6.3f}")
    if not passes_gate(scores):
        print("GATE FAILED: pipeline precision must be >= 0.95 and recall above baseline")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
