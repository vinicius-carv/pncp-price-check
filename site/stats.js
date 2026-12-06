// Mirror of src/pncp_price/stats.py: Tukey fences on log prices, linear (type 7) quantiles.
const quantile = (sorted, q) => {
  const h = (sorted.length - 1) * q;
  const lo = Math.floor(h);
  const hi = Math.min(lo + 1, sorted.length - 1);
  return sorted[lo] + (h - lo) * (sorted[hi] - sorted[lo]);
};
const sortAsc = (a) => [...a].sort((x, y) => x - y);

export function priceStats(prices) {
  if (prices.some((p) => !(p > 0))) throw new RangeError('prices must be positive');
  if (prices.length < 3) return null;
  const lg = prices.map(Math.log);
  const s = sortAsc(lg);
  const q1 = quantile(s, 0.25), q3 = quantile(s, 0.75);
  const fence = 1.5 * (q3 - q1);
  const kept = [], outliers = [];
  lg.forEach((v, i) => (v >= q1 - fence && v <= q3 + fence ? kept.push(prices[i]) : outliers.push(i)));
  if (kept.length < 3) return null;
  const k = sortAsc(kept);
  return { median: quantile(k, 0.5), p25: quantile(k, 0.25), p75: quantile(k, 0.75), n: k.length, outliers };
}
