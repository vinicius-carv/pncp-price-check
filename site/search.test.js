import { test } from 'node:test';
import assert from 'node:assert/strict';
import { search } from './search.js';

const idx = [
  { id: 'a', name: 'cafe torrado moido', display_name: 'Café torrado', synonyms: [], n: 5 },
  { id: 'b', name: 'caneta esferografica azul', display_name: 'caneta esferográfica azul', synonyms: ['esferografica'], n: 9 },
  { id: 'c', name: 'caneta marca texto', display_name: 'Caneta marca-texto', synonyms: [], n: 20 },
];

test('accent-insensitive', () => assert.equal(search('cafe', idx)[0].id, 'a'));
test('case-insensitive', () => assert.equal(search('CANETA', idx).find((e) => e.id === 'b').id, 'b'));
test('AND of words, ranked by n desc', () => {
  assert.deepEqual(search('caneta', idx).map((e) => e.id), ['c', 'b']);
  assert.deepEqual(search('caneta azul', idx).map((e) => e.id), ['b']);
});
test('synonyms searched', () => assert.equal(search('esferográfica', idx).length, 1));
test('no match', () => assert.deepEqual(search('xyz', idx), []));
