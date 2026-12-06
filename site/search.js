export const norm = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

export function search(query, index) {
  const words = norm(query).split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return index
    .filter((e) => {
      const hay = norm([e.display_name, e.name, ...(e.synonyms || [])].join(' '));
      return words.every((w) => hay.includes(w));
    })
    .sort((a, b) => b.n - a.n);
}
