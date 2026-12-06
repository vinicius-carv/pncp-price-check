# pncp-price-check

Pesquisa de preços de referência para compras públicas brasileiras (Lei 14.133, art. 23), a partir de preços homologados de itens comuns.

Brazilian public buyers must justify estimated prices with market research (Lei 14.133/2021, art. 23), and today they mostly do it by hand: searching purchases one by one and copying numbers into a spreadsheet. This project pulls homologated item prices from public purchases, groups equivalent items, and publishes a median and an interquartile range with a link to every source purchase. It is a static site backed by a Python batch pipeline; there is no server and no paid API.

## Demo

**Live:** https://pncp-price-check.vercel.app (data: November 2026 sample; 12-month refresh pending)

## How it works

```
Compras.gov.br open data
  -> ingest (disk cache, join UF / agency)
  -> filter (category + item + excludes)
  -> unit normalisation (price per kg / L / unit)
  -> rule-based grouping (price-moving attributes)
  -> stats (median, P25-P75, Tukey fences on log price)
  -> static JSON (site/data)
  -> static site (vanilla JS)
```

Grouping uses explicit attribute rules (colour, tip, capacity, concentration, original vs compatible, and so on). Embedding-based merging was tried and did not help: see [docs/experiments.md](docs/experiments.md).

## Evaluation

Labels: 283 rows labelled by Claude (draft), reviewed and accepted by the owner, then frozen (`eval/labels.csv`, rules in `eval/guidelines.md`). Of these, 211 are in scope (real common goods) and 72 are pipeline false positives.

| Filter | Score |
|---|---|
| Out-of-scope rows rejected | 0.861 |
| In-scope rows kept | 1.000 |

| Grouper (pairwise) | Precision | Recall | F1 |
|---|---|---|---|
| Baseline (no grouping) | 1.000 | 0.000 | 0.000 |
| Pipeline | 0.988 | 0.887 | 0.935 |

These scores are **in-sample**: the rules were written while looking at the same labels, so they overstate performance on new data. The embeddings negative result and a 2-fold held-out check are in [docs/experiments.md](docs/experiments.md).

## Data snapshot

Generated 2026-12-06 (`site/data/meta.json`):

- Window: 2026-11-01 to 2026-11-30
- Rows pulled: 195,570
- Rows in window: 79,258
- Rows priced: 1,952
- Rows with unit not parsed: 960

## Limitations

- Common goods only (office supplies, cleaning products, IT peripherals); no services, no specialised items.
- National data from a single portal (Compras.gov.br / PNCP, Lei 14.133 purchases).
- Data is up to a week old, and recent results keep arriving for weeks after inclusion.
- Groups can be wrong or mix different items. Always check the listed sources before using a price.
- This is not legal advice and does not replace the buyer's own price research.

## Run it

```
uv sync
uv run pytest
node --test "site/*.test.js"

# build the data (first pull is slow; pages are cached in data/cache)
uv run python -m pncp_price.pipeline --since 2026-11-01 --until 2026-11-30 --out site/data

# evaluate against the labels
uv run python -m pncp_price.evaluate

# serve the site
python -m http.server 8000 -d site
```

Refresh (local, Windows): `scripts/refresh.ps1` re-runs the last 12 months with `--refresh-days 60` (cached pages for the trailing 60 days are re-fetched), commits `site/data` if it changed, and never pushes. It is a local script because it is unknown whether GitHub-hosted runners can reach gov.br.

Note: gov.br may block non-Brazilian IP addresses.

## Tech

Python 3.12, uv, httpx, polars, numpy; vanilla JS and static HTML; no paid APIs.
