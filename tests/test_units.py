import pytest

from pncp_price.normalize import load_categories
from pncp_price.units import UnitParse, exclusion_reason, parse_unit, to_base_price


@pytest.fixture(scope="module")
def cats():
    return load_categories()


def test_pack_from_description():
    assert parse_unit("caneta azul caixa com 50", "CX", "un") == UnitParse("un", 50)


def test_grams_to_kg():
    assert parse_unit("cafe torrado moido pacote 500g", "PCT", "kg") == UnitParse("kg", 0.5)


def test_litres_from_description():
    assert parse_unit("agua mineral 20 litros", "UN", "l") == UnitParse("l", 20)


def test_plain_unit():
    assert parse_unit("caneta azul", "UN", "un") == UnitParse("un", 1)


def test_pack_without_quantity_is_none():
    assert parse_unit("kit diverso", "KIT", "un") is None


def test_unit_string_count_wins_and_decimal_comma():
    assert parse_unit("parafuso caixa com 50", "Caixa 100,00 UN", "un") == UnitParse("un", 100)
    assert parse_unit("pomada", "Bisnaga 30,00 G", "kg") == UnitParse("kg", 0.03)


def test_measure_unit_words():
    assert parse_unit("acucar", "Quilograma", "kg") == UnitParse("kg", 1)
    assert parse_unit("acucar", "Grama", "kg") == UnitParse("kg", 0.001)
    assert parse_unit("caneta", "Quilograma", "un") is None  # dimension mismatch
    assert parse_unit("cafe", "Unidade", "kg") is None  # weight unknown: never guess


def test_thousands_separator():
    assert parse_unit("clipe caixa com 1.000", "CX", "un") == UnitParse("un", 1000)


def row(desc, unit, price):
    return {"description": desc, "unit": unit, "unit_price": price}


def test_to_base_price_ok(cats):
    assert to_base_price(row("Caneta esferografica azul cx c/50", "CX", 50.0), cats) == pytest.approx(1.0)
    assert exclusion_reason(row("Caneta azul", "UN", 2.0), cats) is None


def test_to_base_price_exclusions(cats):
    assert to_base_price(row("Caneta azul", "UN", 89.90), cats) is None
    assert exclusion_reason(row("Caneta azul", "UN", 89.90), cats) == "out_of_bounds"
    assert exclusion_reason(row("Caneta azul", "UN", 0), cats) == "non_positive_price"
    assert exclusion_reason(row("Caneta azul", "UN", -3), cats) == "non_positive_price"
    assert exclusion_reason(row("Caneta azul", "UN", None), cats) == "non_positive_price"
    assert exclusion_reason(row("parafuso", "UN", 1.0), cats) == "no_category"
    assert exclusion_reason(row("Caneta azul", "KIT", 5.0), cats) == "unit_unparsed"
    assert exclusion_reason(row(None, None, 5.0), cats) == "no_category"


def test_no_item(cats):
    assert exclusion_reason(row("grampo 26/6", "CX", 5.0), cats) == "no_item"


def _kept(cats, desc, cat):
    from pncp_price.normalize import assign_category
    from pncp_price.units import match_item

    return assign_category(desc, None, cats) == cat and match_item(desc, cat, cats) is not None


@pytest.mark.parametrize("desc,cat", [
    ("Pão francês com açúcar, 50g", "copa"),
    ("Bolo de cenoura com cobertura de açúcar", "copa"),
    ("Açúcar refinado doce de leite", "copa"),
    ("Caneta marca-texto fluorescente amarela", "escritorio"),
    ("Apontador de lápis escolar com depósito", "escritorio"),
    ("Livro de registro com 100 folhas papel sulfite", "escritorio"),
    ("Detergente enzimático para instrumental", "limpeza"),
    ("Álcool isopropílico reagente", "limpeza"),
    ("Álcool 70% anidro", "limpeza"),
    ("Garrafão de água mineral vazio retornável", "copa"),
    ("Cabo para monitor DVI", "perifericos_ti"),
    ("Suporte para monitor articulado", "perifericos_ti"),
    ("Apoio ergonômico para teclado", "perifericos_ti"),
    ("Kit teclado e mouse sem fio", "perifericos_ti"),
    ("Teclado sem fio conjunto com mouse", "perifericos_ti"),
    ("Mouse pad ergonômico", "perifericos_ti"),
])
def test_out_of_scope_rejected(cats, desc, cat):
    assert not _kept(cats, desc, cat)


@pytest.mark.parametrize("desc,cat", [
    ("Açúcar refinado branco 1 kg", "copa"),
    ("Açúcar refinado pacote 1 kg doce", "copa"),
    ("Caneta esferográfica azul", "escritorio"),
    ("Lápis preto nº 2", "escritorio"),
    ("Detergente líquido neutro 500 ml", "limpeza"),
    ("Álcool etílico 70% 1 litro", "limpeza"),
    ("Monitor LED 24 polegadas", "perifericos_ti"),
    ("Monitor LED 24 polegadas com cabo HDMI incluso", "perifericos_ti"),
    ("Monitor 24 com suporte ajustável", "perifericos_ti"),
    ("Monitor 27 polegadas cabo de energia", "perifericos_ti"),
    ("Monitor Dell 24 frequencia 75Hz", "perifericos_ti"),
    ("Água mineral potável 20 litros garrafão", "copa"),
    ("Garrafão de água mineral 20 L com alça", "copa"),
    ("Café em pó kit com 2 pacotes 250g", "copa"),
    ("Teclado USB ABNT2", "perifericos_ti"),
])
def test_in_scope_kept(cats, desc, cat):
    assert _kept(cats, desc, cat)
