import json
from datetime import date

import polars as pl
import pytest

from pncp_price import pipeline
from pncp_price.export import export_all

CATS = {"papel": {"items": [{"name": "sulfite", "title": "Papel sulfite", "base_unit": "resma"}]}, "cafe": {"items": [{"name": "cafe", "base_unit": "kg"}]}}


def _row(key, price, cat, item, name="Nome", reason=None, uf="RJ"):
    return dict(group_key=key, canonical_name=name, category=cat, item=item, uncertain=False, base_price=price,
                uf=uf, agency=None, purchase_date=date(2026, 11, 3), description="DESC ç", pncp_url="u")


def _df(rows):
    return pl.DataFrame(rows, schema_overrides={"base_price": pl.Float64, "agency": pl.Utf8})


def test_export_shapes_and_small_group(tmp_path):
    rows = [_row("A", p, "papel", "sulfite") for p in (10.0, 11.0, 12.0)] + \
           [_row("B", 5.0, "cafe", "cafe", "Cafe"), _row("B", None, "cafe", "cafe", "Cafe")]
    export_all(_df(rows), tmp_path / "out", CATS)
    idx = json.loads((tmp_path / "out/index.json").read_text(encoding="utf-8"))
    assert {tuple(sorted(i)) for i in idx} == {tuple(sorted(["id", "name", "display_name", "synonyms", "category", "median", "n", "uncertain"]))}
    by = {i["category"]: i for i in idx}
    assert by["papel"]["median"] == 11.0 and by["papel"]["n"] == 3
    assert by["cafe"]["median"] is None and by["cafe"]["n"] == 1
    g = json.loads((tmp_path / f"out/groups/{by['cafe']['id']}.json").read_text(encoding="utf-8"))
    assert set(g) == {"id", "name", "display_name", "item", "category", "base_unit", "unit_label", "uncertain", "rows", "excluded_unparsed"}
    assert g["base_unit"] == "kg" and g["excluded_unparsed"] == 1 and len(g["rows"]) == 1
    assert set(g["rows"][0]) == {"price", "uf", "agency", "date", "description", "pncp_url"}
    assert g["rows"][0]["date"] == "2026-11-03" and g["rows"][0]["agency"] is None
    assert len(by["cafe"]["id"]) == 10


def test_ids_stable(tmp_path):
    rows = [_row("A", 10.0, "papel", "sulfite")]
    export_all(_df(rows), tmp_path / "a", CATS)
    export_all(_df(rows), tmp_path / "b", CATS)
    assert (tmp_path / "a/index.json").read_text() == (tmp_path / "b/index.json").read_text()


def test_pipeline_failure_keeps_previous(tmp_path, monkeypatch):
    out = tmp_path / "data"
    out.mkdir()
    (out / "old.txt").write_text("keep")

    def boom(*a, **k):
        raise RuntimeError("network")

    with pytest.raises(RuntimeError):
        pipeline.run(date(2026, 11, 1), date(2026, 11, 30), out, tmp_path / "c", fetch=boom)
    assert (out / "old.txt").read_text() == "keep"
    assert not (tmp_path / "data.new").exists()


def test_pipeline_end_to_end_injected(tmp_path):
    raw = pl.DataFrame([dict(row_id="1", description="x", unit="UN", quantity=1.0, unit_price=10.0, catmat=None,
                             uf="RJ", agency="A", purchase_date=date(2026, 11, 5), pncp_url="u"),
                        dict(row_id="2", description="x", unit="UN", quantity=1.0, unit_price=10.0, catmat=None,
                             uf="RJ", agency="A", purchase_date=date(2025, 1, 5), pncp_url="u")])
    pipeline.run(date(2026, 11, 1), date(2026, 11, 30), tmp_path / "data", tmp_path / "c", fetch=lambda *a, **k: raw)
    meta = json.loads((tmp_path / "data/meta.json").read_text())
    assert meta["rows_pulled"] == 2 and meta["rows_kept"] == 1 and meta["excluded_by_reason"] == {"no_category": 1}
    assert meta["window"] == {"since": "2026-11-01", "until": "2026-11-30"}


def test_swap_rollback_when_second_rename_fails(tmp_path, monkeypatch):
    from pathlib import Path
    from pncp_price.export import swap_in
    out = tmp_path / "data"
    out.mkdir()
    (out / "old.txt").write_text("keep")
    real = Path.rename

    def flaky(self, target):
        if self.name == "data.new":
            raise OSError("disk")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", flaky)
    with pytest.raises(OSError):
        swap_in(lambda d: (d / "new.txt").write_text("x"), out)
    assert (out / "old.txt").read_text() == "keep" and not (out / "new.txt").exists()


def test_display_names():
    from pncp_price.export import display_name
    assert display_name("Caneta esferográfica", "caneta esferografica", repr(("c", "i", (("colour", "azul"), ("kind", None))))) == "Caneta esferográfica · azul"
    assert display_name("Copo descartável", "copo descartavel", repr(("c", "i", (("capacity", "200"),)))) == "Copo descartável · 200 ml"
    assert display_name("Toner", "toner", repr(("c", "i", (("kind", "original"), ("model", "85a"))))) == "Toner · original · 85A"


def test_toner_display_name_short():
    from pncp_price.export import display_name
    from pncp_price.group import attributes
    a = attributes("Toner preto original HP 85A compativel com impressoras P1102 M1132 M1212NF P1102W", {"name": "toner"})
    key = repr(("escritorio", "toner", tuple(sorted(a.items()))))
    assert len(display_name("Toner", "toner", key)) <= 50


def test_display_name_accents_attribute_words():
    from pncp_price.export import display_name
    assert display_name("Caneta", "caneta", repr(("c", "i", (("kind", "media"),)))) == "Caneta · média"
