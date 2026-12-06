import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from pncp_price.ingest import COLUMNS, fetch_results

FIX = Path(__file__).parent / "fixtures" / "pncp"
ITEMS = json.loads((FIX / "comprasgov_join_items.json").read_text(encoding="utf-8"))["resultado"]
PURCHASES = json.loads((FIX / "comprasgov_join_purchases.json").read_text(encoding="utf-8"))["resultado"]
DAY = date(2026, 11, 3)
ITEMS_PATH = "2_consultarItensContratacoes_PNCP_14133"
PURCHASES_PATH = "1_consultarContratacoes_PNCP_14133"


def make_client(fail_page=None, log=None, pages=1):
    """Mock API: items split over `pages` pages (page p gets the fixture rows tagged with a new id)."""

    def handler(request: httpx.Request) -> httpx.Response:
        q = request.url.params
        path = request.url.path
        if log is not None:
            log.append((path.rsplit("/", 1)[-1], q.get("pagina"), q.get("codigoModalidade")))
        if path.endswith(PURCHASES_PATH):
            rows = PURCHASES if q["codigoModalidade"] == "5" else []
            return httpx.Response(200, json={"resultado": rows, "totalPaginas": 1})
        assert path.endswith(ITEMS_PATH)
        page = int(q["pagina"])
        if page == fail_page:
            return httpx.Response(500)
        rows = [{**r, "idCompraItem": f"{r['idCompraItem']}-p{page}"} for r in ITEMS] if pages > 1 else ITEMS
        return httpx.Response(200, json={"resultado": rows, "totalPaginas": pages})

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://x.test")


def run(client, cache, **kw):
    return fetch_results(DAY, DAY, cache, client=client, delay=0, sleep=lambda s: None, **kw)


def test_maps_fields(tmp_path):
    df = run(make_client(), tmp_path)
    assert df.columns == COLUMNS
    assert COLUMNS == ["row_id", "description", "unit", "quantity", "unit_price", "catmat",
                       "uf", "agency", "purchase_date", "pncp_url"]
    assert df.height == 7
    r = df.filter(df["row_id"] == "1585170500074202600002").row(0, named=True)
    assert r["unit_price"] == 29.0 and r["quantity"] == 8.0
    assert r["catmat"] == 482364 and r["unit"] == "Unidade"
    assert r["description"].startswith("C")  # descricaodetalhada null -> descricaoResumida
    assert r["uf"] == "SC" and r["agency"] == "UNIVERSIDADE FEDERAL DA FRONTEIRA SUL - UFFS"
    assert r["purchase_date"] == date(2026, 11, 19)
    assert r["pncp_url"] == "https://pncp.gov.br/app/editais/11234780000150/2026/64"


def test_join_miss_keeps_row_with_null_uf(tmp_path):
    df = run(make_client(), tmp_path)
    miss = df.filter(df["row_id"] == "7203050600012202600002").row(0, named=True)
    assert miss["uf"] is None and miss["agency"] is None
    assert df.filter(df["uf"].is_not_null()).height == 6


def test_no_supplier_fields(tmp_path):
    assert not {"codFornecedor", "nomeFornecedor", "supplier"} & set(run(make_client(), tmp_path).columns)


def test_filters_non_material_and_no_result(tmp_path):
    items = [{**ITEMS[0], "idCompraItem": "svc", "materialOuServico": "S"},
             {**ITEMS[0], "idCompraItem": "nores", "temResultado": False, "valorUnitarioResultado": None},
             ITEMS[0]]
    client = httpx.Client(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json={"resultado": [] if "1_consultar" in req.url.path else items,
                                              "totalPaginas": 1})))
    df = run(client, tmp_path)
    assert df["row_id"].to_list() == [ITEMS[0]["idCompraItem"]]


def test_dedupes_across_overlapping_windows(tmp_path):
    two_days = fetch_results(DAY, date(2026, 11, 4), tmp_path, client=make_client(), delay=0,
                             sleep=lambda s: None)
    assert two_days.height == 7  # same rows served for both daily windows


