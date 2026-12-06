import { priceStats } from './stats.js';
import { search } from './search.js';

const $ = (s) => document.querySelector(s);
const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const UNITS = { un: 'unidade', kg: 'kg', l: 'litro' };
const plural = (n) => `${n} ${n === 1 ? 'compra' : 'compras'}`;
const unitLabel = (b, label) => label || UNITS[b] || 'unidade';
const dateFmt = (d) => d.split('-').reverse().join('/');
const getJson = (p) => fetch(p).then((r) => { if (!r.ok) throw new Error(p); return r.json(); });

// Build DOM with textContent only (data comes from public sources: never innerHTML).
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}

function footer() {
  $('footer').append(el('p', {}, el('a', { href: 'como-calculamos.html' }, 'Como calculamos'), ' · ',
    el('a', { href: 'https://github.com/vinicius-carv/pncp-price-check' }, 'GitHub')));
  return getJson('data/meta.json').then((m) => {
    $('footer p').prepend(`Dados gerados em ${new Date(m.generated_at).toLocaleString('pt-BR')}. `);
    return m;
  });
}

function home() {
  const q = $('#q'), ul = $('#results'), status = $('#status');
  let index = [];
  const render = () => {
    ul.replaceChildren();
    if (!q.value.trim()) return (status.textContent = '');
    const hits = search(q.value, index);
    status.textContent = hits.length ? `${hits.length} item(ns) encontrado(s)` : 'Nenhum item encontrado';
    for (const e of hits.slice(0, 50)) {
      ul.append(el('li', {}, el('a', { href: `item.html?id=${encodeURIComponent(e.id)}` },
        el('span', { className: 'ell', title: e.display_name }, e.display_name),
        el('span', { className: 'meta' }, `${e.median != null ? brl.format(e.median) : '—'} · ${plural(e.n)}`))));
    }
  };
  q.addEventListener('input', render);
  getJson('data/index.json').then((i) => { index = i; render(); }).catch(() => (status.textContent = 'Erro ao carregar os dados.'));
}

function rangeBox(rows, base, uf, label) {
  const s = priceStats(rows.map((r) => r.price));
  const unit = `por ${unitLabel(base, label)}`;
  const box = el('div', { className: 'range' });
  if (!s) {
    box.append(el('p', { className: 'note' }, `dados insuficientes${uf ? ` para ${uf}` : ''} (mínimo de 3 compras)`));
    return { box, s };
  }
  const dates = rows.filter((_, i) => !s.outliers.includes(i)).map((r) => r.date).sort();
  box.append(
    el('div', { className: 'big' }, `${brl.format(s.median)} `, el('small', {}, `${unit} (mediana)`)),
    el('div', {}, `Faixa P25–P75: ${brl.format(s.p25)} a ${brl.format(s.p75)} ${unit}`),
    el('div', { className: 'meta' }, `${plural(s.n)} · ${dateFmt(dates[0])} a ${dateFmt(dates.at(-1))}`));
  return { box, s };
}

function link(r) {
  const a = el('a', { href: r.pncp_url, target: '_blank', rel: 'noopener' }, 'ver no PNCP');
  a.setAttribute('aria-label', `ver no PNCP: ${r.agency || 'órgão não informado'}, ${dateFmt(r.date)}`);
  return a;
}

function sourcesTable(rows, base, label) {
  const unit = `por ${unitLabel(base, label)}`;
  const t = el('table');
  t.append(el('caption', { className: 'meta' }, 'Compras de origem'),
    el('thead', {}, el('tr', {}, ...['Data', 'UF', 'Órgão', 'Descrição', `Preço ${unit}`, 'Fonte'].map((h, i) => el('th', { scope: 'col', className: i === 4 ? 'num' : '' }, h)))));
  const tb = el('tbody');
  for (const r of [...rows].sort((a, b) => b.date.localeCompare(a.date))) {
    const text = r.description || '';
    const long = text.length > 120;
    const desc = long
      ? el('details', {}, el('summary', {}, text.slice(0, 120) + '…'), el('div', {}, text))
      : text || '—';
    tb.append(el('tr', {}, el('td', {}, dateFmt(r.date)), el('td', {}, r.uf || '—'), el('td', {}, r.agency || '—'),
      el('td', { className: 'desc' }, desc), el('td', { className: 'num' }, brl.format(r.price)),
      el('td', {}, link(r))));
  }
  t.append(tb);
  return el('div', { className: 'tablewrap' }, t);
}

async function item() {
  const main = $('#item');
  const id = new URLSearchParams(location.search).get('id');
  let g;
  try { g = await getJson(`data/groups/${encodeURIComponent(id)}.json`); }
  catch { return main.replaceChildren(el('p', {}, 'Item não encontrado. '), el('a', { href: 'index.html' }, 'Voltar à busca')); }
  document.title = `${g.display_name} — pesquisa de preços públicos`;

  const ufs = [...new Set(g.rows.map((r) => r.uf).filter(Boolean))].sort();
  const sel = el('select', { id: 'uf' }, el('option', { value: '' }, 'Brasil'), ...ufs.map((u) => el('option', { value: u }, u)));
  const out = el('div');
  const draw = () => {
    const uf = sel.value;
    const rows = uf ? g.rows.filter((r) => r.uf === uf) : g.rows;
    const { box, s } = rangeBox(rows, g.base_unit, uf, g.unit_label);
    const parts = [];
    if (uf) { // national range first, then the UF-specific one
      const nat = rangeBox(g.rows, g.base_unit, '', g.unit_label);
      parts.push(el('h2', {}, 'Brasil'), nat.box, el('h2', {}, uf), box);
    } else {
      parts.push(box);
    }
    const outSet = new Set(s ? s.outliers : []);
    const outRows = rows.filter((_, i) => outSet.has(i));
    if (outRows.length) {
      parts.push(el('h2', {}, 'Fora da faixa'),
        el('p', { className: 'lead' }, 'Preços distantes dos demais, não usados no cálculo da faixa. Conferir a descrição de cada compra.'),
        sourcesTable(outRows, g.base_unit, g.unit_label));
    }
    parts.push(el('h2', {}, s ? 'Compras usadas no cálculo' : 'Compras encontradas'),
      sourcesTable(s ? rows.filter((_, i) => !outSet.has(i)) : rows, g.base_unit, g.unit_label));
    out.replaceChildren(...parts);
  };
  sel.addEventListener('change', draw);

  const h1 = el('h1', {}, el('span', { title: g.display_name }, g.display_name));
  if (g.uncertain) h1.append(' ', el('span', { className: 'badge' }, 'agrupamento incerto'));
  const unc = g.uncertain ? el('p', { className: 'note' }, 'As compras deste grupo podem misturar itens diferentes (as regras de agrupamento tiveram pouca confiança). Confira as descrições.') : '';
  main.replaceChildren(el('p', {}, el('a', { href: 'index.html' }, '← Nova busca')), h1, unc,
    el('label', { htmlFor: 'uf' }, 'Estado (UF)'), sel, out);
  draw();
}

footer().then((m) => {
  const w = $('#window');
  if (w) w.textContent = `${dateFmt(m.window.since)} a ${dateFmt(m.window.until)}`;
}).catch(() => { const w = $('#window'); if (w) w.textContent = '(indisponível)'; });
if ($('#q')) home();
if ($('#item')) item();
