import { priceStats } from './stats.js';
import { search } from './search.js';
import { SORTS, sortRows, paginate } from './list.js';

const $ = (s) => document.querySelector(s);
const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const UNITS = { un: 'unidade', kg: 'kg', l: 'litro' };
const plural = (n) => `${n} ${n === 1 ? 'compra' : 'compras'}`;
const unitLabel = (b, label) => label || UNITS[b] || 'unidade';
const dateFmt = (d) => d.split('-').reverse().join('/');
const REPO = 'https://github.com/vinicius-carv/pncp-price-check';
const getJson = (p) => fetch(p).then((r) => { if (!r.ok) throw new Error(p); return r.json(); });

// Build DOM with textContent only (data comes from public sources: never innerHTML).
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}

// Prev/next pager; renders nothing when everything fits on one page.
function pager({ page, pages }, go) {
  if (pages <= 1) return '';
  const btn = (label, to, disabled) => el('button', { type: 'button', disabled, onclick: () => go(to) }, label);
  return el('nav', { className: 'pager', ariaLabel: 'Paginação' },
    btn('← Anterior', page - 1, page === 1), el('span', { className: 'meta' }, `Página ${page} de ${pages}`),
    btn('Próxima →', page + 1, page === pages));
}

function footer() {
  $('footer').append(el('p', {}, el('a', { href: 'como-calculamos.html' }, 'Como calculamos'), ' · ',
    el('a', { href: 'https://github.com/vinicius-carv/mcp-pncp-precos#readme' }, 'Usar com seu agente de IA (MCP)'), ' · ',
    el('a', { href: REPO }, 'GitHub')));
  return getJson('data/meta.json').then((m) => {
    $('footer p').prepend(`Dados gerados em ${new Date(m.generated_at).toLocaleString('pt-BR')}. `);
    return m;
  });
}

