import pytest

from pncp_price.normalize import assign_category, load_categories, normalize_text


@pytest.fixture(scope="module")
def cats():
    return load_categories()


def test_normalize_abbreviations():
    assert normalize_text("CANETA ESF. Azul, cx c/50") == "caneta esferografica azul caixa com 50"


def test_normalize_accents_whitespace():
    assert normalize_text("Café   torrado") == "cafe torrado"


def test_normalize_mojibake_and_decimals():
    assert normalize_text("AÃ§Ãºcar refinado 1,5 kg") == "acucar refinado 1,5 kg"


def test_abbreviation_is_token_aware():
    assert normalize_text("excx caixa") == "excx caixa"


def test_categories_shape(cats):
    for name in ("escritorio", "limpeza", "perifericos_ti", "copa"):
        c = cats[name]
        assert {"keywords", "exclude_keywords", "catmat_prefixes", "items"} <= c.keys()
        assert 3 <= len(c["items"]) <= 6
        for it in c["items"]:
            assert it["base_unit"] in ("un", "kg", "l")
            lo, hi = it["price_bounds"]
            assert 0 < lo < hi


@pytest.mark.parametrize("desc,expected", [
    ("caneta esferografica azul", "escritorio"),
    ("CANETAS ESF. preta cx c/50", "escritorio"),
    ("servico de limpeza predial", None),
    ("Manutenção de mouse", None),
    ("Detergente líquido 500 ml", "limpeza"),
    ("Água sanitária 1 L", "limpeza"),
    ("Água mineral garrafão 20 L", "copa"),
    ("Café torrado e moído 500 g", "copa"),
    ("Mouse óptico USB", "perifericos_ti"),
    ("Parafuso cabeça chata", None),
])
def test_assign_category(cats, desc, expected):
    assert assign_category(desc, None, cats) == expected


def test_catmat_prefix_wins(cats):
    cats = {**cats, "copa": {**cats["copa"], "catmat_prefixes": ["4156"]}}
    assert assign_category("caneta azul", "415653", cats) == "copa"
    assert assign_category("caneta azul", 415653, cats) == "copa"


def test_exclusions_are_per_category(cats):
    assert assign_category("Papel sulfite A4 para impressão 75g", None, cats) == "escritorio"


@pytest.mark.parametrize("raw,expected", [
    ("Detergente 5LT", "detergente 5 litro"),
    ("caneta c/10un", "caneta com 10 unidade"),
    ("cafe 500gr", "cafe 500 g"),
    ("FL 10", "fl 10"),
])
def test_glued_units(raw, expected):
    assert normalize_text(raw) == expected
