import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sortRows, paginate } from './list.js';

const rows = [
  { date: '2026-01-02', price: 5 },
  { date: '2026-03-01', price: 1 },
  { date: '2025-12-31', price: 9 },
];

test('sorts by date and price', () => {
  assert.deepEqual(sortRows(rows, 'data-desc').map((r) => r.price), [1, 5, 9]);
  assert.deepEqual(sortRows(rows, 'data-asc').map((r) => r.price), [9, 5, 1]);
  assert.deepEqual(sortRows(rows, 'preco-asc').map((r) => r.price), [1, 5, 9]);
  assert.deepEqual(sortRows(rows, 'preco-desc').map((r) => r.price), [9, 5, 1]);
  assert.deepEqual(sortRows(rows, 'bogus'), sortRows(rows, 'data-desc'));
  assert.equal(rows[0].price, 5, 'input not mutated');
});

test('paginates and clamps', () => {
  const a = Array.from({ length: 51 }, (_, i) => i);
  assert.deepEqual(paginate(a, 1, 25), { items: a.slice(0, 25), page: 1, pages: 3 });
  assert.deepEqual(paginate(a, 3, 25).items, [50]);
  assert.equal(paginate(a, 99, 25).page, 3);
  assert.equal(paginate(a, 0, 25).page, 1);
  assert.deepEqual(paginate([], 1, 25), { items: [], page: 1, pages: 1 });
});