function home() {
  const q = $('#q'), ul = $('#results'), status = $('#status');
  const nav = el('div');
  ul.after(nav);
  let index = [], page = 1;
  const render = () => {
    ul.replaceChildren();
    nav.replaceChildren();
    if (!q.value.trim()) return (status.textContent = '');
    const hits = search(q.value, index);
    status.textContent = hits.length ? `${hits.length} item(ns) encontrado(s)` : 'Nenhum item encontrado';
    const pg = paginate(hits, page, 20);
    nav.append(pager(pg, (p) => { page = p; render(); q.scrollIntoView({ block: 'start' }); }));
    for (const e of pg.items) {
      ul.append(el('li', {}, el('a', { href: `item.html?id=${encodeURIComponent(e.id)}` },
        el('span', { className: 'ell', title: e.display_name }, e.display_name),
        el('span', { className: 'meta' }, `${e.median != null ? brl.format(e.median) : '—'} · ${plural(e.n)}`))));
    }
  };
  q.addEventListener('input', () => { page = 1; render(); });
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

function sourcesTable(rows, base, label, caption) {
  const unit = `por ${unitLabel(base, label)}`;
  const t = el('table');
  t.append(el('caption', { className: 'meta' }, caption),
    el('thead', {}, el('tr', {}, ...['Data', 'UF', 'Órgão', 'Descrição', `Preço ${unit}`, 'Fonte'].map((h, i) => el('th', { scope: 'col', className: i === 4 ? 'num' : '' }, h)))));
  const tb = el('tbody');
  for (const r of rows) {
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

// Sorted, paginated purchase list; `key` keeps its page in the URL.
function purchases(rows, g, st, key, caption, rerender) {
  const pg = paginate(sortRows(rows, st.ordem), st[key], 25);
  const go = (p) => { st[key] = p; rerender(); document.getElementById(key).scrollIntoView({ block: 'start' }); };
  return el('div', { id: key }, sourcesTable(pg.items, g.base_unit, g.unit_label, caption), pager(pg, go));
}

async function item() {
  const main = $('#item');
  const params = new URLSearchParams(location.search);
  const id = params.get('id');
  let g;
  try { g = await getJson(`data/groups/${encodeURIComponent(id)}.json`); }
  catch { return main.replaceChildren(el('p', {}, 'Item não encontrado. '), el('a', { href: 'index.html' }, 'Voltar à busca')); }
  document.title = `${g.display_name} — pesquisa de preços públicos`;

  const counts = {};
  for (const r of g.rows) if (r.uf) counts[r.uf] = (counts[r.uf] || 0) + 1;
  const ufs = Object.keys(counts).sort();
  const st = {
    uf: ufs.includes(params.get('uf')) ? params.get('uf') : '',
    ordem: SORTS[params.get('ordem')] ? params.get('ordem') : 'data-desc',
    pagina: +params.get('pagina') || 1, fora: 1,
  };
  const ufSel = el('select', { id: 'uf' }, el('option', { value: '' }, `Todos os estados (${g.rows.length})`),
    ...ufs.map((u) => el('option', { value: u }, `${u} (${counts[u]})`)));
  const sortSel = el('select', { id: 'ordem' }, ...Object.entries(SORTS).map(([k, [t]]) => el('option', { value: k }, t)));
  ufSel.value = st.uf;
  sortSel.value = st.ordem;
  const out = el('div');

  const draw = () => {
    const q = new URLSearchParams({ id });
    if (st.uf) q.set('uf', st.uf);
    if (st.ordem !== 'data-desc') q.set('ordem', st.ordem);
    if (st.pagina > 1) q.set('pagina', st.pagina);
    history.replaceState(null, '', `?${q}`);

    const rows = st.uf ? g.rows.filter((r) => r.uf === st.uf) : g.rows;
    const { box, s } = rangeBox(rows, g.base_unit, st.uf, g.unit_label);
    const parts = [];
    if (st.uf) { // national range next to the UF-specific one
      const nat = rangeBox(g.rows, g.base_unit, '', g.unit_label);
      parts.push(el('div', { className: 'ranges' }, el('section', {}, el('h2', {}, st.uf), box),
        el('section', {}, el('h2', {}, 'Brasil'), nat.box)));
    } else {
      parts.push(box);
    }
    const outSet = new Set(s ? s.outliers : []);
    const used = s ? rows.filter((_, i) => !outSet.has(i)) : rows;
    const outRows = rows.filter((_, i) => outSet.has(i));
    parts.push(el('h2', {}, `${s ? 'Compras usadas no cálculo' : 'Compras encontradas'} (${used.length})`),
      purchases(used, g, st, 'pagina', 'Compras de origem', draw));
    if (outRows.length) {
      parts.push(el('details', { className: 'outliers' },
        el('summary', {}, `Fora da faixa (${outRows.length}) — não usadas no cálculo`),
        el('p', { className: 'lead' }, 'Preços distantes dos demais. Conferir a descrição de cada compra.'),
        purchases(outRows, g, st, 'fora', 'Compras fora da faixa', draw)));
    }
    const open = out.querySelector('details.outliers')?.open;
    out.replaceChildren(...parts);
    if (open) out.querySelector('details.outliers').open = true;
  };
  ufSel.addEventListener('change', () => { st.uf = ufSel.value; st.pagina = st.fora = 1; draw(); });
  sortSel.addEventListener('change', () => { st.ordem = sortSel.value; st.pagina = st.fora = 1; draw(); });

  const h1 = el('h1', {}, el('span', { title: g.display_name }, g.display_name));
  if (g.uncertain) h1.append(' ', el('span', { className: 'badge' }, 'agrupamento incerto'));
  const unc = g.uncertain ? el('p', { className: 'note' }, 'As compras deste grupo podem misturar itens diferentes (as regras de agrupamento tiveram pouca confiança). Confira as descrições.') : '';
  const bar = el('div', { className: 'toolbar', role: 'group', ariaLabel: 'Filtrar e ordenar compras' },
    el('div', {}, el('label', { htmlFor: 'uf' }, 'Estado (UF)'), ufSel),
    el('div', {}, el('label', { htmlFor: 'ordem' }, 'Ordenar compras'), sortSel));
  main.replaceChildren(el('p', {}, el('a', { href: 'index.html' }, '← Nova busca')), h1, unc, bar, out);
  draw();
}

footer().then((m) => {
  const w = $('#window');
  if (w) w.textContent = `${dateFmt(m.window.since)} a ${dateFmt(m.window.until)}`;
}).catch(() => { const w = $('#window'); if (w) w.textContent = '(indisponível)'; });
if ($('#q')) home();
if ($('#item')) item();
