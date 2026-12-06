# Recon: PNCP / Compras.gov.br data source (2026-12-06)

Probed from the owner's machine (no VPN), ~40 requests, 0.5 s apart. Fixtures in `tests/fixtures/pncp/`.

## Verdict

- **Use the Compras.gov.br open-data API** (`https://dadosabertos.compras.gov.br`, module `modulo-contratacoes`, "PNCP 14133" endpoints) as the bulk source. One row per item carries description, unit, quantity, homologated unit price, supplier, result date and `idContratacaoPNCP` (needed for the pncp.gov.br link). No N+1.
- Join **UF and agency** from `1_consultarContratacoes_PNCP_14133` (`unidadeOrgaoUfSigla`, `orgaoEntidadeRazaoSocial`, `unidadeOrgaoNomeUnidade`) keyed by `numeroControlePNCP` = items' `idContratacaoPNCP`. Adds ~1 request per 500 purchases.
- The raw PNCP consulta API is a poor bulk source: the purchase list is per modality and publication date, `valorTotalHomologado` is mostly null at publication, and items/results are N+1 (1 call per purchase for items, 1 per item for results). Keep it only as a fallback or for spot checks.
- Not used: `modulo-pesquisa-preco/1_consultarMaterial`. It has UF, agency and CATMAT, but requires one catalogue code per query and has no PNCP control number (so no pncp.gov.br link); `forma` mixes in non-PNCP SISPP data.

## Endpoints

### Compras.gov.br open data (chosen). No auth. Swagger JSON: `/v3/api-docs`
All date params are `YYYY-MM-DD`. Response envelope: `{resultado:[...], totalRegistros, totalPaginas, paginasRestantes}`.

| Purpose | Path | Required params | Page size |
|---|---|---|---|
| Items + result price (main) | `/modulo-contratacoes/2_consultarItensContratacoes_PNCP_14133` | `dataInclusaoPncpInicial`, `dataInclusaoPncpFinal` | `tamanhoPagina` 10..500, `pagina` from 1 |
| Purchases (UF, agency) | `/modulo-contratacoes/1_consultarContratacoes_PNCP_14133` | `dataPublicacaoPncpInicial/Final`, `codigoModalidade` | same |
| Result rows (also has UF) | `/modulo-contratacoes/3_consultarResultadoItensContratacoes_PNCP_14133` | `dataResultadoPncpInicial/Final` | same |

Useful filters on endpoint 2: `temResultado=true`, `materialOuServico=M|S`, `codItemCatalogo`, `codigoClasse`, `codigoPdm`, `dataAtualizacaoPncp`.
Fixtures: `comprasgov_itens_pncp14133_catmat_and_not.json`, `comprasgov_contratacoes_pncp14133.json`, `comprasgov_resultados_pncp14133.json`, `comprasgov_pesquisa_preco_material.json`.

Gotchas:
- Windows over ~1 day combined with filters (e.g. `codItemCatalogo`, or a year-wide range plus `temResultado`) hit server timeouts (60-100 s, HTTP 000). **Pull one inclusion day (or two) per window.** `Inicial == Final` on one day returned 0 rows for endpoint 2; use `[d, d+1]`.
- Endpoint 2 is filtered by **inclusion** date, but results arrive weeks later, so the recent weeks are incomplete. Refresh must re-pull a trailing window (e.g. last 60 days, or use `dataAtualizacaoPncp`).
- Endpoint 3 (by result date) showed lag: 2026-11-20 had 6 rows, 2026-12-04 had 0, while 2026-11-04/05/10 had ~10k/day.
- Text is UTF-8 but some sources carry mojibake from the origin (e.g. "PEÃAS"). Normalise accordingly.

