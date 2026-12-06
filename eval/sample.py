"""Stratified, near-duplicate-biased sample of kept rows for labelling. Rerunnable: seed 42 -> same sample.

Usage: uv run python eval/sample.py   (pulls via the cache in data/cache/, writes eval/sample.csv)
"""
import csv
import math
import random
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from pncp_price.ingest import fetch_results
from pncp_price.normalize import assign_category, load_categories, normalize_text
from pncp_price.units import exclusion_reason, match_item

ROOT = Path(__file__).resolve().parents[1]
END = date(2026, 11, 30)
START = END - timedelta(days=29)  # 30 inclusion days
PER_CAT, SEED, NEIGHBOURS = 75, 42, 2


def tokens(text):
    return frozenset(text.split())


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def pick(rows, k, rng):
    """Anchors at random, then each anchor's nearest neighbours: yields near-duplicate clusters."""
    chosen, left = [], list(rows)
    while left and len(chosen) < k:
        a = left.pop(rng.randrange(len(left)))
        chosen.append(a)
        near = sorted(left, key=lambda r: -jaccard(a["tok"], r["tok"]))
        for r in near[:NEIGHBOURS]:
            if len(chosen) < k:
                chosen.append(r)
                left.remove(r)
    return chosen


def main():
    cats = load_categories()
    df = fetch_results(START, END, ROOT / "data" / "cache")
    reasons, kept = Counter(), []
    for row in df.iter_rows(named=True):
        r = exclusion_reason(row, cats)
        reasons[r or "kept"] += 1
        if r is None:
            cat = assign_category(row["description"], row["catmat"], cats)
            norm = normalize_text(row["description"], cats["abbreviations"])
            kept.append({"row_id": row["row_id"], "category": cat, "description": row["description"],
                         "item": match_item(row["description"], cat, cats)["name"], "norm": norm, "tok": tokens(norm)})
    print(f"pulled={df.height} {dict(reasons)}")
    rng = random.Random(SEED)
    out = []
    for cat in [c for c, v in cats.items() if isinstance(v, dict) and "items" in v]:
        by_item = {}
        seen = set()
        for r in sorted((r for r in kept if r["category"] == cat), key=lambda r: r["row_id"]):
            if r["norm"] not in seen:  # exact duplicates carry no information
                seen.add(r["norm"])
                by_item.setdefault(r["item"], []).append(r)
        quota = {i: 0 for i in by_item}
        while sum(quota.values()) < PER_CAT and any(quota[i] < len(by_item[i]) for i in quota):
            for i in sorted(quota):  # round-robin so every item type appears
                if quota[i] < len(by_item[i]) and sum(quota.values()) < PER_CAT:
                    quota[i] += 1
        for i in sorted(by_item):
            out += pick(by_item[i], quota[i], rng)
        print(cat, {i: f"{quota[i]}/{len(by_item[i])}" for i in sorted(by_item)})
    out.sort(key=lambda r: (r["category"], r["item"], r["row_id"]))
    with open(ROOT / "eval" / "sample.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_id", "category", "item", "description"])
        w.writerows([r["row_id"], r["category"], r["item"], r["description"]] for r in out)
    print("rows", len(out), dict(Counter(r["category"] for r in out)))


if __name__ == "__main__":
    sys.exit(main())
