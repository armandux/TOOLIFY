const $ = s => document.querySelector(s), $$ = s => document.querySelectorAll(s);

$('#theme').onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem('theme', root.dataset.theme); } catch (e) {}
};
$$('form[data-confirm]').forEach(f => f.onsubmit = () => confirm(f.dataset.confirm));

$('#menu').onclick = () => $('#menu').setAttribute('aria-expanded', $('#side').classList.toggle('open'));
addEventListener('pageshow', () => $$('button[data-label]').forEach(b => { b.disabled = false; b.textContent = b.dataset.label; }));
[...$$('form')].filter(f => f.querySelector('button.primary')).forEach(f => f.addEventListener('submit', e => {
  const b = f.querySelector('button.primary'), label = b.textContent;
  if (f.enctype === 'multipart/form-data') { e.preventDefault(); resize(f, b, label); }
  else if (!f.dataset.confirm) { b.dataset.label = label; b.disabled = true; b.textContent = 'Working…'; }
}));
async function resize(form, button, label) {
  button.disabled = true; button.textContent = 'Resizing…';
  const note = $('#status') || form.appendChild(Object.assign(document.createElement('output'), {id: 'status'}));
  note.textContent = '';
  try {
    const r = await fetch(location.pathname, {method: 'POST', body: new FormData(form)});
    const type = r.headers.get('Content-Type') || '';
    if (r.ok && type.startsWith('image/')) {
      const url = URL.createObjectURL(await r.blob());
      Object.assign(document.createElement('a'), {href: url, download: 'resized.' + type.split('/')[1]}).click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      note.textContent = 'Image resized and downloaded.';
    } else {
      const page = new DOMParser().parseFromString(await r.text(), 'text/html');
      note.textContent = page.querySelector('.flash, main p')?.textContent || 'Resizing failed.';
    }
  } catch (e) { note.textContent = 'Upload failed. Check the file size (5 MB) and try again.'; }
  button.disabled = false; button.textContent = label;
}

addEventListener('keydown', e => { if (e.key === 'Escape' && $('#side').classList.contains('open')) { $('#menu').click(); $('#menu').focus(); } });
const search = $('#search');
if (search) {
  let category = 'All';
  const filter = () => {
    const q = search.value.trim().toLowerCase();
    let found = 0;
    $$('#all .card').forEach(c => {
      c.hidden = !(c.dataset.name.toLowerCase().includes(q) && (category === 'All' || c.dataset.cat === category));
      found += !c.hidden;
    });
    $$('.extra').forEach(x => x.hidden = q !== '' || category !== 'All');
    $('#none').hidden = found > 0;
  };
  search.oninput = filter;
  $$('[data-cat]:not(.card)').forEach(b => b.onclick = () => {
    category = b.dataset.cat;
    $$('.chips button').forEach(x => x.setAttribute('aria-pressed', x === b));
    filter();
  });
}

$$('[data-copy]').forEach(b => b.onclick = async () => {
  try { await navigator.clipboard.writeText($(b.dataset.copy).value); b.dataset.text ||= b.textContent; b.textContent = 'Copied'; setTimeout(() => b.textContent = b.dataset.text, 1500); }
  catch (e) { b.textContent = 'Select the text to copy'; }
});

// Count one use per page view for browser-only tools.
let counted = false;
function used() {
  if (counted) return;
  counted = true;
  fetch('/api/use/' + $('#tool').dataset.tool, {method: 'POST', headers: {'X-CSRF-Token': $('meta[name=csrf]').content}}).catch(() => {});  // counting is optional
}

function live(compute) {
  const show = () => {
    try { $('#out').textContent = compute(); $('#out').classList.remove('error'); }
    catch (e) { $('#out').textContent = e.message; $('#out').classList.add('error'); }
  };
  $$('#tool input, #tool textarea').forEach(el => el.oninput = () => { show(); used(); });
  show();
}

function textTool() {
  $$('[data-t]').forEach(b => b.onclick = () => {
    try {
      const out = transforms[b.dataset.t]($('#text').value, {nocase: $('#nocase')?.checked, trim: $('#trim')?.checked});
      if (b.dataset.t !== 'jsonValidate') $('#text').value = out;
      $('#msg').textContent = b.dataset.t === 'jsonValidate' ? 'Valid JSON.' : 'Done.';
      $('#msg').classList.remove('error');
      used();
    } catch (e) { $('#msg').textContent = 'Invalid input: ' + e.message; $('#msg').classList.add('error'); }
  });
}

