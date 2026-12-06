"""Cached ingest from the Compras.gov.br open-data API (see docs/recon.md)."""
import hashlib
import json
import os
import time
from datetime import date, timedelta
from pathlib import Path

import httpx
import polars as pl

BASE = "https://dadosabertos.compras.gov.br/modulo-contratacoes/"
ITEMS = "2_consultarItensContratacoes_PNCP_14133"
PURCHASES = "1_consultarContratacoes_PNCP_14133"
MODALITIES = [3, 5, 6, 7]  # Compras.gov.br codes: concorrencia, pregao, dispensa, inexigibilidade
PAGE_SIZE = 500
JOIN_LOOKBACK = 7
ATTEMPTS = 3
TIMEOUT = 90.0

COLUMNS = ["row_id", "description", "unit", "quantity", "unit_price", "catmat",
           "uf", "agency", "purchase_date", "pncp_url"]
SCHEMA = {"row_id": pl.String, "description": pl.String, "unit": pl.String, "quantity": pl.Float64,
          "unit_price": pl.Float64, "catmat": pl.Int64, "uf": pl.String, "agency": pl.String,
          "purchase_date": pl.Date, "pncp_url": pl.String}


def _backoff(err, attempt):
    ra = err.response.headers.get("Retry-After", "") if isinstance(err, httpx.HTTPStatusError) else ""
    if ra.strip().isdigit():
        return min(int(ra), 60)
    return 5 * 3 ** (attempt - 1)  # 5 s, 15 s


def _get_page(client, endpoint, params, cache_dir, delay, sleep, refresh=False):
    """One page, cached on disk; the file is written only after a complete successful response."""
    key = json.dumps([endpoint, sorted(params.items())])
    path = cache_dir / f"{endpoint[:1]}_{hashlib.sha1(key.encode()).hexdigest()}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(1, ATTEMPTS + 1):
        sleep(delay)
        try:
            resp = client.get(BASE + endpoint, params=params, timeout=TIMEOUT)
            if resp.status_code < 500 and resp.status_code != 429:
                resp.raise_for_status()  # other 4xx: params bug, never retried
                payload = resp.json()
                break
            err = httpx.HTTPStatusError(f"{resp.status_code}", request=resp.request, response=resp)
        except httpx.TransportError as e:  # includes timeouts
            err = e
        if attempt == ATTEMPTS:
            raise err
        sleep(_backoff(err, attempt))
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp, path)
    return payload


def _pages(client, endpoint, params, cache_dir, delay, sleep, refresh=False):
    page = 1
    while True:
        payload = _get_page(client, endpoint, {**params, "pagina": page, "tamanhoPagina": PAGE_SIZE},
                            cache_dir, delay, sleep, refresh)
        rows = payload["resultado"]
        yield from rows
        more = page < payload["totalPaginas"] if "totalPaginas" in payload else len(rows) == PAGE_SIZE
        if not more:
            return
        page += 1


def _pncp_url(control: str) -> str:
    # "{cnpj}-1-{seq6}/{ano}" -> editais/{cnpj}/{ano}/{seq}
    head, ano = control.split("/")
    cnpj, _, seq = head.split("-")
    return f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{int(seq)}"


def fetch_results(start: date, end: date, cache_dir: Path, client: httpx.Client | None = None,
                  *, delay: float = 0.5, sleep=time.sleep, refresh_days: int = 0,
                  today: date | None = None) -> pl.DataFrame:
    """Material items with a homologated result, by inclusion date in [start, end] (1-day windows).

    Windows whose date is within `refresh_days` of today ignore the cache and are re-fetched (results arrive late).
    """
    cutoff = (today or date.today()) - timedelta(days=refresh_days)
    cache_dir = Path(cache_dir)
    client = client or httpx.Client()
    items: dict[str, dict] = {}
    buyers: dict[str, dict] = {}
    for n in range((end - start).days + 1):
        d = start + timedelta(days=n)
        lo, hi = d.isoformat(), (d + timedelta(days=1)).isoformat()  # [d, d+1]: same-day range returns 0 rows
        for r in _pages(client, ITEMS, {"dataInclusaoPncpInicial": lo, "dataInclusaoPncpFinal": hi,
                                        "temResultado": "true", "materialOuServico": "M"},
                        cache_dir, delay, sleep, refresh_days > 0 and d >= cutoff):
            if r.get("materialOuServico") == "M" and r.get("temResultado") and r.get("valorUnitarioResultado") is not None:
                items.setdefault(r["idCompraItem"], r)  # dedupe across overlapping windows
    # purchases: same 1-day windows but starting JOIN_LOOKBACK days earlier (recon gives no number, so 7)
    for n in range((end - start).days + 1 + JOIN_LOOKBACK):
        d = start - timedelta(days=JOIN_LOOKBACK) + timedelta(days=n)
        for m in MODALITIES:
            for p in _pages(client, PURCHASES, {"dataPublicacaoPncpInicial": d.isoformat(),
                                                "dataPublicacaoPncpFinal": (d + timedelta(days=1)).isoformat(),
                                                "codigoModalidade": m}, cache_dir, delay, sleep, refresh_days > 0 and d >= cutoff):
                buyers[p["numeroControlePNCP"]] = p

    rows = []
    for r in items.values():
        b = buyers.get(r["idContratacaoPNCP"], {})
        rows.append({
            "row_id": r["idCompraItem"],
            "description": r.get("descricaodetalhada") or r.get("descricaoResumida"),
            "unit": r.get("unidadeMedida"),
            "quantity": r.get("quantidadeResultado"),
            "unit_price": r["valorUnitarioResultado"],
            "catmat": r.get("codItemCatalogo"),
            "uf": b.get("unidadeOrgaoUfSigla"),
            "agency": b.get("orgaoEntidadeRazaoSocial"),
            "purchase_date": date.fromisoformat(r["dataResultado"][:10]) if r.get("dataResultado") else None,
            "pncp_url": _pncp_url(r["numeroControlePNCPCompra"]),
        })
    return pl.DataFrame(rows, schema=SCHEMA)
