# pncp-price-check — design

Date: 2026-12-06 · Status: draft, awaiting approval

## Intent

A price-research tool for Brazilian public buyers. Lei 14.133/2021 (art. 23) requires agencies to research market prices before a purchase; today buyers do it by hand. The tool lets a buyer search a common good and get a **defensible reference price** built from real, recent public purchases published on PNCP, with every number traceable to its source purchases so it can be cited.

Why it exists (the owner's goal): a portfolio project showing the owner **treats messy real data effectively to build a new solution**. The data-handling work (normalising free-text descriptions and mixed units, grouping identical items, measuring that grouping) is the point; the tool is how it becomes visible and useful.

Audience of the repo: international remote roles and Brazilian companies → README English-first with a pt-BR line. Audience of the app: Brazilian public buyers → UI in pt-BR.

## Goals

- Search a common good → see median, interquartile range (P25–P75), number of purchases, date range.
- Outliers removed from the range and shown separately (not hidden).
- Every figure links to its source PNCP purchases (agency, date, description, unit, unit price, link to the purchase on pncp.gov.br).
- Grouping quality measured against a hand-labelled set, reported in the README, with a baseline to beat.
- Live demo URL.

## Non-goals (v1)

- Services, medicines (Banco de Preços em Saúde already covers them), construction, engineering.
- User accounts, saved searches, export to PDF.
- Real-time data.
- Any categories beyond the v1 set below.

## Anti-goals

- **Accusing anyone.** No "suspicious", "overpriced" or agency rankings. Outliers are described neutrally ("fora da faixa", "outside the range") and only to explain why they're excluded.
- **Silent wrong groups.** A wrong price range presented confidently is worse than "not enough data". When grouping or unit conversion is uncertain, say so or leave the item out.
- **Untraceable numbers.** No figure without its source purchases.

## Scope: v1 categories

Common goods only, about 3–5 categories: office supplies, cleaning products, IT peripherals (mouse, keyboard, toner…), coffee/water/sugar. Built so that adding a category is configuration, not new code.

## Approach (chosen: A)

| | Approach | Trade-off |
|---|---|---|
| **A ✅** | **Weekly batch pipeline (Python) → precomputed index → static site** | Data up to a week old (fine for price research). Site never depends on PNCP being up or reachable. Grouping can be evaluated offline. |
| B | Live queries: each search hits the PNCP API and groups on the fly | Always fresh, but slow, breaks when PNCP is flaky/blocks, grouping can't be evaluated. |
| C | Notebook report only | Cheapest, but a report, not a tool: misses the goal. |

The owner picked A.

## Design

### 1. Ingest
- Source: PNCP public consultation API (`pncp.gov.br/api/consulta`, Swagger at `/api/consulta/swagger-ui`) — purchases, their items, and item results (homologated value, supplier, quantity). Compras.gov.br open-data API (`dadosabertos.compras.gov.br`) is the fallback/complement.
- Window: about the last 12 months.
- Raw responses cached on disk (so reruns and evals don't re-hit the API) and a polite rate limit.
- Filter to v1 categories: by catalogue code (CATMAT) if PNCP items carry one, else by keyword/description rules per category. Builder confirms which in recon.

### 2. Normalise
- Text: lowercase, strip accents, expand common abbreviations ("esf." → "esferografica", "cx" → "caixa"), remove noise.
- Units: convert to a base unit per item type (e.g. "cx c/50" pen → price per pen; "pct 500g" coffee → price per kg). If the unit can't be parsed confidently, the row is excluded and counted, never guessed.

### 3. Group
- Rules first (normalised name + key attributes like colour, size, capacity), then text embeddings to merge variants. Embedding model: a small local multilingual sentence-transformers model, so it runs on CPU in CI with no API cost.
- Each group gets a canonical name and its synonyms (for search).

### 4. Price stats per group
- Median, P25, P75, n, min/max date.
- Outliers: Tukey fences (1.5 × IQR) on **log** unit price (prices are skewed); listed separately.
- Minimum purchases to show a range: 3 (matches the 3-price minimum in IN SEGES/ME 65/2021 — builder verifies the rule). Below that: "dados insuficientes".

### 5. Evaluate
- Hand-labelled set of ~300 item descriptions from the v1 categories, each assigned to its true group. **Owner's decision:** Claude drafts the labels (following the per-category guidelines), the owner reviews and corrects them in a simple sheet before any tuning; the plan includes this review as a blocking step. Labels are frozen before the merge threshold is tuned.
- Metric: pairwise (or B-cubed) precision/recall/F1 of the grouping, plus unit-parse coverage (% rows kept).
- Baseline: exact match on normalised description. The numbers go in the README.
- **Ship rule (precision first, per the "silent wrong groups" anti-goal):** pairwise precision ≥ 0.95 is a hard floor; within that floor, maximise recall. Merge threshold is tuned for this, and the CI gate checks the precision floor plus "recall above baseline". Groups whose members sit close to the threshold are flagged in the UI ("agrupamento incerto") rather than shown as confidently as the rest.
- **Definition of "same item":** two descriptions are the same item when a buyer could accept either against the same purchase spec: same item type and same spec attributes that move price (colour, tip/size, capacity, pack-normalised quantity, original vs compatible for toner/ink). Brand and model are ignored unless the category's rules say otherwise. Labelling guidelines per category spell this out before labelling starts.
- Eval runs in CI against the labelled set (cached data, no network), like doc-extract's eval gate.

### 6. Output and site
- Pipeline writes a small static index: one search index (group names + synonyms + headline stats) and one JSON per group (stats + source purchases + outliers).
- Static site, pt-BR, searched in the browser: no backend, no database. Hosted on Vercel like the owner's other projects.
- Page per item: price range, n, date range, outliers section, source purchases table with links to pncp.gov.br, a "como calculamos" explanation.
- **State filter (owner's decision):** national range by default; a UF filter recomputes median/P25/P75/outliers in the browser from the group's source rows (so each per-group JSON carries the rows with their UF). If the filtered set has fewer than 3 purchases, show "dados insuficientes para <UF>" next to the national range instead of a range. Stats then exist in Python (pipeline) and JS (browser): a shared fixture test checks both give identical results, or the builder simplifies by computing all ranges in the browser.

### 7. Refresh
- Weekly. **Constraint:** gov.br services often refuse non-Brazilian IPs (DOU does; a PNCP test call from the owner's machine timed out while their VPN exits in Mexico). GitHub-hosted runners are in the US, so a scheduled GitHub Action may not reach PNCP. Builder verifies reachability (VPN off, and from a GitHub runner) before choosing: scheduled Action if reachable, otherwise a local refresh script the owner runs, with the index committed. CI (tests + eval) never needs PNCP.

## Constraints

- Python for the data side (owner's call via Claude: data audience expects it; broadens a Java/TS portfolio).
- No paid APIs. Must run on a laptop and in free CI.
- Public data only; supplier names and CNPJs are public in PNCP, but the UI focuses on prices, not on ranking suppliers or agencies.
- Repo at `C:\Users\vinic\Documents\projects\pncp-price-check`, public on GitHub when shipped (push only with the owner's yes). Then added to the portfolio Projects section and profile README.

## Calls made by Claude (owner can override)

- Repo/project name `pncp-price-check`.
- Python + Polars/DuckDB; local sentence-transformers embeddings.
- Static site with a JSON index instead of DuckDB-WASM or a framework.
- Tukey fences on log price; minimum n = 3.
- Grouping ship rule: precision ≥ 0.95 floor, then maximise recall; uncertain groups flagged.
- "Same item" = interchangeable against one purchase spec; brand ignored; original vs compatible toner kept apart.
- 12-month window; ~300 labelled items.

## Left to the builder

- Exact PNCP endpoints, pagination and rate limits.
- CATMAT vs keyword filtering, after recon.
- Exact categories inside the "common goods" set and their unit rules.
- Embedding model choice and merge threshold (tuned on the labelled set).
- Frontend details (search matching, layout), within the anti-goals above.
- Refresh mechanism, per the reachability check.
