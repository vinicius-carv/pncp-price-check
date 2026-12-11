"""MCP server over the public static JSON published by https://pncp.vinicius-carv.com.br.

The site has no database or API: it serves data/meta.json, data/index.json and
data/groups/<id>.json. This server fetches the same files and applies the same
search and price statistics as the site (site/search.js, site/stats.js).
"""
import math
import os
import re
import unicodedata

import httpx
from mcp.server.mcpserver import MCPServer

BASE_URL = os.environ.get("PNCP_PRICE_BASE_URL", "https://pncp.vinicius-carv.com.br").rstrip("/")
SITE = "https://pncp.vinicius-carv.com.br"
ID_RE = re.compile(r"^[0-9a-f]{10}$")

mcp = MCPServer("pncp-price-check", website_url=SITE)
_client = httpx.Client(timeout=30, headers={"User-Agent": "pncp-price-mcp"})
_index: list[dict] | None = None


def _get(path: str):
    r = _client.get(f"{BASE_URL}/{path}")
    r.raise_for_status()
    return r.json()


def norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()


def search(query: str, index: list[dict]) -> list[dict]:
    """Mirror of site/search.js: every word must appear; rank by number of purchases."""
    words = norm(query).split()
    if not words:
        return []
    hits = [e for e in index
            if all(w in norm(" ".join([e["display_name"], e["name"], *(e.get("synonyms") or [])])) for w in words)]
    return sorted(hits, key=lambda e: -e["n"])


def _quantile(s: list[float], q: float) -> float:
    h = (len(s) - 1) * q
    lo = math.floor(h)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (h - lo) * (s[hi] - s[lo])


def price_stats(prices: list[float]) -> dict | None:
    """Mirror of site/stats.js: Tukey fences on log prices, linear (type 7) quantiles."""
    if any(not (p > 0) for p in prices):
        raise ValueError("prices must be positive")
    if len(prices) < 3:
        return None
    lg = [math.log(p) for p in prices]
    s = sorted(lg)
    q1, q3 = _quantile(s, 0.25), _quantile(s, 0.75)
    fence = 1.5 * (q3 - q1)
    keep = [q1 - fence <= v <= q3 + fence for v in lg]
    kept = sorted(p for p, k in zip(prices, keep) if k)
    if len(kept) < 3:
        return None
    return {"median": _quantile(kept, 0.5), "p25": _quantile(kept, 0.25), "p75": _quantile(kept, 0.75),
            "n": len(kept), "outliers": [i for i, k in enumerate(keep) if not k]}


def _summary(rows: list[dict]) -> dict:
    s = price_stats([r["price"] for r in rows])
    if not s:
        return {"insufficient_data": True, "n_purchases": len(rows), "note": "minimum of 3 purchases after outlier removal"}
    out = set(s.pop("outliers"))
    used = [r for i, r in enumerate(rows) if i not in out]
    dates = sorted(r["date"] for r in used)
    return {**s, "date_from": dates[0], "date_to": dates[-1], "n_outliers": len(out),
            "used": used, "outliers": [r for i, r in enumerate(rows) if i in out]}


@mcp.tool()
def search_items(query: str, limit: int = 20) -> list[dict]:
    """Search item groups (common goods: office, cleaning, IT peripherals) by words in Portuguese,
    accent- and case-insensitive, e.g. "caneta azul", "papel a4", "cafe". Returns id, name,
    national median price (BRL per base unit) and number of purchases, most purchases first."""
    global _index
    if _index is None:
        _index = _get("data/index.json")
    return [{"id": e["id"], "display_name": e["display_name"], "category": e["category"],
             "median_brl": e["median"], "n_purchases": e["n"], "uncertain_grouping": e["uncertain"],
             "url": f"{SITE}/item.html?id={e['id']}"}
            for e in search(query, _index)[:max(1, min(limit, 100))]]


@mcp.tool()
def get_item_prices(item_id: str, uf: str | None = None, include_purchases: bool = True) -> dict:
    """Reference price for one item group (id from search_items): median, P25-P75 range and the
    source purchases (date, UF, agency, description, price, PNCP link), newest first. Pass a
    two-letter state (uf, e.g. "SP") to also get that state's range. Prices are BRL per base unit."""
    if not ID_RE.match(item_id):
        raise ValueError("item_id must be the 10-character id returned by search_items")
    g = _get(f"data/groups/{item_id}.json")
    rows = sorted(g["rows"], key=lambda r: r["date"], reverse=True)
    res = {"id": g["id"], "display_name": g["display_name"], "category": g["category"],
           "unit": g.get("unit_label") or {"un": "unidade", "kg": "kg", "l": "litro"}.get(g["base_unit"], "unidade"),
           "uncertain_grouping": g["uncertain"], "url": f"{SITE}/item.html?id={item_id}",
           "ufs_available": sorted({r["uf"] for r in rows if r.get("uf")}),
           "brasil": _summary(rows)}
    if uf:
        uf = uf.upper()
        res["uf"] = {"uf": uf, **_summary([r for r in rows if r.get("uf") == uf])}
    if not include_purchases:
        for k in ("brasil", "uf"):
            if k in res:
                res[k].pop("used", None)
                res[k].pop("outliers", None)
    return res


@mcp.tool()
def get_dataset_info() -> dict:
    """When the data was generated, the purchase-date window it covers, and row counts."""
    return {**_get("data/meta.json"), "methodology": f"{SITE}/como-calculamos.html"}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
