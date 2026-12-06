"""Group purchase rows that describe the same item by rule-based blocking.

Group key = category + matched item + price-moving attributes (see eval/guidelines.md). An embedding merge
inside each block was tried and measured no gain (docs/experiments.md), so it was removed.
"""
import re
import unicodedata
from collections import Counter

import polars as pl

from pncp_price.normalize import _fix_mojibake, _has, load_categories, normalize_text
from pncp_price.units import match_item

_INK = re.compile(r"\b(caneta|toner|cartucho|tinta|marca texto|marcador|pincel)\b")
_TONER = re.compile(r"\b(toner|cartucho)\b")
_COLOURS = {"azul": "azul", "preta": "preto", "preto": "preto", "vermelha": "vermelho", "vermelho": "vermelho",
            "verde": "verde", "amarela": "amarelo", "amarelo": "amarelo", "magenta": "magenta",
            "ciano": "ciano", "cyan": "ciano", "rosa": "rosa", "laranja": "laranja", "roxa": "roxo", "roxo": "roxo"}
# Price-moving type words per item, from eval/guidelines.md ("variant"); each one present goes into the key.
_VARIANTS = {
    "acucar": ["refinado", "cristal", "mascavo", "organico", "demerara"],
    "cafe": ["soluvel", "em grao", "moido", "in natura", "gourmet", "superior"],
    "agua mineral": ["com gas", "sem gas", "retornavel"],
    "alcool": ["gel"],
    "desinfetante": ["peroxido", "amonio", "alquilamina", "benzalconio", "biguanida", "hidroalcoolica", "concentrada"],
    "detergente liquido": ["alcalino", "enzimatico"],
    "mouse": ["bluetooth", "esfera", "vertical", "sem fio", "com fio", "usb"],
    "teclado": ["multimidia", "ampliado", "braille", "sem fio", "com fio"],
    "headset": ["rj9", "p3", "usb", "monoauricular", "surround"],
    "monitor": ["sensivel ao toque", "ultrawide", "qled"],
    "fita adesiva": ["crepe", "dupla face"],
    "papel sulfite a4": ["couche"],
    "grampeador": ["alicate", "profissional"],
    "lapis": ["carvao", "jumbo", "com borracha"],
}
_MODEL = re.compile(r"(?<![a-z0-9])(?=[a-z0-9-]*\d)(?:[a-z]{1,4}-?)?\d[a-z0-9]{1,8}(?![a-z0-9])")


def _cartridge_code(raw: str) -> str | None:
    """First cartridge code after toner/cartucho/refil; later codes are usually compatible printers."""
    start = re.search(r"(?:toner|cartucho|refil)", raw)
    for m in _MODEL.findall(raw[start.start():] if start else raw):
        if not m.isdigit() or len(m) >= 5:
            return m
    return None