def test_uses_cache(tmp_path):
    first = run(make_client(), tmp_path)

    def boom(request):
        raise httpx.ConnectError("offline")

    second = run(httpx.Client(transport=httpx.MockTransport(boom)), tmp_path)
    assert second.equals(first)


def test_resume_after_failure(tmp_path):
    log = []
    with pytest.raises(httpx.HTTPStatusError):
        run(make_client(fail_page=3, log=log, pages=4), tmp_path)
    assert [p for n, p, _ in log if n == ITEMS_PATH and p in ("1", "2")] == ["1", "2"]
    log2 = []
    df = run(make_client(log=log2, pages=4), tmp_path)
    item_pages = [p for n, p, _ in log2 if n == ITEMS_PATH]
    assert item_pages == ["3", "4"]
    assert df.height == 28


def test_retries_5xx_then_succeeds(tmp_path):
    calls = {"n": 0}
    sleeps = []

    def handler(request):
        if "1_consultar" in request.url.path:
            return httpx.Response(200, json={"resultado": [], "totalPaginas": 1})
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, json={"resultado": ITEMS, "totalPaginas": 1})

    df = fetch_results(DAY, DAY, tmp_path, client=httpx.Client(transport=httpx.MockTransport(handler)),
                       delay=0, sleep=sleeps.append)
    assert df.height == 7 and calls["n"] == 3 and [s for s in sleeps if s] == [5, 15]


def test_4xx_not_retried(tmp_path):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(404)

    with pytest.raises(httpx.HTTPStatusError):
        run(httpx.Client(transport=httpx.MockTransport(handler)), tmp_path)
    assert calls["n"] == 1


def test_join_uses_purchase_from_earlier_day(tmp_path):
    def handler(request):
        q = request.url.params
        if request.url.path.endswith(PURCHASES_PATH):
            hit = q["dataPublicacaoPncpInicial"] == "2026-10-30" and q["codigoModalidade"] == "5"
            return httpx.Response(200, json={"resultado": PURCHASES if hit else [], "totalPaginas": 1})
        return httpx.Response(200, json={"resultado": ITEMS, "totalPaginas": 1})

    df = run(httpx.Client(transport=httpx.MockTransport(handler)), tmp_path)
    assert df.filter(df["uf"].is_not_null()).height == 6


def test_429_retried_with_retry_after(tmp_path):
    calls = {"n": 0}
    sleeps = []

    def handler(request):
        if "1_consultar" in request.url.path:
            return httpx.Response(200, json={"resultado": [], "totalPaginas": 1})
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "999"})
        if calls["n"] == 2:
            return httpx.Response(429)
        return httpx.Response(200, json={"resultado": ITEMS, "totalPaginas": 1})

    df = fetch_results(DAY, DAY, tmp_path, client=httpx.Client(transport=httpx.MockTransport(handler)),
                       delay=0, sleep=sleeps.append)
    assert df.height == 7 and calls["n"] == 3
    assert [s for s in sleeps if s] == [60, 15]  # Retry-After capped at 60, then default backoff


def _count_item_calls(cache, refresh_days):
    log = []
    for _ in range(2):  # second run hits the cache unless refreshed
        log.clear()
        fetch_results(DAY, DAY, cache, client=make_client(log=log), delay=0, sleep=lambda s: None,
                      refresh_days=refresh_days, today=date(2026, 12, 6))
    return sum(1 for name, *_ in log if name == ITEMS_PATH)


@pytest.mark.parametrize("refresh_days,calls", [(0, 0), (10, 0), (32, 0), (33, 1), (60, 1)])
def test_refresh_days_ignores_cache_for_recent_dates_only(tmp_path, refresh_days, calls):
    # DAY is exactly 33 days before `today`: 33 re-fetches it, 32 reuses the cache
    assert _count_item_calls(tmp_path, refresh_days) == calls
