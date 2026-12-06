"""Robust price summary: Tukey fences (1.5 x IQR) on log prices, numpy linear (type 7) quantiles."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Stats:
    median: float
    p25: float
    p75: float
    n: int
    outliers: list[int]  # indexes into the input list


def price_stats(prices: list[float]) -> Stats | None:
    p = np.asarray(prices, dtype=float)
    if (p <= 0).any() or np.isnan(p).any():
        raise ValueError("prices must be positive")
    if len(p) < 3:
        return None
    lg = np.log(p)
    q1, q3 = np.quantile(lg, [0.25, 0.75])
    fence = 1.5 * (q3 - q1)
    keep = (lg >= q1 - fence) & (lg <= q3 + fence)
    kept = p[keep]
    if len(kept) < 3:
        return None
    p25, median, p75 = np.quantile(kept, [0.25, 0.5, 0.75])
    return Stats(float(median), float(p25), float(p75), int(len(kept)), np.flatnonzero(~keep).tolist())
