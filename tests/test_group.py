import polars as pl

from pncp_price.group import attributes, group_items
from pncp_price.normalize import normalize_text


def frame(descs, category="escritorio"):
    return pl.DataFrame({"row_id": [str(i) for i in range(len(descs))], "description": descs, "category": [category] * len(descs)})


def gid(out, i):
    return out.filter(pl.col("row_id") == str(i))["group_id"][0]


def test_abbreviation_variants_share_a_group():
    out = group_items(frame(["Caneta esf. azul cx c/ 50 un", "CANETA ESFEROGRAFICA AZUL caixa com 50 unidade"]))
    assert gid(out, 0) == gid(out, 1)
    assert set(out.columns) >= {"row_id", "item", "group_id", "canonical_name", "uncertain"}


def test_colour_blocks_merge():
    out = group_items(frame(["caneta azul", "caneta preta"]))
    assert gid(out, 0) != gid(out, 1)


def test_original_vs_compatible_toner_split():
    out = group_items(frame(["toner original hp 85a", "toner compativel hp 85a"]))
    assert gid(out, 0) != gid(out, 1)


def test_toner_model_code_read_from_raw_text():
    assert attributes("Toner HP CF210A compatível preto")["model"] == "cf210a"
    assert attributes("toner hp 85A original")["model"] == "85a"


def test_uncertain_when_item_attributes_all_missing():
    out = group_items(frame(["caneta esferografica", "caneta esferografica azul"]))
    assert out["uncertain"].to_list() == [True, False]


def test_not_uncertain_for_item_without_attribute_rules():
    out = group_items(frame(["Agua sanitaria 1 litro"], category="limpeza"))
    assert out["item"].to_list() == ["agua sanitaria"]
    assert out["uncertain"].to_list() == [False]


def test_bleach_mentioning_disinfectant_is_still_bleach():
    out = group_items(frame(["Água Sanitária uso desinfetante, teor cloro ativo 2,5%"], category="limpeza"))
    assert out["item"].to_list() == ["agua sanitaria"]


def test_canonical_name_is_most_frequent_then_shortest():
    out = group_items(frame(["caneta azul bic", "caneta azul bic", "caneta azul"]))
    assert out["group_id"].n_unique() == 1
    assert out["canonical_name"].unique().to_list() == [normalize_text("caneta azul bic")]


def test_different_items_never_share_a_group():
    out = group_items(frame(["caneta azul", "lapis preto"]))
    assert out["group_id"].n_unique() == 2


def test_missing_variant_keyword_means_default_not_uncertain():
    out = group_items(frame(["Detergente liquido neutro 500 ml", "Detergente liquido alcalino"], category="limpeza"))
    assert out["uncertain"].to_list() == [False, False]


def test_uncertain_when_required_attribute_missing():
    out = group_items(pl.DataFrame({
        "row_id": ["0", "1", "2", "3"],
        "description": ["Grampeador de mesa 26/6", "Grampeador de mesa capacidade 25 folhas", "Copo descartavel", "Copo descartavel 200 ml"],
        "category": ["escritorio", "escritorio", "copa", "copa"],
    }))
    assert out["uncertain"].to_list() == [True, False, True, False]


def test_toner_mentioning_paper_is_not_paper():
    from pncp_price.normalize import load_categories
    from pncp_price.units import match_item
    cats = load_categories()
    d = "Toner preto original HP 102A para impressão em papel A4 laser"
    assert match_item(d, "escritorio", cats)["name"] == "toner"


def test_toner_model_is_first_code_not_printer_list():
    d = "toner 85A compativel com impressoras P1102 M1132"
    assert attributes(d)["model"] == "85a"