### PNCP consulta/pncp APIs (fallback). No auth. Swagger: `/api/consulta/v3/api-docs`
- Purchases: `GET https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao` (also `/atualizacao`). Required: `dataInicial`, `dataFinal` (`YYYYMMDD`), `codigoModalidadeContratacao`, `pagina`. Optional: `uf`, `cnpj`, `tamanhoPagina` (**max 50**, min 10). Envelope: `data[]`, `totalRegistros`, `totalPaginas`, `paginasRestantes`. Fixture: `pncp_consulta_contratacoes_publicacao.json`.
- Items: `GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/itens?pagina=&tamanhoPagina=` (note: `/api/pncp/`, not `/api/consulta/`). Fixture: `pncp_compra_itens.json`.
- Results: `.../itens/{numeroItem}/resultados`. Fixtures: `pncp_compra_item_resultados.json`, `pncp_compra_item_catmat_example.json`.
- `GET .../compras/{ano}/{seq}` without trailing path returned a 301 (not needed).

## Fields (Compras.gov.br endpoint 2 row vs the brief)

| Need | Field | Notes |
|---|---|---|
| description | `descricaoResumida`, `descricaodetalhada` | detailed one is the catalogue text when CATMAT exists |
| unit | `unidadeMedida` | free-ish text: "Unidade", "Caixa 100,00 UN", "Embalagem 500 G", "Quilograma", "Comprimido", with stray trailing spaces |
| quantity | `quantidade` (estimated), `quantidadeResultado` (homologated) | |
| unit price (homologated) | `valorUnitarioResultado` (also `valorUnitarioEstimado`) | no null or zero prices in a 3000-row sample |
| catalogue code | `codItemCatalogo` (CATMAT/CATSER), `codigoPdm`, `nomePdm`, `codigoClasse`, `codigoNCM` | see CATMAT verdict |
| UF | not on endpoint 2. Endpoint 1: `unidadeOrgaoUfSigla`; endpoint 3: `unidadeOrgaoUfSigla` | join |
| agency | endpoint 1: `orgaoEntidadeRazaoSocial`, `unidadeOrgaoNomeUnidade`, `orgaoEntidadeCnpj` | join |
| purchase date | `dataResultado` (format `2026-03-13 00:00:00.0000000`), `dataInclusaoPncp` | |
| PNCP link | build from `numeroControlePNCPCompra` = `{cnpj}-1-{seq6}/{ano}` -> `https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}` (seq without leading zeros). Checked: the page returns HTTP 200 (SPA). | |
| material vs service | `materialOuServico` (`M`/`S`), `materialOuServicoNome` | also a server-side filter |
| status | `situacaoCompraItem` / `situacaoCompraItemNome` ("Homologado") | |

Notes: one item can have several result rows (`sequencialResultado`, `ordemClassificacaoSrp`); endpoint 2 inlines one supplier/price. Verify on a multi-result item before relying on it (not tested).

## CATMAT verdict
**Present but not reliable for category filtering.** Mixed: in a sample of 5500 material rows (436 purchases across 6 inclusion days), `codItemCatalogo` was set on 27% of rows / 31% of purchases, almost entirely federal buyers (CNPJ roots 00394502, 00394452, ...). Whole days had 0%: 2026-06-02 and 2026-08-04/05 and 2026-10-06 all 0 of 500+; 2026-01-05 and 2026-11-03 were 100%. Within a purchase it is all-or-nothing (3 mixed purchases of 436). The raw PNCP item endpoint's `catalogoCodigoItem` was null even for items where Compras.gov.br had a CATMAT. **Plan: keyword/description rules per category; use CATMAT/PDM as an optional extra signal and for the groups it covers.** `ncm` is also partial (about 10-40%).

## Pagination, latency, rate limits
- Compras.gov.br: page size max 500 (~800 KB/page). Latency varies: 0.2-1.3 s on typical pages, but 3-20 s observed for page 2 of 500 on some days, and timeouts on wide ranges. Allow 90 s timeout and retries with backoff.
- PNCP consulta publicacao: very slow, 25-30 s per call even for 10-50 rows. PNCP `/api/pncp/v1/.../itens` is fast (0.1-0.15 s).
- No rate-limit headers (`x-ratelimit*`, `retry-after`) on either API and no 429 seen in ~40 requests. Not stress-tested; stay at <= 2 req/s.

