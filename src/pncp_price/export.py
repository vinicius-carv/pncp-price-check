"""Write the static site data: index.json, groups/<id>.json. Output is swapped in atomically."""
import ast
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path

import polars as pl

from pncp_price.stats import price_stats


def _dump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


_SUFFIX = {"capacity": {"copo descartavel": " ml", "pen drive": " GB"}, "concentration": {"alcool": "%", "desinfetante": "%"}}


_ACCENT = {w: a for w, a in (x.split(":") for x in (
    "media:média gas:gás ate:até retornavel:retornável multimidia:multimídia organico:orgânico peroxido:peróxido "
    "amonio:amônio benzalconio:benzalcônio carvao:carvão grao:grão soluvel:solúvel sensivel:sensível "
    "compativel:compatível hidroalcoolica:hidroalcoólica couche:couché moido:moído").split())}


def _accent(v: str) -> str:
    return re.sub(r"[a-z]+", lambda m: _ACCENT.get(m.group(), m.group()), v)


def display_name(title: str, item: str | None, key: str) -> str:
    """Item title + extracted attribute values, e.g. 'Caneta esferográfica · azul'. Key is group.py's blocking key repr."""
    try:
        attrs = ast.literal_eval(key)[2]
    except (ValueError, SyntaxError, IndexError, TypeError):
        attrs = ()
    parts = []
    for k, v in attrs:
        if v is None:
            continue
        v = _accent(str(v).replace("+", " + "))
        parts.append(v.upper() if k == "model" else v + _SUFFIX.get(k, {}).get(item, ""))
    return " · ".join([title, *parts])


def export_all(df: pl.DataFrame, out: Path, categories: dict) -> None:
    """df: one row per purchase row with group_key, canonical_name, category, item, uncertain, base_price
    (null = unit unparsed), uf, agency, purchase_date, description, pncp_url."""
    out = Path(out)
    (out / "groups").mkdir(parents=True, exist_ok=True)
    items = {(c, i["name"]): i for c, v in categories.items() if isinstance(v, dict) and "items" in v
             for i in v["items"]}
    index = []
    for key, g in df.group_by("group_key", maintain_order=True):
        gid = hashlib.sha1(key[0].encode("utf-8")).hexdigest()[:10]
        priced = g.filter(pl.col("base_price").is_not_null())
        if priced.is_empty():
            continue
        first = g.row(0, named=True)
        names = Counter(g["canonical_name"].to_list())
        name = names.most_common(1)[0][0]
        meta = items.get((first["category"], first["item"]), {})
        dname = display_name(meta.get("title", meta.get("name", first["item"] or name)), first["item"], key[0])
        prices = priced["base_price"].to_list()
        st = price_stats(prices)
        rows = [{"price": r["base_price"], "uf": r["uf"], "agency": r["agency"], "date": str(r["purchase_date"]),
                 "description": r["description"], "pncp_url": r["pncp_url"]} for r in priced.iter_rows(named=True)]
        _dump(out / "groups" / f"{gid}.json", {
            "id": gid, "name": name, "display_name": dname, "item": first["item"], "category": first["category"],
            "base_unit": meta.get("base_unit"), "unit_label": meta.get("unit_label"), "uncertain": bool(first["uncertain"]),
            "rows": rows, "excluded_unparsed": g.height - priced.height})
        index.append({"id": gid, "name": name, "display_name": dname, "synonyms": [n for n in names if n != name][:5],
                      "category": first["category"], "median": st.median if st else None,
                      "n": st.n if st else len(prices), "uncertain": bool(first["uncertain"])})
    _dump(out / "index.json", index)


def swap_in(build, out: Path) -> None:
    """Run build(tmp_dir) then replace out with it; any exception leaves out untouched."""
    out = Path(out)
    new, bak = out.with_name(out.name + ".new"), out.with_name(out.name + ".bak")
    for p in (new, bak):
        shutil.rmtree(p, ignore_errors=True)
    try:
        new.mkdir(parents=True)
        build(new)
    except BaseException:
        shutil.rmtree(new, ignore_errors=True)
        raise
    if out.exists():
        out.rename(bak)
    try:
        new.rename(out)
    except BaseException:
        if bak.exists():
            bak.rename(out)  # restore previous data before re-raising
        raise
    shutil.rmtree(bak, ignore_errors=True)
