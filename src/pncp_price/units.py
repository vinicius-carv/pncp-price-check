"""Turn a purchase row's price into a price per base unit (un | kg | l), or exclude it."""
import re
from dataclasses import dataclass

from pncp_price.normalize import _has, assign_category, norm_keyword, normalize_text

PACKS = ("caixa", "pacote", "fardo", "kit")
# unit word -> (dimension, multiplier to the base unit)
_MEASURES = {
    "unidade": ("un", 1), "unidades": ("un", 1), "unid": ("un", 1), "un": ("un", 1),
    "kg": ("kg", 1), "quilograma": ("kg", 1), "g": ("kg", 0.001), "grama": ("kg", 0.001),
    "l": ("l", 1), "litro": ("l", 1), "litros": ("l", 1), "ml": ("l", 0.001), "mililitro": ("l", 0.001),
}
_QTY = re.compile(r"(?<![\d.,])(\d+(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*(" + "|".join(sorted(_MEASURES, key=len, reverse=True)) + r")(?![a-z])")
_COM = re.compile(r"\bcom\s+(\d+(?:\.\d{3})+|\d+)(?![\d,.]*\d)")


@dataclass
class UnitParse:
    base_unit: str
    factor: float


def _num(s: str) -> float:
    if re.fullmatch(r"\d+(\.\d{3})+", s):  # "1.000" is a thousand in pt-BR
        return float(s.replace(".", ""))
    return float(s.replace(",", "."))


def _qty(text: str, base: str) -> float | None:
    """First 'N <measure>' or 'com N' in text whose dimension is the base unit, in base units."""
    for m in _QTY.finditer(text):
        dim, mult = _MEASURES[m.group(2)]
        if dim == base:
            return _num(m.group(1)) * mult
    if base == "un" and (m := _COM.search(text)):
        return _num(m.group(1))
    return None


def parse_unit(description: str, unit: str, item_type_base_unit: str, abbreviations: dict | None = None) -> UnitParse | None:
    base = item_type_base_unit
    d = normalize_text(description or "", abbreviations)
    u = normalize_text(unit or "", abbreviations)
    ok = lambda q: UnitParse(base, q) if q else None  # noqa: E731
    if q := _qty(u, base):  # explicit count in the unit string wins
        return UnitParse(base, q)
    if any(_has(u, p) for p in PACKS) or (u in ("unidade", "") and any(_has(d, p) for p in PACKS)):
        return ok(_qty(d, base))  # pack with no stated quantity: never guess
    for tok in u.split():
        if tok in _MEASURES and _MEASURES[tok][0] != "un":
            dim, mult = _MEASURES[tok]
            return UnitParse(base, mult) if dim == base else None
    if base == "un":
        return UnitParse("un", 1)
    return ok(_qty(d, base))


def match_item(description: str, category: str, categories: dict) -> dict | None:
    text = normalize_text(description or "", categories["abbreviations"])
    for item in categories[category]["items"]:
        has = lambda ks: any(_has(text, norm_keyword(k)) for k in ks)  # noqa: E731
        if has(item["keywords"]) and not has(item.get("exclude_keywords", [])):
            return item
    return None


def price_or_reason(row: dict, categories: dict) -> tuple[float | None, str | None]:
    desc = row.get("description") or ""
    cat = assign_category(desc, row.get("catmat"), categories)
    if cat is None:
        return None, "no_category"
    item = match_item(desc, cat, categories)
    if item is None:
        return None, "no_item"
    p = parse_unit(desc, row.get("unit") or "", item["base_unit"], categories["abbreviations"])
    if p is None:
        return None, "unit_unparsed"
    try:
        price = float(row.get("unit_price"))
    except (TypeError, ValueError):
        return None, "non_positive_price"
    if not price > 0:  # also catches NaN
        return None, "non_positive_price"
    base_price = price / p.factor
    lo, hi = item["price_bounds"]
    if not lo <= base_price <= hi:
        return None, "out_of_bounds"
    return base_price, None


def to_base_price(row: dict, categories: dict) -> float | None:
    return price_or_reason(row, categories)[0]


def exclusion_reason(row: dict, categories: dict) -> str | None:
    return price_or_reason(row, categories)[1]
