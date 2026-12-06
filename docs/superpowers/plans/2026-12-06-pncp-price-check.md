# pncp-price-check Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A static pt-BR site where public buyers search a common good and get a defensible, source-linked reference price (national + per-UF) built from PNCP purchase results.

**Architecture:** A Python batch pipeline (ingest → filter → normalise units → group → export) writes a static JSON index; a vanilla-JS static site searches it and computes ranges in the browser. Grouping is scored in CI against an owner-reviewed label set with a precision-first gate.

**Tech Stack:** Python 3.12, uv, httpx, polars, sentence-transformers (`intfloat/multilingual-e5-small`, CPU), pytest; vanilla HTML/CSS/JS tested with `node --test`; GitHub Actions; Vercel.

**Spec:** `docs/superpowers/specs/2026-12-06-pncp-price-check-design.md`

## Global Constraints

- Only common goods; v1 categories: `escritorio`, `limpeza`, `perifericos_ti`, `copa` (coffee/water/sugar). Adding a category = editing `categories.toml`, no code.
- Window: last 12 months of PNCP purchase results.
- Minimum purchases to show a range: 3. Below that: `dados insuficientes` (per UF: `dados insuficientes para <UF>`).
- Outliers: Tukey fences, 1.5 × IQR, on log unit price; listed separately, never hidden.
- Quantiles: linear interpolation (numpy/polars default, "type 7") in both Python and JS.
- Grouping gate: pairwise precision ≥ 0.95 AND recall > exact-match baseline.
- Rows whose unit can't be parsed are excluded and counted; never guessed.
- No accusatory copy: never "suspeito", "superfaturado", or rankings of agencies/suppliers. Outliers = "fora da faixa".
- Every figure traceable: each source row keeps its PNCP link.
- UI text pt-BR; README English-first with a pt-BR line.
- No paid APIs. CI never calls PNCP (uses cached fixtures).
- Git identity `vinicius-carv <valves8956@gmail.com>`; never push or deploy without the owner's yes in-session.

## Review Focus

1. PNCP fails mid-run (timeout, 5xx, empty page) → the run resumes from the on-disk cache without re-fetching done pages, and doesn't write a half index. Test in Task 2.
2. Price recorded per box but unit says "UN" (or zero/negative price) → row excluded via sanity bounds per category, not skewing the range. Test in Task 4.
3. Search typed without accents / different case ("cafe", "CANETA") → still finds "café", "caneta". Test in Task 9.
4. UF filter with < 3 purchases → shows `dados insuficientes para <UF>` next to the national range. Test in Task 9.
5. Group with a single outlier-heavy distribution (all identical prices, IQR = 0) → no division/log errors, no row flagged as outlier just for being equal. Test in Task 7.

---

### Task 1: Recon (needs the owner: VPN off)

**Files:**
- Create: `docs/recon.md`
- Create: `tests/fixtures/pncp/*.json` (small real samples)

**Interfaces:**
- Produces: confirmed endpoint paths, pagination params, item fields (description, unit, quantity, unit price, CATMAT code if any, UF, agency, PNCP link), rate-limit behaviour; reachability verdict for (a) owner's machine without VPN and (b) a GitHub-hosted runner.

