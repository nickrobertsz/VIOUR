// Charts as SVG text. Pure functions: they never touch the page.
export const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
export const fmt = v => {
  if (v == null || Number.isNaN(v)) return '–';
  const a = Math.abs(v), cut = s => s.includes('.') ? s.replace(/\.?0+$/, '') : s;
  return a >= 1e6 ? cut((v / 1e6).toFixed(1)) + 'M' : a >= 1e4 ? cut((v / 1e3).toFixed(1)) + 'K' : a >= 100 ? v.toFixed(0) : cut(v.toFixed(a >= 1 ? 2 : 3));
};
export const ticks = (lo, hi, n = 5) => {
  if (hi <= lo) return [lo];
  const p = 10 ** Math.floor(Math.log10((hi - lo) / n)), step = p * [1, 2, 5, 10].find(m => (hi - lo) / (p * m) <= n), out = [];
  for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) out.push(Number((i * step).toPrecision(12)) || 0);
  return out;
};
const root = (w, h, label, body) => `<svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(label)}">${body}</svg>`;
const empty = (w, label) => root(w, 80, label, `<text class="tick" x="${w / 2}" y="44" text-anchor="middle">No measurements yet</text>`);
export function line({ series, xLabel = '', yLabel = '', w = 640, h = 280, zero = false, mark = null }) {
  const all = series.flatMap(s => s.points), label = `${yLabel} by ${xLabel}`; if (!all.length) return empty(w, label);
  const L = 56, R = w - 16, T = 16, B = h - 44, xs = all.map(p => p[0]), ys = all.map(p => p[1]).concat(mark ? [mark.y] : []);
  const x0 = Math.min(...xs), xr = Math.max(...xs) - x0 || 1, y0 = zero ? Math.min(0, ...ys) : Math.min(...ys), yr = (Math.max(...ys) - y0) * 1.05 || 1;
  const X = x => (L + (x - x0) / xr * (R - L)).toFixed(1), Y = y => (B - (y - y0) / yr * (B - T)).toFixed(1); let o = '';
  for (const t of ticks(y0, y0 + yr)) o += `<line class="grid" x1="${L}" x2="${R}" y1="${Y(t)}" y2="${Y(t)}"/><text class="tick" x="${L - 8}" y="${+Y(t) + 4}" text-anchor="end">${fmt(t)}</text>`;
  for (const t of ticks(x0, x0 + xr)) o += `<text class="tick" x="${X(t)}" y="${B + 18}" text-anchor="middle">${fmt(t)}</text>`;
  o += `<text class="axis" x="${(L + R) / 2}" y="${h - 6}" text-anchor="middle">${esc(xLabel)}</text><text class="axis" x="4" y="11">${esc(yLabel)}</text>`;
  if (mark) o += `<line class="ref" x1="${L}" x2="${R}" y1="${Y(mark.y)}" y2="${Y(mark.y)}"/><text class="tick" x="${R}" y="${+Y(mark.y) - 6}" text-anchor="end">${esc(mark.name)} ${fmt(mark.y)}</text>`;
  series.forEach((s, i) => { const p = [...s.points].sort((a, b) => a[0] - b[0]); if (!p.length) return; o += `<path class="line s${i + 1}" d="M${p.map(([x, y]) => `${X(x)} ${Y(y)}`).join('L')}"/>` + p.map(([x, y]) => `<circle class="dot s${i + 1}" r="4" cx="${X(x)}" cy="${Y(y)}"><title>${esc(s.name)}: ${fmt(x)}, ${fmt(y)}</title></circle>`).join(''); });
  return root(w, h, label, o);
}
export function bars({ rows, unit = '', w = 640, mark = null }) {
  if (!rows.length) return empty(w, 'bars');
  const L = 190, R = w - 70, h = rows.length * 28 + 8, num = v => typeof v === 'number' && Number.isFinite(v), top = Math.max(0, ...rows.flatMap(r => [r.value, r.high]).filter(num), mark ? mark.y : 0) || 1, X = v => L + v / top * (R - L); let o = '';
  rows.forEach((r, i) => {
    const y = i * 28 + 10, m = y + 8, t = `${fmt(r.value)}${esc(unit)}`; o += `<text class="name" x="182" y="${m + 4}" text-anchor="end">${esc(r.name)}</text>`;
    if (!num(r.value)) { o += `<text class="val" x="${L + 6}" y="${m + 4}">${esc(r.note || 'not measured')}</text>`; return; }
    const e = X(r.value), k = Math.min(4, (e - L) / 2), iv = num(r.low) && num(r.high);
    o += `<path class="bar" d="M${L} ${y}H${(e - k).toFixed(1)}Q${e.toFixed(1)} ${y} ${e.toFixed(1)} ${y + k}V${y + 16 - k}Q${e.toFixed(1)} ${y + 16} ${(e - k).toFixed(1)} ${y + 16}H${L}Z"><title>${esc(r.name)}: ${t}${iv ? ` (${fmt(r.low)} to ${fmt(r.high)})` : ''}</title></path>`;
    if (iv) o += `<line class="err" x1="${X(r.low).toFixed(1)}" x2="${X(r.high).toFixed(1)}" y1="${m}" y2="${m}"/>`;
    o += `<text class="val" x="${((iv ? Math.max(e, X(r.high)) : e) + 6).toFixed(1)}" y="${m + 4}">${t}</text>`;
  });
  if (mark) o += `<line class="ref" x1="${X(mark.y).toFixed(1)}" x2="${X(mark.y).toFixed(1)}" y1="2" y2="${h - 2}"><title>${esc(mark.name)}: ${fmt(mark.y)}</title></line>`;
  return root(w, h, 'bars', o);
}