def _plain(s: str) -> str:
    """Lowercase, no accents, punctuation kept (normalize_text drops % and splits '85a')."""
    s = unicodedata.normalize("NFKD", _fix_mojibake(s or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _nums(pattern: str, text: str) -> str | None:
    hits = [g for m in re.findall(pattern, text) for g in ((m,) if isinstance(m, str) else m) if g]
    found = sorted({h.replace(",", ".") for h in hits})
    return "+".join(found) or None


def attributes(description: str, item: dict | None = None, abbreviations: dict | None = None) -> dict[str, str | None]:
    """Price-moving attributes. Item-specific rules apply only to their item (or to every row if item is None)."""
    raw = _plain(description)
    text = normalize_text(description or "", abbreviations)
    name = item["name"] if item else None
    on = lambda *names: name is None or name in names  # noqa: E731
    a: dict[str, str | None] = {}
    ink = _INK.search(text) is not None
    if ink:
        a["colour"] = "+".join(sorted({c for w, c in _COLOURS.items() if _has(text, w)})) or None
        a["kind"] = next((k for k in ("original", "compativel", "remanufaturado") if _has(text, k)), None)
        a["model"] = _cartridge_code(raw) if _TONER.search(text) else None
        m = re.search(r"(?:escrita|ponta|traco)\s+(extra fina|fina|media|grossa)", text)
        a["tip"] = m.group(1) if m else None
    words = _VARIANTS.get(name, []) if name else sorted({w for ws in _VARIANTS.values() for w in ws})
    if words:
        a["variant"] = "+".join(w for w in words if _has(text, w)) or None
    if on("copo descartavel", "pen drive", "grampeador", "saco de lixo"):  # content measure; for kg/l items it is pack size
        cap = re.search(r"capacidade(?: memoria)?\s+(?:minima\s+)?(?:ate\s+)?(\d+)", text)
        unit = re.search(r"(\d+(?:[.,]\d+)?)\s*(ml|gb|tb)\b", text)
        a["capacity"] = cap.group(1) if cap else (unit.group(1) if unit else None)
        if name == "grampeador" and a["capacity"]:  # sheet-capacity tiers from the guidelines
            n = int(a["capacity"])
            a["capacity"] = "ate25fl" if n <= 25 else "ate50fl" if n <= 50 else "mais50fl"
    if on("alcool", "desinfetante"):
        inpm = re.findall(r"(\d+(?:,\d+)?)\s*(?:%\s*)?(?:p/p\s*)?(?:°|o)?\s*inpm", raw)
        pct = re.findall(r"(\d+(?:,\d+)?)\s*%", raw)
        a["concentration"] = (inpm or pct or [None])[0]
    if on("papel sulfite a4"):
        a["gramature"] = _nums(r"gramatura\s+(\d+)|(\d+)\s*g\b", text)
    if on("papel higienico"):
        m = re.search(r"folhas?\s+(simples|dupla|tripla)", text)
        a["ply"] = m.group(1) if m else None
        a["length"] = _nums(r"comprimento\s+(\d+)", text)
    if on("fita adesiva"):
        a["size"] = _nums(r"(?:largura|comprimento)\s+(\d+)", text)
    if on("monitor", "webcam"):
        m = re.search(r"tamanho tela\s+((?:ate\s+)?\d+(?:\s+a\s+\d+)?)", text)
        a["screen"] = m.group(1) if m else None
        a["resolution"] = next((r for r, p in (("4k", r"\b4\s*k\b|uhd"), ("fullhd", r"full hd|1080"), ("hd", r"\bhd\b|720"))
                                if re.search(p, text)), None)
    if on("lapis"):
        m = re.search(r"dureza carga\s+(\w+)|\b(hb|2b|[2-9]b)\b", text)
        a["hardness"] = (m.group(1) or m.group(2)) if m else None
    return a


def group_items(df: pl.DataFrame) -> pl.DataFrame:
    """Add item (if absent), group_id, canonical_name, uncertain. Needs row_id, description, category.

    uncertain: the row's item has attribute rules (colour, capacity, size, ...), none extracted a value and no
    variant keyword was found, so the row may belong with a more specific group. A missing variant keyword alone
    means the default variant; a found one (e.g. "profissional" stapler) has its own spec.
    """
    cats = load_categories()
    abbr = cats.get("abbreviations", {})
    rows = df.to_dicts()
    norm = [normalize_text(r["description"] or "", abbr) for r in rows]
    keys, uncertain = [], []
    for r in rows:
        item = match_item(r["description"], r["category"], cats) if r.get("category") in cats else None
        if "item" not in r:
            r["item"] = item["name"] if item else None
        attrs = attributes(r["description"], item, abbr)
        keys.append((r["category"], r["item"], tuple(sorted(attrs.items()))))
        required = [v for k, v in attrs.items() if k != "variant"]
        uncertain.append(bool(required) and all(v is None for v in required) and not attrs.get("variant"))
    ids = {k: f"g{i}" for i, k in enumerate(dict.fromkeys(keys))}
    group_id = [ids[k] for k in keys]

    counts: dict[str, Counter] = {}
    for n, g in zip(norm, group_id):  # one pass; per-group scans were O(rows x groups)
        counts.setdefault(g, Counter())[n] += 1
    canon = {g: min(names, key=lambda n: (-names[n], len(n))) for g, names in counts.items()}
    return df.with_columns(
        pl.Series("item", [r["item"] for r in rows], dtype=pl.Utf8),
        pl.Series("group_id", group_id, dtype=pl.Utf8),
        pl.Series("group_key", [repr(k) for k in keys], dtype=pl.Utf8),  # stable across runs, unlike group_id
        pl.Series("canonical_name", [canon[g] for g in group_id], dtype=pl.Utf8),
        pl.Series("uncertain", uncertain, dtype=pl.Boolean),
    )