- [ ] **Step 1:** Ask the owner to turn the VPN off. Call `GET https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao` for a 1-day window, then the items and item-results endpoints for 2–3 purchases (see Swagger at `/api/consulta/swagger-ui/index.html`). Save raw responses as fixtures.
- [ ] **Step 2:** Check whether item records carry a catalogue code (CATMAT) usable for category filtering; record the answer.
- [ ] **Step 3:** Add a one-off `workflow_dispatch` workflow that curls the same endpoint from a GitHub runner; record the HTTP status. (Push needs the owner's yes; if declined, record "unknown → local refresh".)
- [ ] **Step 4:** Verify the 3-price minimum in IN SEGES/ME 65/2021 and note the article in `docs/recon.md`.
- [ ] **Step 5:** Write `docs/recon.md` (endpoints, fields, CATMAT verdict, reachability verdicts, IN 65 reference). Commit.

### Task 2: Project scaffold + cached ingest client

**Files:**
- Create: `pyproject.toml`, `src/pncp_price/__init__.py`, `src/pncp_price/ingest.py`
- Test: `tests/test_ingest.py`

**Interfaces:**
- Consumes: endpoint shapes from `docs/recon.md`.
- Produces: `fetch_results(start: date, end: date, cache_dir: Path, client: httpx.Client | None = None) -> pl.DataFrame` with columns `row_id, description, unit, quantity, unit_price, catmat (nullable), uf, agency, purchase_date, pncp_url`.

- [ ] **Step 1:** `uv init`-style `pyproject.toml` (src layout, deps above, pytest). Write tests with `httpx.MockTransport` serving Task 1 fixtures:
  - `test_maps_fields` — one fixture page → DataFrame with the exact columns above and the fixture's values.
  - `test_uses_cache` — second call with a transport that raises → same DataFrame (served from `cache_dir`).
  - `test_resume_after_failure` — transport fails on page 3 → `fetch_results` raises; rerun with a healthy transport fetches only pages ≥ 3 (count requests).
- [ ] **Step 2:** Run `uv run pytest tests/test_ingest.py -v` → FAIL.
- [ ] **Step 3:** Implement: one cache file per (endpoint, params) under `cache_dir`, written only after a full successful response; polite delay between requests (value from recon, default 0.5 s); retries 3× with backoff on 5xx/timeout.
- [ ] **Step 4:** Run tests → PASS. Commit.

### Task 3: Categories + text normalisation

**Files:**
- Create: `categories.toml`, `src/pncp_price/normalize.py`
- Test: `tests/test_normalize.py`

**Interfaces:**
- Produces: `normalize_text(s: str) -> str`; `assign_category(description: str, catmat: str | None, categories: dict) -> str | None`; `load_categories(path: Path) -> dict`.
- `categories.toml` per category: `catmat_prefixes` (if recon found CATMAT, else empty), `keywords`, `exclude_keywords`, `base_unit` per item type, `price_bounds` (min/max plausible unit price in BRL per base unit), `abbreviations`.

- [ ] **Step 1:** Tests:
  - `normalize_text("CANETA ESF. Azul, cx c/50") == "caneta esferografica azul caixa com 50"`
  - `normalize_text("Café   torrado")  == "cafe torrado"`
  - `assign_category("caneta esferografica azul", None, cats) == "escritorio"`; `"servico de limpeza predial"` → `None` (service excluded by `exclude_keywords`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement (unicodedata NFKD for accents; abbreviations from `categories.toml`). **Step 4:** Run → PASS. Commit.

### Task 4: Unit parsing to a base unit

**Files:**
- Create: `src/pncp_price/units.py`
- Test: `tests/test_units.py`

**Interfaces:**
- Produces: `@dataclass UnitParse(base_unit: str, factor: float)`; `parse_unit(description: str, unit: str, item_type_base_unit: str) -> UnitParse | None`; `to_base_price(row, categories) -> float | None` (unit_price / factor, then `price_bounds` check; `None` = excluded).

- [ ] **Step 1:** Tests:
  - `parse_unit("caneta ... caixa com 50", "CX", "un") == UnitParse("un", 50)`
  - `parse_unit("cafe torrado moido pacote 500g", "PCT", "kg") == UnitParse("kg", 0.5)`
  - `parse_unit("agua mineral 20 litros", "UN", "l") == UnitParse("l", 20)`
  - `parse_unit("caneta azul", "UN", "un") == UnitParse("un", 1)`
  - `parse_unit("kit diverso", "KIT", "un") is None`
  - Review Focus 2: `to_base_price` with unit "UN" but price 89.90 for a pen (above `price_bounds`) → `None`; price `0` or negative → `None`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement with regexes for `c/N`, `com N`, `N un`, `Ng|kg|ml|l`. **Step 4:** Run → PASS. Commit.

### Task 5: Label set (blocking owner review)

**Files:**
- Create: `eval/guidelines.md`, `eval/sample.py`, `eval/labels.csv`

**Interfaces:**
- Consumes: Tasks 2–4 on the real 12-month pull (or the largest pull recon allows).
- Produces: `eval/labels.csv` columns `row_id, category, description, gold_group`, ~300 rows, frozen.

- [ ] **Step 1:** Write `eval/guidelines.md`: "same item" = a buyer could accept either against one purchase spec; same item type + price-moving attributes (colour, tip/size, capacity, pack-normalised quantity, original vs compatible toner/ink); brand/model ignored unless the category says otherwise; one section per category with examples.
- [ ] **Step 2:** `eval/sample.py`: stratified sample of ~75 rows per category, seed 42, biased toward descriptions that share words (so the set contains hard cases). Write `eval/labels.csv` with `gold_group` drafted by Claude per the guidelines.
- [ ] **Step 3:** **Stop.** Ask the owner to review and correct `eval/labels.csv` (as a sheet). Do not start Task 6 until they confirm.
- [ ] **Step 4:** Commit the owner-reviewed file with message `eval: freeze owner-reviewed labels`. Labels are not edited after this except for owner-requested corrections, recorded in the commit message.

### Task 6: Eval harness + baseline + CI gate

**Files:**
- Create: `src/pncp_price/evaluate.py`, `.github/workflows/ci.yml`
- Test: `tests/test_evaluate.py`

**Interfaces:**
- Produces: `@dataclass Scores(precision: float, recall: float, f1: float)`; `pairwise_scores(pred: dict[str, str], gold: dict[str, str]) -> Scores` (row_id → group); `baseline_groups(df: pl.DataFrame) -> dict[str, str]` (exact match on `normalize_text` + category); CLI `python -m pncp_price.evaluate` prints a table (baseline vs pipeline) and exits 1 if pipeline precision < 0.95 or recall ≤ baseline recall.

- [ ] **Step 1:** Tests: a 4-row toy where gold = {a,b} {c,d} and pred = {a,b,c} {d} → precision 1/3, recall 1/2; identical pred/gold → 1.0/1.0/1.0; all singletons → precision defined as 1.0, recall 0.0.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. CI workflow: `uv sync`, `uv run pytest`, `uv run python -m pncp_price.evaluate` on cached data only, plus `node --test site/`. **Step 4:** Run → PASS. Commit.

### Task 7: Grouping (rules + embeddings) and Python stats

**Files:**
- Create: `src/pncp_price/group.py`, `src/pncp_price/stats.py`, `tests/fixtures/stats_cases.json`
- Test: `tests/test_group.py`, `tests/test_stats.py`

**Interfaces:**
- Produces: `group_items(df: pl.DataFrame, threshold: float) -> pl.DataFrame` adding `group_id, canonical_name, uncertain: bool`; `price_stats(prices: list[float]) -> Stats | None` with `Stats(median, p25, p75, n, outliers: list[int])` (`outliers` = indexes into input; median/p25/p75/n computed on the kept prices); `None` if fewer than 3 prices remain after removing outliers.
- `stats_cases.json`: list of `{prices, expected}` shared with Task 9's JS tests.

- [ ] **Step 1:** Stats tests from `stats_cases.json`: `[10,11,12,13,100]` → index 4 flagged, median 11.5, n 4 (fences on log price; compute all expected values once with numpy linear quantiles and commit them in the fixture); `[5,5,5,5]` → no outliers, median 5 (Review Focus 5); `[1,2]` → `None`.
- [ ] **Step 2:** Grouping tests: two descriptions differing only in abbreviations → same group; "caneta azul" vs "caneta preta" → different groups (colour rule blocks merge); "toner original hp 85a" vs "toner compativel hp 85a" → different groups; rows whose best-match similarity is within 0.03 of `threshold` → `uncertain = True`.
- [ ] **Step 3:** Run → FAIL. **Step 4:** Implement: block by category + extracted attributes (colour, size, capacity, original/compatible); within a block, agglomerative merge on cosine similarity of `multilingual-e5-small` embeddings ("query: " prefix) above `threshold`; canonical name = most frequent normalised description in the group. Embeddings cached to disk keyed by text hash.
- [ ] **Step 5:** Tune `threshold` on `eval/labels.csv`: pick the value with the highest recall subject to precision ≥ 0.95; store it in `categories.toml` as `[grouping] threshold`. Run `python -m pncp_price.evaluate` → exit 0. Run tests → PASS. Commit with the scores in the message.

### Task 8: Export static index

**Files:**
- Create: `src/pncp_price/export.py`, `src/pncp_price/pipeline.py`
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: Tasks 2–7.
- Produces: `site/data/index.json` = `[{id, name, synonyms: [str], category, median, n, uncertain}]`; `site/data/groups/<id>.json` = `{id, name, category, base_unit, uncertain, rows: [{price, uf, agency, date, description, pncp_url}], excluded_unparsed: int}`. `python -m pncp_price.pipeline --since <date> --out site/data` runs everything and writes to a temp dir, swapping it in only on success (Review Focus 1).
- [ ] **Step 1:** Tests: export of a 2-group toy frame → files with exactly these keys; a group with n < 3 still exported with `median: null`; pipeline failure mid-run leaves the previous `site/data` untouched.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. Run the real pipeline on cached data; commit code + generated `site/data`.

### Task 9: Static site (pt-BR)

**Files:**
- Create: `site/index.html`, `site/item.html`, `site/app.js`, `site/stats.js`, `site/search.js`, `site/style.css`, `site/como-calculamos.html`
- Test: `site/stats.test.js`, `site/search.test.js`

**Interfaces:**
- Consumes: Task 8 JSON; `tests/fixtures/stats_cases.json`.
- Produces: `priceStats(prices: number[]) -> {median, p25, p75, n, outliers} | null` (same contract as Python); `search(query: string, index) -> entry[]`.

- [ ] **Step 1:** JS tests: `priceStats` matches every case in `stats_cases.json` to 1e-9; `search("cafe", idx)` finds "Café torrado"; `search("CANETA", idx)` finds "caneta esferográfica azul" (Review Focus 3); no match → `[]`.
- [ ] **Step 2:** Run `node --test site/` → FAIL. **Step 3:** Implement. Pages: search box + results (name, national median, n); item page with national range (median, P25–P75, n, dates), UF `<select>` recomputing from `rows`, "fora da faixa" section, sources table with PNCP links, `agrupamento incerto` badge when `uncertain`, link to "Como calculamos". UF with < 3 rows → `dados insuficientes para <UF>` beside the national range (Review Focus 4). No accusatory wording.
- [ ] **Step 4:** Run tests → PASS. Serve `site/` locally, check search → item → UF filter in the browser preview, screenshot. Commit.

### Task 10: Refresh, README, deploy

**Files:**
- Create: `.github/workflows/refresh.yml` (only if recon says a GitHub runner reaches PNCP) or `scripts/refresh.ps1`; `README.md`; `vercel.json` (static, output `site/`)

- [ ] **Step 1:** Refresh: if reachable from GitHub → weekly `schedule` workflow running the pipeline and committing `site/data` when changed; else `scripts/refresh.ps1` that runs the pipeline locally and commits. Document which in README.
- [ ] **Step 2:** README (English, pt-BR line): problem (art. 23 price research), demo link, screenshot, how it works (pipeline diagram), eval table (baseline vs pipeline precision/recall/F1, unit-parse coverage), limits (common goods only, data up to a week old, PNCP quirks), how to run.
- [ ] **Step 3:** Ask the owner before: creating the GitHub repo, pushing, and deploying to Vercel. Then deploy and verify the live URL loads search + an item page.
- [ ] **Step 4:** Commit. After ship (owner's yes): add the project to the portfolio Projects section and profile README.