## Volume (to size a 12-month pull)
- Compras.gov.br items with result, material only, per inclusion day: about 1.1-3.1k (2212 for 2 days in Jan, 5046 Mar, 6246 Jun, 7084 Aug, 4236 Oct (2-day windows)). All items (any status, M+S) over 2 days in Nov: 15.6k. Whole 2026 year-to-date item rows: 3.09M.
- Estimate: about 250 working days x ~2.5k = ~0.6-0.9M material result rows for 12 months = **~1,300-1,800 pages of 500** at ~1-5 s = roughly 1-3 hours first pull; then cached on disk. Weekly refresh: trailing ~60 days = ~100-150 pages.
- PNCP publicacao for one day: 1,593 pregao eletronico (modality 6) on 2026-12-01 and 3,007 dispensa (modality 8) on 2026-11-30, so ~5-6k purchases/day across modalities. Via N+1 this would be tens of thousands of calls/day; confirms the bulk API choice.
- Compras.gov.br purchases endpoint: 641 purchases with `codigoModalidade=6` for 2026-11-03..04.
- Note modality code mapping differs: in endpoint 1, `codigoModalidade=6` rows came back as "Dispensa"; PNCP consulta uses 6 = Pregao Eletronico, 8 = Dispensa. Do not mix the code tables.

## Reachability
- Owner's machine, no VPN: PNCP and Compras.gov.br both reachable (HTTP 200).
- GitHub runner reachability: deferred to Task 10.

## IN SEGES/ME 65/2021 (3-price minimum)
Instrucao Normativa SEGES/ME nº 65, de 7 de julho de 2021 (pesquisa de precos para aquisicao de bens e contratacao de servicos em geral).
- Art. 6: mean, median or lowest value may be used as the estimate only when computed over **three or more prices**, discarding unfeasible, inconsistent or excessively high values.
- Art. 5, IV: direct supplier research needs at least 3 suppliers; Art. 5, §5 allows fewer than 3 only with written justification approved by the competent authority.
- This matches the spec's "n >= 3, else dados insuficientes" rule.
- Sources (unofficial copies of the normative text; confirm in the Diario Oficial before citing in the UI): https://pad.uem.br/dmp/instrucoes-de-servicos/instrucao-normativa-seges-no-65-2021.pdf , https://manuais.ufsb.edu.br/books/pesquisa-de-precos-no-comprasgovbr/page/fundamentacao-juridica . Only snippets were read; the exact wording of each inciso was not confirmed.

## Pipeline contract (decisions for Tasks 2+)

### Field mapping (Compras.gov.br endpoint 2 -> pipeline row)
- `row_id` = `idCompraItem`
- `quantity` = `quantidadeResultado`
- `unit_price` = `valorUnitarioResultado`
- `description` = `descricaodetalhada` if non-null, else `descricaoResumida`
- `purchase_date` = `dataResultado` (parse the first 10 chars)
- `unit` = raw `unidadeMedida` string. Packaging text such as "Caixa 100,00 UN" is kept raw and parsed later (Task 4).
- `purchase_id` = `idContratacaoPNCP` (also the join key and the source of the pncp.gov.br link).

