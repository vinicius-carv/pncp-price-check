import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { priceStats } from './stats.js';

const cases = JSON.parse(readFileSync(new URL('../tests/fixtures/stats_cases.json', import.meta.url)));

cases.forEach(({ prices, expected }, i) => {
  test(`priceStats case ${i}`, () => {
    const s = priceStats(prices);
    if (expected === null) return assert.equal(s, null);
    for (const k of ['median', 'p25', 'p75']) assert.ok(Math.abs(s[k] - expected[k]) < 1e-9, k);
    assert.equal(s.n, expected.n);
    assert.deepEqual(s.outliers, expected.outliers);
  });
});

test('rejects non-positive prices like Python', () => {
  assert.throws(() => priceStats([1, 0, 3]), RangeError);
  assert.throws(() => priceStats([1, NaN, 3]), RangeError);
});
