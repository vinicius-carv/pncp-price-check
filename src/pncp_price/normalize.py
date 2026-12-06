"""Text normalisation and keyword-based category assignment (config in categories.toml)."""
import re
import tomllib
import unicodedata
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "categories.toml"


def load_categories(path: Path = DEFAULT_PATH) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def _fix_mojibake(s: str) -> str:
    if "Ã" not in s and "Â" not in s:
        return s
    try:
        return s.encode("cp1252").decode("utf-8")
    except UnicodeError:
        try:
            return s.encode("latin-1").decode("utf-8")
        except UnicodeError:
            return s


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize_text(s: str, abbreviations: dict | None = None) -> str:
    if abbreviations is None:
        abbreviations = load_categories().get("abbreviations", {})
    s = _strip_accents(_fix_mojibake(s)).lower()
    s = re.sub(r"(\d)([a-z])", r"\1 \2", s)  # split glued units: 5lt -> 5 lt
    if abbreviations:
        keys = sorted(abbreviations, key=len, reverse=True)
        pat = r"(?<![a-z0-9])(" + "|".join(re.escape(k) for k in keys) + r")(?![a-z])"
        s = re.sub(pat, lambda m: f" {abbreviations[m.group(1)]} ", s)
    s = re.sub(r"[^a-z0-9.,\s]", " ", s)
    s = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", s)  # keep only decimal separators between digits
    return " ".join(s.split())


def _has(text: str, phrase: str) -> bool:
    # whole words/phrase, tolerating a plural "s"
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}s?(?![a-z0-9])", text) is not None


def assign_category(description: str, catmat: str | int | None, categories: dict) -> str | None:
    text = normalize_text(description, categories.get("abbreviations", {}))
    cats = {k: v for k, v in categories.items() if isinstance(v, dict) and k != "abbreviations"}
    code = None if catmat is None else str(catmat)
    def excluded(cfg):
        return any(_has(text, normalize_text(k, {})) for k in cfg.get("exclude_keywords", []))

    if code:
        for name, cfg in cats.items():
            if not excluded(cfg) and any(code.startswith(p) for p in cfg.get("catmat_prefixes", [])):
                return name
    for name, cfg in cats.items():
        if not excluded(cfg) and any(_has(text, normalize_text(k, {})) for k in cfg.get("keywords", [])):
            return name
    return None
