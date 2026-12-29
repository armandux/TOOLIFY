// Pure tool logic, shared by the browser and the Node tests.
// Safe arithmetic parser (no eval).
function calculate(src) {
  const t = src.replace(/\s/g, '').match(/\d+\.?\d*|\.\d+|./g) || [];
  let i = 0;
  const fail = () => { throw new Error('Invalid expression'); };
  function factor() {
    const x = t[i++];
    if (x === '-') return -factor();
    if (x === '+') return factor();
    if (x === '(') { const v = sum(); if (t[i++] !== ')') fail(); return v; }
    const n = Number(x);
    return Number.isFinite(n) ? n : fail();
  }
  function term() {
    let v = factor();
    while (t[i] === '*' || t[i] === '/') v = t[i++] === '*' ? v * factor() : v / factor();
    return v;
  }
  function sum() {
    let v = term();
    while (t[i] === '+' || t[i] === '-') v = t[i++] === '+' ? v + term() : v - term();
    return v;
  }
  const result = sum();
  if (i < t.length || !Number.isFinite(result)) fail();
  return Number(result.toPrecision(12));
}

const words = v => v.replace(/([a-z0-9])([A-Z])/g, '$1 $2').match(/[\p{L}\p{M}\p{N}]+/gu) || [];
const cap = w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
const escapeHtml = v => v.replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const NAMED = {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0', copy: '©', reg: '®', euro: '€', ndash: '–', mdash: '—', hellip: '…'};
const slugify = v => v.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/[łøđßæ]/g, c => ({'ł': 'l', 'ø': 'o', 'đ': 'd', 'ß': 'ss', 'æ': 'ae'}[c]))
  .normalize('NFC').replace(/['’]/g, '').replace(/[^\p{L}\p{M}\p{N}]+/gu, '-').replace(/^-|-$/g, '');
function inline(line) {
  // odd parts are code spans or links; emphasis applies only to the rest
  return line.split(/(`[^`]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/).map((part, i) => {
    if (!(i % 2)) return escapeHtml(part).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/\*([^*]+)\*/g, '<em>$1</em>');
    if (part[0] === '`') return `<code>${escapeHtml(part.slice(1, -1))}</code>`;
    const [, text, url] = part.match(/^\[(.+)\]\((.+)\)$/);
    return `<a href="${escapeHtml(url)}" rel="noopener noreferrer">${escapeHtml(text)}</a>`;
  }).join('');
}
function markdown(src) {
  let out = '', list = '', code = null;
  const close = () => { if (list) out += `</${list}>`; list = ''; };
  for (const line of src.split(/\r?\n/)) {
    let m;
    if (line.startsWith('```')) {
      close();
      if (code === null) code = [];
      else { out += `<pre><code>${escapeHtml(code.join('\n'))}</code></pre>`; code = null; }
    } else if (code !== null) code.push(line);
    else if ((m = line.match(/^\s*(?:([-*])|\d+\.)\s+(.*)/))) {
      const tag = m[1] ? 'ul' : 'ol';
      if (list !== tag) { close(); out += `<${tag}>`; list = tag; }
      out += `<li>${inline(m[2])}</li>`;
    } else {
      close();
      if ((m = line.match(/^(#{1,6})\s+(.*)/))) out += `<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`;
      else if (line.startsWith('> ')) out += `<blockquote>${inline(line.slice(2))}</blockquote>`;
      else if (line === '---') out += '<hr>';
      else if (line.trim()) out += `<p>${inline(line)}</p>`;
    }
  }
  close();
  return code === null ? out : out + `<pre><code>${escapeHtml(code.join('\n'))}</code></pre>`;
}
function diffLines(a, b) {
  const x = a.split(/\r?\n/), y = b.split(/\r?\n/);
  if (x.length > 2000 || y.length > 2000) throw new Error('Use up to 2,000 lines per side.');
  const L = Array.from({length: x.length + 1}, () => new Uint16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--)
    for (let j = y.length - 1; j >= 0; j--) L[i][j] = x[i] === y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) { out.push([' ', x[i]]); i++; j++; }
    else if (i < x.length && (j === y.length || L[i + 1][j] >= L[i][j + 1])) out.push(['-', x[i++]]);
    else out.push(['+', y[j++]]);
  }
  return out;
}
function readingTime(text, wpm) {
  if (!(wpm >= 50 && wpm <= 1000)) throw new Error('Speed must be from 50 to 1000 words per minute.');
  const count = (text.match(/\S+/g) || []).length;
  return {words: count, seconds: Math.round(count / wpm * 60)};
}
function aspect(w, h, newWidth) {
  if (![w, h, newWidth].every(n => Number.isInteger(n) && n > 0 && n <= 1e6)) throw new Error('Use whole numbers from 1 to 1,000,000.');
  let a = w, b = h;
  while (b) [a, b] = [b, a % b];
  return {ratio: `${w / a}:${h / a}`, height: Math.round(newWidth * h / w * 100) / 100};
}
const ROMAN = [[1000,'M'],[900,'CM'],[500,'D'],[400,'CD'],[100,'C'],[90,'XC'],[50,'L'],[40,'XL'],[10,'X'],[9,'IX'],[5,'V'],[4,'IV'],[1,'I']];
function roman(input) {
  const v = input.trim().toUpperCase(), fail = () => { throw new Error('Enter 1 to 3999 or a valid Roman numeral.'); };
  if (/^\d+$/.test(v)) {
    let n = +v, out = '';
    if (n < 1 || n > 3999) fail();
    for (const [value, sign] of ROMAN) while (n >= value) { out += sign; n -= value; }
    return out;
  }
  if (!v || !/^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$/.test(v)) fail();
  let n = 0, rest = v;
  for (const [value, sign] of ROMAN) while (rest.startsWith(sign)) { n += value; rest = rest.slice(sign.length); }
  return String(n);
}
function textStats(v) {
  const t = v.trim();
  return {words: (t.match(/\S+/g) || []).length, characters: [...v].length, 'without spaces': [...v.replace(/\s/g, '')].length,
    lines: v ? v.split('\n').length : 0, sentences: t ? (t.match(/[^.!?…]+(?:[.!?…]+(?=\s|$)|$)|[.!?…]+/g) || []).filter(x => /[\p{L}\p{N}]/u.test(x)).length : 0,
    paragraphs: t ? t.split(/\n\s*\n/).length : 0};
}
const utc = d => d.toISOString().replace('T', ' ').replace('.000Z', ' UTC').replace('Z', ' UTC');
function fromStamp(input) {
  const v = input.trim(), d = new Date(Number(v) * (v.replace('-', '').length >= 12 ? 1 : 1000));
  if (!/^-?\d+$/.test(v) || isNaN(d)) throw new Error('Enter a whole Unix timestamp.');
  return utc(d);
}
function toStamp(value) {
  const d = new Date(value + 'Z');
  if (!value || isNaN(d)) throw new Error('Choose a date and time.');
  return Math.floor(d / 1000);
}
const sized = v => { if (v.length > 100000) throw new Error('Use up to 100,000 characters.'); return v; };
const VOID = /^<(area|base|br|col|embed|hr|img|input|link|meta|source|track|wbr)\b/i;
function formatHtml(src) {
  const tokens = sized(src).match(/<!--[\s\S]*?-->|<(script|style|pre|textarea)\b[^<>]*>[\s\S]*?<\/\1\s*>|<(?:"[^"]*"|'[^']*'|[^'"<>])+>|[^<]+|</gi) || [];
  let depth = 0;
  const out = [];
  for (const raw of tokens) {
    const token = raw.trim();
    if (!token) continue;
    const raws = /^<(script|style|pre|textarea)\b/i.test(token);
    if (/^<\//.test(token)) depth = Math.max(0, depth - 1);
    out.push('  '.repeat(Math.min(depth, 40)) + (token[0] === '<' ? token : token.replace(/\s+/g, ' ')));
    if (/^<[a-z]/i.test(token) && !raws && !VOID.test(token) && !token.endsWith('/>')) depth++;
  }
  return out.join('\n');
}
function formatCss(src) {
  const tokens = sized(src).match(/\/\*[\s\S]*?\*\/|"(?:\\[\s\S]|[^"\\\n])*"|'(?:\\[\s\S]|[^'\\\n])*'|url\([^)"']*\)|[{};]|\s+|\\[\s\S]|[^{};\s"'\\\/u]+|[\s\S]/gi) || [];
  let depth = 0, line = '';
  const out = [];
  const push = text => { if (text) out.push('  '.repeat(Math.min(depth, 40)) + text); };
  for (const token of tokens) {
    if (token === '{') { push((line.trim() + ' {').trim()); depth++; line = ''; }
    else if (token === ';') { push(line.trim() + ';'); line = ''; }
    else if (token === '}') { push(line.trim()); depth = Math.max(0, depth - 1); push('}'); line = ''; }
    else if (token.startsWith('/*') && !line.trim()) push(token);
    else line += /^\s+$/.test(token) ? ' ' : token;
  }
  push(line.trim());
  return out.join('\n');
}
const transforms = {
  binEncode: v => Array.from(new TextEncoder().encode(sized(v)), b => b.toString(2).padStart(8, '0')).join(' '),
  binDecode: v => {
    const bits = v.replace(/\s/g, '');
    if (/[^01]/.test(bits) || bits.length % 8) throw new Error('Use only 0 and 1, in groups of 8.');
    return new TextDecoder('utf-8', {fatal: true}).decode(Uint8Array.from(bits.match(/.{8}/g) || [], b => parseInt(b, 2)));
  },
  formatHtml, formatCss,
  slugify: v => v.split('\n').map(slugify).join('\n'),
  htmlEncode: escapeHtml,
  htmlDecode: v => v.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (all, e) => {
    if (e[0] !== '#') return Object.hasOwn(NAMED, e) ? NAMED[e] : all;
    const n = e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : +e.slice(1);
    return n <= 0x10ffff ? String.fromCodePoint(n) : all;
  }),
  upper: v => v.toUpperCase(),
  lower: v => v.toLowerCase(),
  title: v => v.replace(/[\p{L}\p{M}\p{N}'’]+/gu, cap),
  sentence: v => v.toLowerCase().replace(/(^\s*|[.!?]\s+|\n\s*)(\p{L})/gu, (m, a, b) => a + b.toUpperCase()),
  camel: v => words(v).map((w, i) => i ? cap(w) : w.toLowerCase()).join(''),
  snake: v => words(v).join('_').toLowerCase(),
  kebab: v => words(v).join('-').toLowerCase(),
  dedupe: (v, o = {}) => {
    const seen = new Set();
    return v.split(/\r?\n/).filter(line => {
      let key = o.trim ? line.trim() : line;
      if (o.nocase) key = key.toLowerCase();
      return !seen.has(key) && seen.add(key);
    }).join('\n');
  },
  urlEncode: v => encodeURIComponent(v),
  urlDecode: v => decodeURIComponent(v),
  b64Encode: v => btoa(Array.from(new TextEncoder().encode(v), b => String.fromCharCode(b)).join('')),
  b64Decode: v => new TextDecoder('utf-8', {fatal: true}).decode(Uint8Array.from(atob(v.trim()), c => c.charCodeAt(0))),
  jsonFormat: v => JSON.stringify(JSON.parse(v), null, 2),
  jsonMinify: v => JSON.stringify(JSON.parse(v)),
  jsonValidate: v => { JSON.parse(v); return v; }
};
function repeat(text, times, sep) {
  if (!Number.isInteger(times) || times < 1 || times > 1000) throw new Error('Times must be a whole number from 1 to 1000.');
  if (!text) throw new Error('Enter some text.');
  if ((text.length + sep.length) * times > 500000) throw new Error('Result would be too long.');
  return Array(times).fill(text).join(sep);
}
function convertColor(input) {
  const v = input.trim().toLowerCase(), fail = () => { throw new Error('Enter a color like #336699, rgb(51,102,153) or hsl(210,50%,40%).'); };
  let rgb, m;
  if ((m = v.match(/^#?([0-9a-f]{3}|[0-9a-f]{6})$/))) {
    const h = m[1].length === 3 ? [...m[1]].map(c => c + c).join('') : m[1];
    rgb = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
  } else if ((m = v.match(/^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/))) {
    rgb = m.slice(1).map(Number);
    if (rgb.some(n => n > 255)) fail();
  } else if ((m = v.match(/^hsl\(\s*(\d{1,3})\s*,\s*(\d{1,3})%\s*,\s*(\d{1,3})%\s*\)$/))) {
    const [h, s, l] = m.slice(1).map(Number);
    if (h > 360 || s > 100 || l > 100) fail();
    const a = s / 100 * Math.min(l / 100, 1 - l / 100);
    rgb = [0, 8, 4].map(n => { const k = (n + h / 30) % 12; return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); });
  } else fail();
  const [r, g, b] = rgb.map(n => n / 255), max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min, l = (max + min) / 2;
  let h = !d ? 0 : max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  const s = d ? d / (1 - Math.abs(2 * l - 1)) : 0;
  return {hex: '#' + rgb.map(n => n.toString(16).padStart(2, '0')).join(''), rgb: `rgb(${rgb.join(', ')})`,
          hsl: `hsl(${Math.round(h * 60)}, ${Math.round(s * 100)}%, ${Math.round(l * 100)}%)`};
}
function dateDiff(a, b) {
  const [start, end] = [new Date(a), new Date(b)].sort((x, y) => x - y);
  if (isNaN(start) || isNaN(end)) throw new Error('Invalid date.');
  const add = n => {  // add n months, clamped to the end of the month
    const d = new Date(start);
    d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() + n);
    const last = new Date(d); last.setUTCMonth(d.getUTCMonth() + 1, 0);
    d.setUTCDate(Math.min(start.getUTCDate(), last.getUTCDate()));
    return d;
  };
  const days = Math.round((end - start) / 864e5);
  let n = (end.getUTCFullYear() - start.getUTCFullYear()) * 12 + end.getUTCMonth() - start.getUTCMonth();
  if (add(n) > end) n--;
  return {days, weeks: Math.floor(days / 7), rest: days % 7, years: Math.floor(n / 12), months: n % 12, extra: Math.round((end - add(n)) / 864e5)};
}
const UNITS = {
  Length: {m: 1, km: 1000, cm: 0.01, mm: 0.001, in: 0.0254, ft: 0.3048, yd: 0.9144, mi: 1609.344},
  Weight: {kg: 1, g: 0.001, lb: 0.45359237, oz: 0.028349523125, t: 1000},
  Temperature: {'°C': 1, '°F': 1, K: 1},
  'Volume (US)': {L: 1, mL: 0.001, gal: 3.785411784, qt: 0.946352946, cup: 0.2365882365},
  Data: {B: 1, KB: 1000, MB: 1e6, GB: 1e9, KiB: 1024, MiB: 1048576, GiB: 1073741824}
};
function convertUnit(kind, value, from, to) {
  let result;
  if (kind === 'Temperature') {
    const c = from === '°F' ? (value - 32) * 5 / 9 : from === 'K' ? value - 273.15 : value;
    result = to === '°F' ? c * 9 / 5 + 32 : to === 'K' ? c + 273.15 : c;
  } else result = value * UNITS[kind][from] / UNITS[kind][to];
  return Number(result.toPrecision(10));
}
if (typeof module !== 'undefined') module.exports = {textStats, fromStamp, toStamp, markdown, diffLines, readingTime, aspect, roman, calculate, transforms, repeat, convertColor, dateDiff, convertUnit};
function randomInt(n) {  // unbiased
  const limit = 2 ** 32 - (2 ** 32 % n), a = new Uint32Array(1);
  do crypto.getRandomValues(a); while (a[0] >= limit);
  return a[0] % n;
}