const setup = {
  counter() { live(() => Object.entries(textStats($('#text').value)).map(([k, v]) => `${k[0].toUpperCase() + k.slice(1)}: ${v}`).join('\n')); },
  binary: textTool, htmlformat: textTool, cssformat: textTool,
  timestamp() {
    const show = (input, output, fn) => {
      const run = () => {
        try { $(output).textContent = fn($(input).value); $(output).classList.remove('error'); }
        catch (e) { $(output).textContent = e.message; $(output).classList.add('error'); }
      };
      $(input).oninput = () => { run(); used(); };
      run();
    };
    $('#stamp').value = Math.floor(Date.now() / 1000);
    show('#stamp', '#date', fromStamp);
    show('#when', '#unix', v => `Unix timestamp: ${toStamp(v)}`);
  },
  formatter() {
    const f = {
      upper: v => v.toUpperCase(), lower: v => v.toLowerCase(),
      spaces: v => v.replace(/[^\S\n]+/g, ' ').replace(/ ?\n ?/g, '\n').replace(/\n{3,}/g, '\n\n').trim(),
      reverse: v => [...new Intl.Segmenter().segment(v)].map(s => s.segment).reverse().join('')
    };
    $$('[data-f]').forEach(b => b.onclick = () => { $('#text').value = f[b.dataset.f]($('#text').value); used(); });
  },
  calculator() {
    const e = $('#expr');
    const solve = () => { try { e.value = calculate(e.value); used(); e.setCustomValidity(''); } catch (x) { e.setCustomValidity(x.message); e.reportValidity(); } };
    $$('[data-k]').forEach(b => b.onclick = () => {
      const k = b.dataset.k;
      e.setCustomValidity('');
      if (k === '=') solve();
      else e.value = k === 'C' ? '' : k === '⌫' ? e.value.slice(0, -1) : e.value + k;
    });
    e.oninput = () => e.setCustomValidity('');
    e.onkeydown = x => { if (x.key === 'Enter') solve(); };
  },
  password() {
    $('#generate').onclick = () => {
      const n = Math.min(64, Math.max(8, Math.floor(+$('#length').value) || 20));
      const sets = ['abcdefghijkmnopqrstuvwxyz', 'ABCDEFGHJKLMNPQRSTUVWXYZ', '23456789'];
      if ($('#symbols').checked) sets.push('!@#$%^&*-_=+?');
      const all = sets.join(''), pick = s => s[randomInt(s.length)];
      let p;
      do p = Array.from({length: n}, () => pick(all)).join('');
      while (!sets.every(s => [...p].some(c => s.includes(c))));
      $('#length').value = n;
      $('#password').value = p;
      used();
    };
  },
  case: textTool, dedupe: textTool, url: textTool, base64: textTool, json: textTool, slug: textTool, entities: textTool,
  markdown() {
    const show = () => $('#preview').innerHTML = markdown($('#text').value);  // markdown() escapes all input
    $('#text').oninput = () => { show(); used(); };
    show();
  },
  diff() {
    $('#compare').onclick = () => {
      try {
        const rows = diffLines($('#left').value, $('#right').value);
        $('#diff').replaceChildren(...rows.map(([op, line]) => Object.assign(document.createElement('div'), {className: {'+': 'add', '-': 'del'}[op] || '', textContent: `${op} ${line}`})));
        $('#msg').textContent = `${rows.filter(r => r[0] === '+').length} added, ${rows.filter(r => r[0] === '-').length} removed.`;
        used();
      } catch (e) { $('#msg').textContent = e.message; }
    };
  },
  reading() { live(() => { const r = readingTime($('#text').value, +$('#wpm').value); return `${r.words} words, about ${Math.floor(r.seconds / 60)} min ${r.seconds % 60} s.`; }); },
  ratio() { live(() => { const r = aspect(+$('#w').value, +$('#h').value, +$('#nw').value); return `${r.ratio}, so ${$('#nw').value} × ${r.height}`; }); },
  roman() { live(() => roman($('#roman').value)); },
  repeater() {
    $('#repeat').onclick = () => {
      try { $('#result').value = repeat($('#text').value, +$('#times').value, {line: '\n', space: ' ', none: ''}[$('#sep').value]); $('#msg').textContent = ''; used(); }
      catch (e) { $('#msg').textContent = e.message; }
    };
  },
  color() {
    const show = () => {
      try {
        const c = convertColor($('#color').value);
        $('#out').textContent = `${c.hex}   ${c.rgb}   ${c.hsl}`;
        $('#swatch').style.background = c.hex;
      } catch (e) { $('#out').textContent = e.message; $('#swatch').style.background = 'none'; }
    };
    $('#color').oninput = () => { show(); used(); };
    show();
  },
  dates() {
    $('#from').onchange = $('#to').onchange = () => {
      if (!$('#from').value || !$('#to').value) return $('#out').textContent = 'Choose two dates.';
      const d = dateDiff($('#from').value, $('#to').value);
      $('#out').textContent = `${d.days} days (${d.weeks} weeks and ${d.rest} days), or ${d.years} years, ${d.months} months and ${d.extra} days.`;
      used();
    };
  },
  units() {
    const fill = (el, list) => el.replaceChildren(...list.map(x => new Option(x)));
    const show = () => {
      const v = $('#value').value;
      $('#out').textContent = v === '' ? 'Enter a value.' : `${convertUnit($('#kind').value, +v, $('#ufrom').value, $('#uto').value)} ${$('#uto').value}`;
    };
    const load = () => { const names = Object.keys(UNITS[$('#kind').value]); fill($('#ufrom'), names); fill($('#uto'), names); $('#uto').selectedIndex = 1; show(); };
    fill($('#kind'), Object.keys(UNITS));
    $('#kind').onchange = load;
    $('#value').oninput = $('#ufrom').onchange = $('#uto').onchange = () => { show(); used(); };
    load();
  },
  stopwatch() {
    let base = 0, from = null, timer;
    const now = () => base + (from === null ? 0 : performance.now() - from);
    const fmt = ms => { const c = Math.floor(ms / 10); return [Math.floor(c / 6000), Math.floor(c / 100) % 60].map(x => String(x).padStart(2, '0')).join(':') + '.' + String(c % 100).padStart(2, '0'); };
    const show = () => $('#time').textContent = fmt(now());
    $('#start').onclick = () => {
      if (from === null) { from = performance.now(); timer = setInterval(show, 31); used(); }
      else { base = now(); from = null; clearInterval(timer); show(); }
      $('#start').textContent = from === null ? 'Start' : 'Pause';
    };
    $('#lap').onclick = () => { if (from !== null) $('#laps').append(Object.assign(document.createElement('li'), {textContent: fmt(now())})); };
    $('#reset').onclick = () => { clearInterval(timer); base = 0; from = null; $('#laps').replaceChildren(); $('#start').textContent = 'Start'; show(); };
  }
};
if ($('#tool')) setup[$('#tool').dataset.tool]?.();
