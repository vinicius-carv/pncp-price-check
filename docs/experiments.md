# Experiments

## Embedding merge for grouping (2026-12-06): no gain, removed

**What was tried.** After rule blocking (category + item + extracted price-moving attributes), rows inside each block were clustered on cosine similarity of `intfloat/multilingual-e5-small` embeddings:
- CPU, "query: " prefix, normalised vectors
- complete-linkage agglomerative clustering
- a similarity threshold swept from 0.80 to 0.97 in steps of 0.01

The goal was to split blocks that the rules left too coarse.

**Sweep** (pairwise scores on the 211 in-scope rows of `eval/labels.csv`). At 0.80, every block stays whole, which is the same as rules only.

| threshold | precision | recall | f1 |
|---|---|---|---|
| 0.80–0.87 | 0.988 | 0.865 | 0.922 |
| 0.88 | 0.987 | 0.822 | 0.897 |
| 0.89 | 0.987 | 0.822 | 0.897 |
| 0.90 | 0.986 | 0.756 | 0.856 |
| 0.91 | 0.984 | 0.665 | 0.794 |
| 0.92 | 0.983 | 0.647 | 0.781 |
| 0.93 | 0.979 | 0.505 | 0.667 |
| 0.94 | 0.984 | 0.440 | 0.608 |
| 0.95 | 0.980 | 0.353 | 0.519 |
| 0.96 | 0.972 | 0.251 | 0.399 |
| 0.97 | 0.968 | 0.222 | 0.361 |

**2-fold check.** The gold groups were split into halves (3 random seeds). The threshold was tuned on one half and scored on the other. Every fold picked 0.80, the no-op end of the sweep. Held-out precision was 0.987–1.000 and recall 0.819–0.934.

**Why it added nothing.** The rows that must stay apart differ in one attribute word inside otherwise identical text. e5-small cannot see that difference: "açúcar tipo refinado, coloração branca" and "açúcar tipo cristal, coloração branca" score 0.97 cosine. Rows that belong together but carry long free-text tails can score lower than that. Raising the threshold therefore removes true pairs much faster than false ones, and precision never improves.

**Decision.** Grouping uses only the explicit attribute rules in `src/pncp_price/group.py`. The embedding code, the threshold config and the sentence-transformers/torch dependencies were removed. This should be revisited only with a label set that has same-block false merges the rules cannot express.

Caveat: the attribute rules themselves were written while looking at the same labels, so the reported scores are in-sample.
