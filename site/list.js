export const SORTS = {
  'data-desc': ['Mais recentes', (a, b) => b.date.localeCompare(a.date)],
  'data-asc': ['Mais antigas', (a, b) => a.date.localeCompare(b.date)],
  'preco-asc': ['Menor preço', (a, b) => a.price - b.price],
  'preco-desc': ['Maior preço', (a, b) => b.price - a.price],
};

export const sortRows = (rows, key) => [...rows].sort((SORTS[key] || SORTS['data-desc'])[1]);

// Clamp the page into range so a stale ?pagina= or a filter change never shows an empty page.
export function paginate(items, page, per) {
  const pages = Math.max(1, Math.ceil(items.length / per));
  const p = Math.min(Math.max(1, page | 0), pages);
  return { items: items.slice((p - 1) * per, p * per), page: p, pages };
}
