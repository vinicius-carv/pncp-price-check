"""python -m pncp_price.pipeline --since YYYY-MM-DD [--until YYYY-MM-DD] --out site/data [--cache data/cache] [--refresh-days N]"""
import argparse
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import polars as pl

from pncp_price.export import export_all, swap_in
from pncp_price.group import group_items
from pncp_price.ingest import fetch_results
from pncp_price.normalize import assign_category, load_categories
from pncp_price.units import price_or_reason


def run(since: date, until: date, out: Path, cache: Path, fetch=fetch_results, refresh_days: int = 0) -> dict:
    cats = load_categories()

    def build(tmp: Path) -> None:
        raw = fetch(since - timedelta(days=60), until, cache, refresh_days=refresh_days)  # recon: pull by inclusion date, then cut by result date
        df = raw.filter(pl.col("purchase_date").is_between(since, until))
        rows = df.to_dicts()
        priced = [price_or_reason(r, cats) for r in rows]  # one pass: price and reason share the category/item work
        reasons = [why for _, why in priced]
        keep = [i for i, why in enumerate(reasons) if why in (None, "unit_unparsed")]
        df = df.with_columns(
            pl.Series("category", [assign_category(r["description"] or "", r["catmat"], cats) for r in rows], dtype=pl.Utf8),
            pl.Series("base_price", [price for price, _ in priced], dtype=pl.Float64),
        )[keep]
        if not df.is_empty():
            df = group_items(df)
            export_all(df, tmp, cats)
        else:
            export_all(pl.DataFrame(schema={"group_key": pl.Utf8, "base_price": pl.Float64}), tmp, cats)
        meta.update(generated_at=datetime.now(timezone.utc).isoformat(), window={"since": since.isoformat(), "until": until.isoformat()},
                    rows_pulled=raw.height, rows_kept=len(rows), rows_priced=sum(why is None for why in reasons),
                    excluded_by_reason=dict(Counter(w for w in reasons if w)))
        (tmp / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    meta: dict = {}
    swap_in(build, out)
    return meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=date.fromisoformat, required=True)
    ap.add_argument("--until", type=date.fromisoformat, default=date.today())
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cache", type=Path, default=Path("data/cache"))
    ap.add_argument("--refresh-days", type=int, default=0, help="re-fetch cached pages for the last N days")
    a = ap.parse_args()
    print(json.dumps(run(a.since, a.until, a.out, a.cache, refresh_days=a.refresh_days), indent=1))


if __name__ == "__main__":
    main()