### UF and agency join
- Endpoint: `GET /modulo-contratacoes/1_consultarContratacoes_PNCP_14133`. Required: `dataPublicacaoPncpInicial`, `dataPublicacaoPncpFinal` (YYYY-MM-DD) and `codigoModalidade` (integer). There is **no param-free alternative** with the agency name: endpoint 3 has `unidadeOrgaoUfSigla` but only the unit code and CNPJ, no agency name, and is keyed by result date.
- Modality values observed for 2026-11-03..04 (all other values 1-15 returned 0 rows): **3** Concorrencia - Eletronica (47), **5** Pregao - Eletronico (500), **6** Dispensa (641), **7** Inexigibilidade (295). Loop `[3, 5, 6, 7]` per window; the loop should also try 1-15 occasionally or log the per-modality counts so a new modality is noticed. These are the Compras.gov.br codes (`codigoModalidade`); the PNCP id is a different column (`modalidadeIdPncp`, e.g. Dispensa = 8 there).
- Use the same date window as the items pull (publication date of a purchase equals the inclusion date of its items in practice; widen the purchase window by a few days to be safe).
- Join key: items `idContratacaoPNCP` == purchases `numeroControlePNCP` (also equals items `numeroControlePNCPCompra`; 0 mismatches in 500 rows). Columns to take: `unidadeOrgaoUfSigla`, `orgaoEntidadeRazaoSocial`, `unidadeOrgaoNomeUnidade`, `orgaoEntidadeCnpj`.
- **On a miss: keep the row with `uf = null`; such rows count toward national stats only** (excluded from any UF-filtered stats). Observed: 95 of 96 purchases in a 500-row items page matched (one miss).
- Fixtures sharing join keys: `comprasgov_join_items.json` (7 items) and `comprasgov_join_purchases.json` (4 purchases). The items cover 4 matched purchases (2 with 2 items, 2 with 1 item) plus one item whose purchase is absent from the purchases file (item `7203050600012202600002` with `idContratacaoPNCP` `00394502000144-1-014777/2026`), so the miss rule can be tested.

### Windowing and dedupe
- The 12-month cut is driven by **`dataResultado`**, but the API filters by inclusion date. Rule: pull items by `dataInclusaoPncp` over the last 12 months **+ 60 days** (results lag inclusion), then keep only rows whose `dataResultado` is within the last 12 months.
- Windows are `[d, d+1]` and overlap by one day when stepping daily, so **dedupe on `idCompraItem`** across windows (and across weekly refreshes).
- Multiple results per item: not observed. No duplicate `idCompraItem` in a 500-row items page and none in a 500-row endpoint-3 page (22% of endpoint-3 rows have `ordemClassificacaoSrp` null, the rest are 1). **Untested rule:** if an item ever has several result rows, keep `ordemClassificacaoSrp == 1` (or the sole row when null). Endpoint 2 does not expose that column; dedupe keeps the first row seen.

### Privacy
- The pipeline never stores or exports supplier CPF or name for natural-person (`tipoPessoa == "PF"`) suppliers. Fixtures have PF identifiers replaced with `00000000000` / `PESSOA FISICA n`. Better still, drop supplier fields entirely from the pipeline's rows (the UI is about prices).

### Failure behaviour observed
- Bad date format -> HTTP 400, body `{"type":"about:blank","title":"Data inválida","status":400,"detail":"Informar as datas no padrão YYYY-MM-DD","instance":"<path>","timestamp":...,"expectedFormat":"YYYY-MM-DD"}` (RFC 7807 problem JSON).
- `tamanhoPagina=9999` -> HTTP 400 `title "Erro de Validação"`, `detail "tamanhoPagina: O tamanho da página deve ser no máximo 500"`.
- Missing required params (e.g. no dates) -> HTTP **404** with `{ "statusCode": 404, "message": "Resource not found" }` (not 400). Treat 404 on a known path as a bug in params, not as "no data".
- Empty window -> HTTP 200 with `resultado: []` and `totalRegistros: 0`.
- Overloaded/too-wide query -> no response within 60-100 s (client timeout, curl code 000). No 5xx, 429 or `Retry-After` observed; a 5xx could not be triggered cheaply and was not seen.
- **Recommendation (untested beyond ~40 requests):** timeout 90 s; retry on timeout/5xx/429 up to 4 times with exponential backoff (5, 15, 45 s) and honour `Retry-After` if present; do not retry 4xx other than 429; sequential requests, <= 2 req/s, cache every raw page on disk so reruns never re-hit the API.
