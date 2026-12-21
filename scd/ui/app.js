/* Steel Composite Designer - window logic. Talks to the local server (/api/*). */
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const f0 = (v) => v == null ? '–' : Math.round(v).toLocaleString('en-US');
function fnum(v, unit) {
  if (v == null) return '–';
  if (Math.abs(v) < 1e-9) return '0';          /* round-off shown as -0 (v0.17.6) */
  if (unit === 'mm4' || unit === 'mm3' || Math.abs(v) >= 1e7) { const e = Math.floor(Math.log10(Math.abs(v))); return `${(v / 10 ** e).toFixed(3)} × 10<sup>${e}</sup>`; }
  if (Math.abs(v) >= 100) return f0(v);
  return Number(v.toFixed(Math.abs(v) < 1 ? 4 : 2)).toLocaleString('en-US', {maximumFractionDigits: 4});
}
const UNIT = {mm2: 'mm²', mm3: 'mm³', mm4: 'mm⁴', mm6: 'mm⁶', '-': ''};
const u = (x) => UNIT[x] ?? (x ? String(x).replace(/m([234])\b/g, (_, d) => 'm' + '²³⁴'[d - 2]) : '');

const S = {meta: null, st: null, page: 'welcome', tab: 'home', resSec: null, resView: 'revised', resStage: 0, errors: {}};

async function api(name, body) {
  const opt = body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)};
  const r = await fetch('/api/' + name, opt);
  const j = await r.json().catch(() => ({error: 'The app did not answer.'}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
// any call that fails without its own handler still tells the user (QA v0.13.10: Save/Run failed silently)
window.addEventListener('unhandledrejection', (e) => { try { toast('Not done: ' + esc(String((e.reason && e.reason.message) || e.reason || 'the app did not answer')), 'bad'); } catch (_) {} });
async function refresh(keepDraft) { S.st = await api('state'); if (!keepDraft) S.fd = null; S.ck = null; }

/* ---------------- toasts, modal, busy ---------------- */
function toast(msg, kind = 'ok') {
  const t = document.createElement('div');
  t.className = 'toast' + (kind === 'bad' ? ' bad' : '');
  t.innerHTML = icon(kind === 'bad' ? 'warn' : 'check', 18) + `<div>${msg}</div>`;
  $('#toasts').append(t);
  setTimeout(() => t.remove(), kind === 'bad' ? 6000 : 3000);
}
function modal({title, text = '', input = null, ok = 'OK', cancel = 'Cancel', danger = false}) {
  return new Promise((res) => {
    const m = $('#modal');
    m.innerHTML = `<div class="mbox"><h3>${esc(title)}</h3><p>${text}</p>${input !== null ? `<input id="mIn" value="${esc(input)}">` : ''}
      <div class="btns">${cancel ? `<button class="tbtn" id="mNo">${cancel}</button>` : ''}<button class="tbtn prim" id="mOk"${danger ? ' style="background:#d70015;border-color:#d70015"' : ''}>${ok}</button></div></div>`;
    m.hidden = false;
    const done = (v) => { m.hidden = true; m.innerHTML = ''; res(v); };
    const inp = $('#mIn');
    if (inp) { inp.focus(); inp.select(); inp.onkeydown = (e) => { if (e.key === 'Enter') done(inp.value); if (e.key === 'Escape') done(null); }; }
    $('#mOk').onclick = () => done(inp ? inp.value : true);
    if ($('#mNo')) $('#mNo').onclick = () => done(inp ? null : false);
  });
}
async function busy(msg, fn) {
  $('#busyMsg').textContent = msg; $('#busy').hidden = false;
  try { return await fn(); } finally { $('#busy').hidden = true; }
}
function status(msg) { $('#stMsg').innerHTML = msg || ''; }

/* ---------------- commands ---------------- */
async function pickPath(kind, suggested) {
  const d = await api('dialog', {kind, suggested});
  if (d.available) return d.path;
  const what = kind === 'open' ? 'Full path of the project to open (.sbd)' : kind === 'xlsx' ? 'Full path for the Excel template (.xlsx)' : kind === 'xlsx_open' ? 'Full path of the filled Excel workbook (.xlsx)' : kind === 'pdf' ? 'Full path for the PDF report' : kind === 'folder' ? 'Full path of the folder that holds the IRC code PDFs (empty = the one next to the app)' : 'Full path to save the project (.sbd)';
  return modal({title: kind === 'open' ? 'Open project' : kind === 'folder' ? 'Codes folder' : 'Save', text: what, input: suggested || ''});
}
async function confirmDiscard() {
  if (!S.st.dirty) return true;
  return modal({title: 'Discard unsaved changes?', text: 'This project has changes that are not saved.', ok: 'Discard', danger: true});
}
const CMD = {
  fPermFromCases() {
    const l = FD().locations[fLocIdx()]; if (!l) return;
    const add = (a, b, name) => ({name, ...Object.fromEntries(FC.map((c) => [c, (l.cases[a][c] || 0) + (l.cases[b][c] || 0)]))});
    l.perm_steel = add('steel', 'wet', 'Steel girder + wet concrete'); l.perm_long = add('sidl', 'wc', 'SIDL + wearing coat');
    page(); pushForces(); toast('Permanent loads filled: steel + wet concrete, SIDL + wearing coat.');
  },
  theme() { const d = document.documentElement.classList.toggle('dark'); localStorage.setItem('scd-theme', d ? 'dark' : 'light'); renderChrome(); if (document.getElementById('v3d')) mount3d(true); },
  async new() { if (!(await confirmDiscard())) return; await api('new', {}); await refresh(); go('dd:geometry', 'dd'); toast('New project started from the PP83-PP84 defaults.'); },
  async open(path) {
    if (!(await confirmDiscard())) return;
    path = path || await pickPath('open'); if (!path) return;
    const r = await api('open', {path}); if (!r.ok) return toast(esc(r.error), 'bad');
    await refresh(); go('dd:geometry', 'dd'); toast('Opened ' + esc(path.split(/[\\/]/).pop()));
  },
  async example() { if (!(await confirmDiscard())) return; await api('open_example', {}); await refresh(); go('dd:geometry', 'dd'); toast('Loaded the PP83-PP84 inner girder example.'); },
  async save() { if (!S.st.path) return CMD.saveas(); const r = await api('save', {path: S.st.path}); r.ok ? toast('Saved') : toast(esc(r.error), 'bad'); await refresh(); renderChrome(); },
  async saveas() {
    const path = await pickPath('save', (S.st.project.info.structure || 'project') + '.sbd'); if (!path) return;
    const r = await api('save', {path}); r.ok ? toast('Saved as ' + esc(r.path.split(/[\\/]/).pop())) : toast(esc(r.error), 'bad');
    await refresh(); renderChrome();
  },
  async run() {
    if (S.page.startsWith('forces') && typeof pushForces === 'function') await pushForces(true);
    if (document.querySelector('[data-ck]')) { clearTimeout(tChecks); await pushChecks(); if (S.errors.checks) return; }
    if (document.querySelector('#right [data-rpl]')) { clearTimeout(tRSec); await pushRightSection(); }
    const r = await busy('Running all modules…', () => api('run', {}));
    if (r.errors && r.errors.length) { toast('Cannot run yet: ' + esc(r.errors[0]), 'bad'); return; }
    await refresh(); S.resSec = S.resSec || r.sections[0].label;
    const ck = r.checks || {summary: []}, bad = ck.summary.filter((x) => x.verdict === 'NOT OK').length;
    if (ck.errors && ck.errors.length) toast('Design checks: ' + esc(ck.errors[0]), 'bad');
    // Run keeps you where you are on a results or checks page; from an input page it opens Results (as before v0.6.0)
    if (S.page.startsWith('chk:') && S.page !== 'chk:inputs') go(S.page, 'checks');
    else go('results', 'results');
    toast(`Calculated ${r.sections.length} section${r.sections.length > 1 ? 's' : ''} and ${ck.locations ? ck.locations.length : 0} locations` + (bad ? `: ${bad} check${bad > 1 ? 's' : ''} NOT OK.` : ': all checks pass.'), bad ? 'bad' : 'ok');
  },
  async pdf() {
    const path = await pickPath('pdf', (S.st.project.info.structure || 'Design note') + '.pdf'); if (!path) return;
    const r = await busy('Writing the PDF report…', () => api('export_pdf', {path}));
    r.ok ? toast('Report written: ' + esc(r.path)) : toast(esc(r.error), 'bad');
    await refresh(); renderChrome();
  },
  async addSection(copyFrom) {
    const name = await modal({title: copyFrom ? `Duplicate "${copyFrom}"` : 'Add a design section', text: 'Name it after its position, for example Splice I or Quarter span.', input: copyFrom ? copyFrom + ' copy' : 'Splice I'});
    if (!name) return;
    const r = await api('add_section', {name, copy_from: copyFrom || curSection()}); if (r.ok === false) return toast(esc(r.error), 'bad');
    await refresh(); go('sec:' + name.trim(), 'sec');
  },
  async renameSection() {
    const old = curSection(); if (!old) return;
    const name = await modal({title: 'Rename section', text: '', input: old, ok: 'Rename'}); if (!name || name === old) return;
    const r = await api('rename_section', {old, new: name}); if (r.ok === false) return toast(esc(r.error), 'bad');
    await refresh(); go('sec:' + name.trim(), 'sec');
  },
  async deleteSection(name) {
    const n = name || curSection(); if (!n) return;
    if (Object.keys(S.st.project.sections).length < 2) return toast('A project needs at least one section.', 'bad');
    if (!(await modal({title: `Delete section "${n}"?`, text: 'Its plates are removed from the project.', ok: 'Delete', danger: true}))) return;
    const r = await api('delete_section', {name: n}); if (r.ok === false) return toast(esc(r.error), 'bad');
    S.fd = null; await refresh();
    if (S.page === 'sec:' + n || !name) go('sec:' + Object.keys(S.st.project.sections)[0], 'sec'); else go(S.page);
    toast(`Section "${esc(n)}" deleted. Locations and zones that used it now use "${esc(Object.keys(S.st.project.sections)[0])}".`);
  },
};
const curSection = () => S.page.startsWith('sec:') ? S.page.slice(4) : Object.keys(S.st.project.sections)[0];

/* ---------------- ribbon ---------------- */
const TABS = [
  {key: 'home', label: 'Home'},
  {key: 'dd', label: 'Design Data', n: 1},
  {key: 'sec', label: 'Sections', n: 2},
  {key: 'forces', label: 'Forces', n: 3},
  {key: 'checks', label: 'Design checks 4–15'},
  {key: 'results', label: 'Results'},
  {key: 'report', label: 'Report'},
  {key: 'next', label: 'Next modules', soon: true},
];
const tb = (cmd, ic, label, title, on = false, dis = false) => `<button class="tb${on ? ' on' : ''}" data-cmd="${cmd}" title="${esc(title)}"${dis ? ' disabled' : ''}>${icon(ic)}<span>${esc(label)}</span></button>`;
const grp = (cap, body) => `<div class="rgroup"><div class="rbody">${body}</div><div class="rcap">${cap}</div></div>`;
function ribbon() {
  $('#rtabs').innerHTML = TABS.map((t) => `<button class="rtab${S.tab === t.key ? ' on' : ''}${t.soon ? ' soon' : ''}" data-tab="${t.key}">${t.n ? `<span class="n">${t.n}</span>` : ''}${t.label}${t.soon ? ' <span class="badge">coming</span>' : ''}</button>`).join('');
  const st = S.st, g = st.project.girder;
  let p = '';
  if (S.tab === 'home') {
    p = grp('File', tb('new', 'new', 'New', 'Start a new project (Ctrl+N)') + tb('open', 'open', 'Open', 'Open a project (Ctrl+O)') + tb('save', 'save', 'Save', 'Save (Ctrl+S)') + tb('saveas', 'saveas', 'Save As', 'Save under a new name'))
      + grp('Learn', tb('example', 'example', 'Example', 'Open the PP83-PP84 worked example') + tb('go:welcome', 'home', 'Start page', 'Back to the start page'))
      + grp('Project', tb('go:info', 'info', 'Project info', 'Client, project and names on the report'))
      + grp('Calculate', tb('run', 'run', 'Run all', 'Run all modules (F5)') + tb('pdf', 'pdf', 'Export PDF', 'Write the design note'))
      + grp('View', tb('theme', 'theme', document.documentElement.classList.contains('dark') ? 'Light' : 'Dark', 'Switch between light and dark mode'));
  } else if (S.tab === 'dd') {
    p = grp('Bridge layout', tb('go:dd:bridge', 'geometry', 'Bridge 3D', 'The whole structure in 3D and the components to be designed', S.page === 'dd:bridge') + tb('go:dd:spans', 'geometry', 'Spans', 'Span type, spans, alignment, bearings', S.page === 'dd:spans')
        + tb('go:dd:girders', 'section', 'Girders', 'Girders, splices, section zones and tapers', S.page === 'dd:girders') + tb('go:dd:bracing', 'check', 'Bracing', 'End diaphragms, cross frames, seismic stoppers', S.page === 'dd:bracing') + tb('go:dd:stiff', 'flange', 'Stiffeners', 'Bearing, vertical and longitudinal stiffeners', S.page === 'dd:stiff'))
      + grp('Inputs', tb('go:dd:geometry', 'geometry', 'Geometry', 'Spans, girders, deck width', S.page === 'dd:geometry') + tb('go:dd:deck', 'deck', 'Deck slab', 'Slab, deck sheet, modular ratios', S.page === 'dd:deck')
        + tb('go:dd:materials', 'steel', 'Materials', 'Concrete and structural steel', S.page === 'dd:materials') + tb('go:dd:connections', 'studs', 'Studs & welds', 'Shear studs, rebar and welds', S.page === 'dd:connections'))
      + grp('Girder being designed', tb('girder:inner', 'inner', 'Inner', 'Design an inner girder', g === 'inner') + tb('girder:outer', 'outer', 'Outer', 'Design an outer (edge) girder', g === 'outer'))
      + grp('Codes', `<div class="rnote">Effective width to <b>IRC:22 cl. 603.2.1</b>, concrete to <b>IRC:112 Table 6.5</b>, steel to <b>IS 2062 Table 2</b>, welds to <b>IRC:24 cl. 512.4.5.1.1</b>, modular ratios to <b>IRC:22 cl. 604.3</b>. Values update as you type.</div>`);
  } else if (S.tab === 'sec') {
    const names = Object.keys(st.project.sections), cur = curSection();
    p = grp('Sections', names.map((n) => tb('go:sec:' + n, 'section', n, 'Edit section ' + n, S.page === 'sec:' + n)).join(''))
      + grp('Edit', tb('addSection', 'add', 'Add', 'Add a design section') + tb('dupSection', 'duplicate', 'Duplicate', 'Copy the current section') + tb('renameSection', 'rename', 'Rename', 'Rename the current section') + tb('deleteSection', 'delete', 'Delete', 'Delete the current section', false, names.length < 2))
      + grp('Properties', tb('go:secprops', 'props', 'Zp, Ze', 'Section properties of every section: gross and as used in the checks, with Zp, Ze and βb', S.page === 'secprops'))
      + grp('Check', tb('run', 'run', 'Run', 'Section properties and classification (F5)'));
  } else if (S.tab === 'forces') {
    const locs = (S.fd || st.project.forces).locations, li = S.page.startsWith('forces:') ? fLocIdx() : -1;   /* nothing highlighted on Axes & signs (v0.16.1) */
    p = grp('Convention', tb('go:forces', 'axes', 'Axes & signs', 'Sign convention, software names and load factors', S.page === 'forces'))
      + grp('Locations', locs.map((l, i) => tb('go:forces:' + i, 'location', l.name, 'Forces at ' + l.name, li === i)).join(''))
      + grp('Edit', tb('addLoc', 'add', 'Add', 'Add a location') + tb('renameLoc', 'rename', 'Rename', 'Rename the open location', false, li < 0) + tb('deleteLoc', 'delete', 'Delete', 'Delete the open location', false, li < 0 || locs.length < 2))
      + grp('Excel', tb('fTemplate', 'excel', 'Template', 'Write an Excel workbook to fill in, one sheet per location') + tb('fImport', 'import', 'Import', 'Read the filled workbook back'));
  } else if (S.tab === 'checks') {
    const cm = S.meta.modules.filter((m) => CHK_KEYS.includes(m.key));
    p = grp('Inputs', tb('go:chk:inputs', 'check', 'Check inputs', 'Partial factors, stiffeners, studs, fatigue and SLS inputs', S.page === 'chk:inputs'))
      + grp('Calculate', tb('run', 'run', st.results ? 'Run again' : 'Run', 'Run all modules (F5)') + tb('go:chk:summary', 'results', 'Summary', 'Utilisation of every check at every location', S.page === 'chk:summary'))
      + grp('Codes', tb('go:chk:basis', 'classify', 'Basis of design', 'Every method and assumption with its clause and justification', S.page === 'chk:basis'))
      + grp('Modules', tb('go:chk:uls', MODULE_ICON.uls_shear || 'check', '4 + 5 ULS Design Check', 'Shear and flexure in the Excel order: Vd, then V against 0.6 Vd, then Md or Mdv', S.page === 'chk:uls') + cm.filter((m) => !ULS_MODS.includes(m.key)).map((m) => tb('go:chk:' + m.key, MODULE_ICON[m.key] || 'check', `${m.number} ${m.name}`, m.codes.join('; '), S.page === 'chk:' + m.key)).join(''))
      + grp('Export', tb('pdf', 'pdf', 'Export PDF', 'Write the design note'));
  } else if (S.tab === 'results') {
    const res = st.results;
    p = grp('Calculate', tb('run', 'run', res ? 'Run again' : 'Run', 'Run all modules (F5)'))
      + (res ? grp('Section', res.sections.map((r) => tb('res:' + r.label, 'section', r.label, 'Results for ' + r.label, S.resSec === r.label)).join('')) : '')
      + grp('Section properties', tb('go:secprops', 'props', 'Original | Revised', 'Section properties, original and revised, live under 2 · Sections', false))
      + grp('Export', tb('pdf', 'pdf', 'Export PDF', 'Write the design note'));
  } else if (S.tab === 'report') {
    p = grp('Report', tb('pdf', 'pdf', 'Export PDF', 'Write the design note') + tb('go:info', 'info', 'Project info', 'Names on the cover page'))
      + grp('Contents', `<div class="rnote">Cover, contents, <b>1 Design data</b> (all inputs and derived values with clauses), <b>2 Section properties</b>, <b>3 Classification</b>, <b>4 Design forces</b>, then one chapter per design check (Modules 4 to 15) with each clause, formula, value and verdict.</div>`);
  } else {
    p = S.meta.modules.filter((m) => !m.ready).map((m) => grp(`Module ${m.number}`, `<button class="tb" disabled title="${esc(m.name)}: planned">${icon(MODULE_ICON[m.key] || 'lock')}<span>${esc(m.name)}</span></button>`)).join('')
      || grp('Next', `<div class="rnote">Every module of the composite I-girder is built (1 to 15). Next: steel tub (box) girders to IRC:SP:143.</div>`)
      + grp('Plan', `<div class="rnote">Each module is built, checked against your Excel design note, and signed off before the next one starts.</div>`);
  }
  $('#rpanel').innerHTML = `<div class="rpanel">${p}</div>`;
}

/* ---------------- left navigation ---------------- */
function nav() {
  const st = S.st, row = (page, ic, label, extra = '', cls = '') => `<div class="nrow ${cls}${S.page === page ? ' active' : ''}" data-go="${page}">${ic ? icon(ic, 18) : ''}<span>${label}</span><span class="st">${extra}</span></div>`;
  const prev = st.previews, res = st.results;
  const dd = st.derived.length ? '<span class="dot ok" title="Inputs valid"></span>' : '<span class="dot bad" title="Check the inputs"></span>';
  let h = `<div class="ptitle">Project</div><div class="nav">${row('welcome', 'home', 'Start')}${row('info', 'info', 'Project info')}</div>`;
  h += `<div class="ptitle">1 · Design data</div><div class="nav">${row('dd:bridge', 'geometry', 'Bridge in 3D', S.st.bridge && S.st.bridge.errors.length ? '<span class="dot bad" title="Check the layout"></span>' : '')}${row('dd:spans', 'geometry', 'Spans and supports')}${row('dd:girders', 'section', 'Girders, splices, zones')}${row('dd:bracing', 'check', 'Diaphragms, bracing, stoppers')}${row('dd:stiff', 'flange', 'Stiffeners')}${row('dd:geometry', 'geometry', 'Deck geometry', dd)}${row('dd:deck', 'deck', 'Deck slab')}${row('dd:materials', 'steel', 'Materials')}${row('dd:connections', 'studs', 'Studs and welds')}</div>`;
  h += `<div class="ptitle">2 · Sections</div><div class="nav">${row('secprops', 'props', 'Section properties')}` + Object.keys(st.project.sections).map((n, _, all) => row('sec:' + n, 'section', esc(n), (prev[n] && prev[n].class ? `<span class="pill grey">${prev[n].class}</span>` : '<span class="dot bad"></span>')
      + (all.length > 1 ? `<button class="nbin" data-cmd="delsec:${esc(n)}" title="Delete section ${esc(n)}">${icon('delete', 14)}</button>` : ''))).join('')
    + `<div class="nrow sub" data-cmd="addSection" style="color:var(--acc)">+ Add section</div></div>`;
  const fl = (S.fd || st.project.forces).locations;
  h += `<div class="ptitle">3 · Forces</div><div class="nav">${row('forces', 'axes', 'Axes and signs', (st.forces_warnings || []).length ? '<span class="dot bad" title="Check the sign of My"></span>' : '')}`
    + fl.map((l, i) => row('forces:' + i, 'location', esc(l.name), `<span class="pill ${fFilled(l) ? 'ok' : 'grey'}">${fFilled(l)}</span>`
      + (fl.length > 1 ? `<button class="nbin" data-cmd="delloc:${i}" title="Delete location ${esc(l.name)}">${icon('delete', 14)}</button>` : ''))).join('')
    + `<div class="nrow sub" data-cmd="addLoc" style="color:var(--acc)">+ Add location</div></div>`;
  const ck = st.results && st.results.checks, vd = (mk) => {
    if (!ck || !ck.summary) return '<span class="pill grey">not run</span>';
    const rows = ck.summary.filter((x) => (Array.isArray(mk) ? mk : [mk]).includes(x.module));
    if (!rows.length) return '<span class="pill grey">–</span>';
    const bad = rows.some((x) => x.verdict === 'NOT OK'), warn = rows.some((x) => x.verdict === 'WARNING');
    const mx = Math.max(...rows.map((x) => x.utilisation || 0));
    return `<span class="pill ${bad ? 'bad' : warn ? 'warn' : 'ok'}">${bad ? 'NOT OK' : (mx ? mx.toFixed(2) : 'OK')}</span>`;
  };
  h += `<div class="ptitle">4–15 · Design checks</div><div class="nav">${row('chk:inputs', 'check', 'Check inputs')}${row('chk:summary', 'results', 'Summary', ck ? (ck.summary.some((x) => x.verdict === 'NOT OK') ? '<span class="dot bad"></span>' : '<span class="dot ok"></span>') : '')}${row('chk:basis', 'classify', 'Basis of design')}${row('chk:uls', MODULE_ICON.uls_shear || 'check', '4 + 5 · ULS Design Check', vd(['uls_shear', 'uls_flexure']))}`
    + S.meta.modules.filter((m) => CHK_KEYS.includes(m.key) && !ULS_MODS.includes(m.key)).map((m) => row('chk:' + m.key, MODULE_ICON[m.key] || 'check', `${m.number} · ${esc(m.name)}`, vd(m.key))).join('') + '</div>';
  h += `<div class="ptitle">Output</div><div class="nav">${row('results', 'results', 'Results', res ? '<span class="pill ok">up to date</span>' : '<span class="pill grey">not run</span>')}${row('report', 'pdf', 'Report')}</div>`;
  h += `<div class="ptitle">Coming next</div><div class="nav">` + S.meta.modules.filter((m) => !m.ready).map((m) => `<div class="nrow disabled">${icon(MODULE_ICON[m.key] || 'lock', 18)}<span>${m.number} · ${esc(m.name)}</span></div>`).join('') + '</div>';
  $('#left').innerHTML = h;
}

/* ---------------- pages ---------------- */
const PAGES = {
  'dd:geometry': {title: 'Geometry', sub: 'Spans, girder layout and deck width', icon: 'geometry', groups: ['Geometry']},
  'dd:deck': {title: 'Deck slab', sub: 'Slab, deck sheet, wearing coat and modular ratios', icon: 'deck', groups: ['Deck slab']},
  'dd:materials': {title: 'Materials', sub: 'Concrete to IRC:112 and structural steel to IS 2062', icon: 'steel', groups: ['Concrete', 'Structural steel (IS 2062)']},
  'dd:connections': {title: 'Studs and welds', sub: 'Shear studs, reinforcement and weld metal', icon: 'studs', groups: ['Studs, rebar and welds']},
};
const head = (ic, title, sub, right = '') => `<div class="phead"><div class="ic">${icon(ic, 28)}</div><div><h1>${title}</h1><div class="sub">${sub}</div></div><div class="right">${right}</div></div>`;

function page() {
  const c = $('#content'), p = S.page;
  let h = '';
  if (p === 'welcome') h = pWelcome();
  else if (p === 'info') h = pInfo();
  else if (typeof LYPAGES !== 'undefined' && LYPAGES[p]) h = pLayout(p);
  else if (PAGES[p]) h = pDesign(p);
  else if (p === 'secprops') h = pSecProps();
  else if (p.startsWith('sec:')) h = pSection(p.slice(4));
  else if (p === 'forces') h = pForcesHome();
  else if (p.startsWith('forces:')) h = pForcesLoc(+p.slice(7));
  else if (p === 'chk:inputs') h = pCheckInputs();
  else if (p === 'chk:summary') h = pCheckSummary();
  else if (p === 'chk:basis') h = pBasis();
  else if (p === 'chk:uls' || ULS_MODS.some((k) => p === 'chk:' + k)) h = pUlsCombined();
  else if (p.startsWith('chk:')) h = pCheckModule(p.slice(4));
  else if (p === 'results') h = pResults();
  else if (p === 'report') h = pReport();
  const keep = S._shown === p ? c.scrollTop : 0;   // same page re-drawn (End/Mid, Revised/Original): stay where you are (v0.21.4)
  c.innerHTML = `<div class="page${p === 'secprops' || p.startsWith('sec:') ? ' pwide' : ''}">${h}</div>`;   // v0.21.6: sheet-3 table needs the width
  c.scrollTop = keep; S._shown = p;
  $('#main').classList.toggle('noright', p === 'welcome' || p === 'secprops');
  $('#main').classList.remove('wide');
  inspector();
  bindPage();
}

function pWelcome() {
  const st = S.st, rec = st.recent || [];
  const mods = S.meta.modules.map((m) => `<div class="mtile${m.ready ? '' : ' soon'}" ${m.ready ? `data-go="${m.key === 'design_data' ? 'dd:geometry' : m.key === 'forces' ? 'forces' : CHK_KEYS.includes(m.key) ? 'chk:' + m.key : 'sec:' + Object.keys(st.project.sections)[0]}"` : ''}>
      <div class="top">${icon(MODULE_ICON[m.key] || 'lock', 26)}<span class="nm">${m.number} · ${esc(m.name)}</span></div>
      <div>${m.ready ? `<span class="pill ${m.status === 'Final' ? 'ok' : 'draft'}">${m.status === 'Final' ? '🔒 ' : ''}${m.status} v${m.version}</span>` : '<span class="pill grey">planned</span>'}</div>
      <div class="codes">${m.codes.map(esc).join('<br>') || '&nbsp;'}</div></div>`).join('');
  return `<div class="hero"><h1>Design steel composite bridge girders<br>to IRC, with every step on paper.</h1>
      <p>Enter the deck and the girder plates, see the section drawn as you type, and get a design note with each clause, formula and value, ready to submit.</p>
      <div class="acts"><button class="big prim" data-cmd="new">${icon('new', 18)} New project</button><button class="big" data-cmd="open">${icon('open', 18)} Open project…</button><button class="big" data-cmd="example">${icon('example', 18)} Try the PP83-PP84 example</button></div>
      ${SK.hero()}</div>
    <div class="grid2" style="grid-template-columns:2fr 1fr">
      <div class="card"><h2>Modules <span class="hint">built and signed off one at a time</span></h2><div class="tiles">${mods}</div></div>
      <div class="card"><h2>${icon('open', 18)} Recent projects</h2><div class="recent">${rec.length ? rec.map((f) => `<button data-open="${esc(f)}">${icon('steel', 18)}<span><b>${esc(f.split(/[\\/]/).pop())}</b><div class="p">${esc(f)}</div></span></button>`).join('') : '<div class="mut" style="padding:8px">Projects you save or open appear here.</div>'}</div>
      <h2 style="margin-top:16px">${icon('info', 18)} How it works</h2>
      <ol class="mut" style="margin:0;padding-left:18px;line-height:1.8"><li>Fill in <b>1 · Design data</b></li><li>Draw each section in <b>2 · Sections</b></li><li>Paste the forces in <b>3 · Forces</b></li><li>Set the <b>Check inputs</b> (stiffeners, studs, fatigue)</li><li>Press <b>Run</b> (F5) and read <b>Design checks</b></li><li><b>Export PDF</b> for the design note</li></ol></div>
    </div>`;
}

function pInfo() {
  const i = S.st.project.info, f = (k, l, ph = '') => `<div class="field"><label>${l}</label><div class="inp" style="flex:2"><input style="width:100%;text-align:left" data-info="${k}" value="${esc(i[k])}" placeholder="${ph}"></div></div>`;
  return head('info', 'Project information', 'Shown on the cover and in the header of every report page')
    + `<div class="card"><h2>Names</h2><div style="display:grid;gap:2px;max-width:720px">${f('client', 'Client')}${f('project', 'Project')}${f('structure', 'Structure', 'e.g. PP83-PP84 inner girder')}${f('designed_by', 'Designed by')}${f('checked_by', 'Checked by')}${f('logo_path', 'Logo (PNG or JPG path)', 'optional')}</div></div>`;
}

function fieldHtml(fl, d) {
  const v = d[fl.name];
  if (fl.factor == null) {
    const opts = fl.name === 'concrete_grade' ? S.meta.concrete_grades : fl.name === 'web_method'
      ? [['amd1', 'IRC:22 Amd. 1 (2017)'], ['sp120', 'IRC:SP:120 Annexure 2 (Excel note)']]
      : fl.name === 'web_stress' ? [['yield', 'At yield'], ['actual', 'Actual stresses']]
      : fl.name === 'web_r1' ? [['axial', 'Axial force only (IRC:24 Note 5)'], ['bending', 'Average web bending stress']]
      : fl.name === 'construction' ? [['unpropped', 'Un-propped'], ['propped', 'Propped']]
      : fl.name === 'aggregate' ? [['quartzite', 'Granite (1.0)'], ['limestone', 'Limestone (0.9)'], ['sandstone', 'Sandstone (0.7)'], ['basalt', 'Basalt (1.2)']]
      : S.meta.steel_grades;
    return `<div class="field"><label>${esc(fl.label)}</label><div class="inp"><select data-f="${fl.name}">${opts.map((o) => { const [val, txt] = Array.isArray(o) ? o : [o, o]; return `<option value="${val}"${val === v ? ' selected' : ''}>${esc(txt)}</option>`; }).join('')}</select></div></div>`;
  }
  const shown = Number((v / fl.factor).toFixed(fl.decimals));
  return `<div class="field"><label>${esc(fl.label)}${pickSrc(fl.name)}</label>${pickInp(fl.name, shown, `data-f="${fl.name}"`, fl.unit || '')}</div>`;
}
/* IS / IRC code values as a drop-down on a number input (v0.16). The number input keeps
   its data-f / data-ck attribute, so saving is unchanged; "Other" shows it for typing. */
function pickSrc(name) {
  const p = S.meta.picks && S.meta.picks[name];
  return p ? `<span class="fh">Code values: ${esc(p.source)}</span>` : '';
}
function pickInp(name, shown, attr, unit) {
  const p = S.meta.picks && S.meta.picks[name];
  const num = (hide) => `<input type="number" step="any" ${attr} value="${shown}"${hide ? ' style="display:none"' : ''}><span class="u"${hide ? ' style="display:none"' : ''}>${esc(u(unit))}</span>`;
  if (!p) return `<div class="inp">${num(false)}</div>`;
  const hit = p.options.find(([v]) => Math.abs(v - shown) < 1e-9);
  const opts = p.options.map(([v, l]) => `<option value="${v}"${hit && hit[0] === v ? ' selected' : ''}>${esc(l)}</option>`).join('')
    + (p.strict && hit ? '' : `<option value="other"${hit ? '' : ' selected'}>${p.strict ? `${shown} (not a code value)` : 'Other, type a value'}</option>`);
  return `<div class="inp pk"><select class="pick" title="${esc(p.source)}">${opts}</select>${num(!!hit || p.strict)}</div>`;
}
document.addEventListener('change', (e) => {
  const sel = e.target;
  if (sel.classList && sel.classList.contains('c123')) {
    const c = S.meta.c123.cases[+sel.value]; if (!c) return;
    const pre = sel.dataset.pre || '';
    ['c1', 'c2', 'c3'].forEach((k, j) => { const el = document.querySelector(`[data-ck="${pre + k}"]`); if (el) { el.value = c[2 + j]; el.dispatchEvent(new Event('input', {bubbles: true})); } });
    const kk = pre ? null : document.querySelector('[data-ck="K_LT"]'); if (kk) { kk.value = c[1]; kk.dispatchEvent(new Event('input', {bubbles: true})); const ps = kk.parentElement.querySelector('select.pick'); if (ps) { const o = [...ps.options].find((x) => Math.abs(+x.value - c[1]) < 1e-9); ps.value = o ? o.value : 'other'; kk.style.display = o ? 'none' : ''; } }
    return;
  }
  if (!sel.classList || !sel.classList.contains('pick')) return;
  const inp = sel.parentElement.querySelector('input'), un = sel.parentElement.querySelector('.u');
  if (sel.value === 'other') { inp.style.display = ''; if (un) un.style.display = ''; inp.focus(); inp.select(); return; }
  inp.style.display = 'none'; if (un) un.style.display = 'none';
  inp.value = sel.value; inp.dispatchEvent(new Event('input', {bubbles: true}));
});

function sketchesFor(p) {
  const st = S.st, d = st.project.design, g = st.project.sections[Object.keys(st.project.sections)[0]];
  const der = Object.fromEntries(st.derived.map((r) => [r.key, r]));
  if (p === 'dd:geometry') return `<div class="card"><h2>${icon('geometry', 18)} Elevation</h2><div class="sketch" id="skA">${SK.elevation(d)}</div></div>
      <div class="card"><h2>${icon('deck', 18)} Deck cross-section <span class="hint">to scale · highlighted girder is the one being designed</span></h2><div class="sketch" id="skB">${SK.deckSection(d, st.project.girder, g)}</div></div>`;
  if (p === 'dd:deck') return `<div class="grid2"><div class="card"><h2>${icon('deck', 18)} Slab over the girder</h2><div class="sketch" id="skA">${SK.slabDetail(d, st.project.girder, g)}</div><div class="cap2">Equivalent steel widths b/m are used for the composite section properties.</div></div>
      <div class="card"><h2>${icon('inner', 18)} Effective width, IRC:22 cl. 603.2.1</h2>${effCard(der, d)}</div></div>`;
  if (p === 'dd:materials' && der.fck) return `<div class="grid2"><div class="card"><h2>${icon('concrete', 18)} Concrete ${esc(d.concrete_grade)}</h2><div class="sketch" id="skA">${SK.concreteCube({grade: d.concrete_grade, fck: der.fck.result, fctm: der.fctm.result, Ecm: der.Ecm_table.result})}</div></div>
      <div class="card"><h2>${icon('steel', 18)} Steel ${esc(d.steel_grade)} <span class="hint">yield stress by plate thickness</span></h2><div class="sketch" id="skB">${SK.fyBars([der.fy1.result, der.fy2.result, der.fy3.result], der.fu.result)}</div></div></div>`;
  if (p === 'dd:connections') return `<div class="card"><h2>${icon('weld', 18)} Studs and fillet welds</h2><div class="sketch" id="skA">${SK.studWeld(d)}</div>${der.f_wd ? `<div class="cap2">Design shear strength of a shop fillet weld f<sub>wd</sub> = <b>${fnum(der.f_wd.result)} MPa</b> (IRC:24 cl. 512.4.5.1.1)</div>` : ''}</div>`;
  return '';
}
function effCard(der, d) {
  if (!der.b_eff_inner) return '<div class="mut">Fix the inputs to see the effective width.</div>';
  const row = (lab, f, v, on) => `<div class="dv" style="${on ? 'background:var(--acc2)' : ''}"><span class="t"><b>${lab}</b><span class="c">${f}</span></span><span class="v">${f0(v)} mm</span></div>`;
  return row('Inner girder', 'min(Lo/4, B)', der.b_eff_inner_irc22.result, S.st.project.girder === 'inner') + row('Outer girder', 'min(Lo/8, B/2) + min(B0, Lo/8)', der.b_eff_outer_irc22.result, S.st.project.girder === 'outer')
    + (d.b_eff_override > 0 ? `<div class="banner" style="margin-top:10px">${icon('warn', 18)}<div><b>Override in use</b>The design uses ${f0(d.b_eff_override)} mm. Set the override to 0 to use IRC:22.</div></div>` : '')
    + `<div class="cap2">Lo = ${f0(d.span_eff)} mm, B = ${f0(d.spacing)} mm, B0 = ${f0(d.cantilever)} mm</div>`;
}

function pDesign(p) {
  const cfg = PAGES[p], d = S.st.project.design;
  const groups = S.meta.groups.filter((g) => cfg.groups.includes(g.title));
  const err = S.errors.design;
  return head(cfg.icon, cfg.title, cfg.sub, `<span class="seg"><button data-cmd="girder:inner" class="${S.st.project.girder === 'inner' ? 'on' : ''}">Inner girder</button><button data-cmd="girder:outer" class="${S.st.project.girder === 'outer' ? 'on' : ''}">Outer girder</button></span>`)
    + `<div id="ddBanner">${err ? banner(err) : ''}</div><div id="ddSketch">${sketchesFor(p)}</div>`
    + groups.map((g) => `<div class="card"><h2>${esc(g.title)}</h2><div class="fields">${g.fields.map((fl) => fieldHtml(fl, d)).join('')}</div></div>`).join('');
}
const banner = (errs) => `<div class="banner bad">${icon('warn', 18)}<div><b>Check this input</b>${errs.map(esc).join('<br>')}<div class="mut" style="margin-top:2px">The last valid values are kept until this is fixed.</div></div></div>`;

function plateRows(side, plates) {
  return plates.map((pl, i) => `<div class="plate"><span class="tag">${side === 'top' ? 'Top' : 'Bottom'} plate ${i + 1}</span>
      <div class="inp"><input type="number" step="any" data-pl="${side}.${i}.b" value="${pl.b}"><span class="u">b</span></div><span class="x">×</span>
      <div class="inp"><input type="number" step="any" data-pl="${side}.${i}.t" value="${pl.t}"><span class="u">t</span></div>
      ${plates.length > 1 ? `<button class="iconbtn" data-delpl="${side}.${i}" title="Remove this plate">${icon('delete', 16)}</button>` : ''}</div>`).join('')
    + `<button class="addplate" data-addpl="${side}">+ Add ${side} plate</button>`;
}
function pSection(name) {
  const g = S.st.project.sections[name];
  if (!g) return '<div class="empty">Section not found.</div>';
  const err = S.errors['sec:' + name];
  return head('section', `Section: ${esc(name)}`, 'Welded plate girder. Plates are listed from the web outward.', `<span class="seg">${['welded', 'rolled'].map((t) => `<button data-ftype="${t}" class="${g.flange_type === t ? 'on' : ''}">${t === 'welded' ? 'Welded flanges' : 'Rolled'}</button>`).join('')}</span>`)
    + `<div id="secBanner">${err ? banner(err) : ''}</div>
    <div class="grid2" style="grid-template-columns:1.1fr 1fr">
      <div class="card"><h2>${icon('section', 18)} Drawn to scale <span class="hint">with the deck acting compositely</span></h2><div class="sketch" id="secSketch">${SK.girder(g, {deck: S.st.deck, width: 460, height: 460})}</div></div>
      <div>
        <div class="card" id="kpis">${kpis(name)}</div>
        <div class="card"><h2>${icon('flange', 18)} Top flange</h2><div class="plates">${plateRows('top', g.top)}</div></div>
        <div class="card"><h2>${icon('section', 18)} Web</h2><div class="plates"><div class="plate"><span class="tag">Web</span>
          <div class="inp"><input type="number" step="any" data-web="web_d" value="${g.web_d}"><span class="u">d</span></div><span class="x">×</span>
          <div class="inp"><input type="number" step="any" data-web="web_t" value="${g.web_t}"><span class="u">tw</span></div>
          <span class="grow"></span><div class="inp"><select data-web="grade">${S.meta.steel_grades.map((o) => `<option${o === g.grade ? ' selected' : ''}>${o}</option>`).join('')}</select></div></div></div></div>
        <div class="card"><h2>${icon('flange', 18)} Bottom flange</h2><div class="plates">${plateRows('bottom', g.bottom)}</div></div>
      </div></div><div id="secXl">${secXl(name)}</div>`;
}
function secXl(name) {
  const M = S.st.moduli || {};
  const t = M[name] ? xlTable(M, [name]) : '';
  return t ? t + `<p class="mut" style="margin:-6px 0 12px">All sections side by side, with the gross vs effective comparison: <a href="#" data-go="secprops">Section properties</a>.</p>` : '';
}
function kpis(name) {
  const pv = S.st.previews[name] || {};
  const k = (lab, v, unit) => `<div class="kpi"><div class="k">${lab}</div><div class="v">${v}<small>${unit}</small></div></div>`;
  return `<h2>At a glance <span class="hint">steel section alone</span></h2><div class="kpis">${k('Depth', f0(pv.depth), 'mm')}${k('Area', f0(pv.A), 'mm²')}${k('Steel weight', pv.mass ? pv.mass.toFixed(0) : '–', 'kg/m')}${k('Class (as built)', pv.class || '–', '')}</div>`;
}

/* Section properties with Zp and Ze, live (v0.20.0, Viraj 2026-12-21: "where did section properties go", Excel Zp/Ze differ).
   Added beside Results, which stays as it was. */
const MODROWS = [['A', 'Area', 'A', 'mm2'], ['I', 'Second moment of area', 'I', 'mm4'], ['ybot', 'NA above bottom of steel', 'y<sub>bot</sub>', 'mm'],
  ['ytop', 'NA below top of girder', 'y<sub>top</sub>', 'mm'], ['Ztop', 'Elastic modulus, top of girder', 'Z<sub>top</sub>', 'mm3'],
  ['Zbot', 'Elastic modulus, bottom of girder', 'Z<sub>bot</sub>', 'mm3'], ['Ze', 'Elastic modulus Ze = min(Z<sub>top</sub>, Z<sub>bot</sub>)', 'Z<sub>e</sub>', 'mm3'],
  ['Zp', 'Plastic modulus', 'Z<sub>p</sub>', 'mm3'], ['beta', 'β<sub>b</sub> = Ze/Zp (Semi-Compact), 1.0 (Plastic, Compact)', 'β<sub>b</sub>', ''],
  ['Md', 'Md = min(β<sub>b</sub> Zp, 1.2 Ze) f<sub>y</sub>/γ<sub>m0</sub> (no LTB)', 'M<sub>d</sub>', 'kNm']];
function pSecProps() {
  const M = S.st.moduli || {}, names = Object.keys(M);
  const sci = (v) => v == null ? '–' : Math.abs(v) >= 1e6 ? Number(v).toExponential(4).replace('e+', ' × 10^').replace(/\^(\d+)/, (_, d) => '<sup>' + d + '</sup>') : Number(v).toLocaleString('en-US', {maximumFractionDigits: Math.abs(v) < 10 ? 3 : 0});
  const card = (n) => {
    const m = M[n];
    if (!m || m.error || !m.gross) return `<div class="card"><h2>${icon('section', 18)} ${esc(n)}</h2><p class="mut">${m && m.error ? 'Not available: ' + esc(m.error) : 'Check the section inputs.'}</p></div>`;
    const cols = [['gross', 'Steel, gross'], ['effective', 'Steel, effective (used in ULS)'], ['long', `Composite long-term (m = ${m.m_long})`], ['short', `Composite short-term (m = ${m.m_short})`]];
    const diff = (k) => {
      const a = m.gross[k], b = m.effective[k];
      if (a == null || b == null || !a) return '';
      const d = (b / a - 1) * 100;
      return Math.abs(d) < 0.05 ? '<span class="mut">same</span>' : `<span class="${Math.abs(d) >= 3 ? 'pill warn' : 'mut'}">${d > 0 ? '+' : ''}${d.toFixed(1)}%</span>`;
    };
    const rows = MODROWS.map(([k, lab, sym, un]) => `<tr${k === 'Ze' || k === 'Zp' ? ' class="hl"' : ''}><td>${lab}</td><td>${sym}</td>${cols.map(([c]) => `<td>${m[c][k] == null ? '<span class="mut">–</span>' : sci(m[c][k])}</td>`).join('')}<td>${diff(k)}</td><td class="u">${u(un)}</td></tr>`).join('');
    const why = [];
    const wm = m.web_method === 'sp120' ? 'IRC:SP:120 Annex 2 (d − 126 ε t<sub>w</sub>, as in the Excel design notes)' : 'IRC:22-2015 cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017): d<sub>c,eff</sub> = 120 ε t<sub>w</sub> / [(1 + (f<sub>cw</sub> − f<sub>tw</sub>)/f<sub>yw</sub>)(1 + f<sub>tw</sub>/f<sub>cw</sub>)]';
    if (m.hole) why.push(`The web is ${esc(m.class)} at f<sub>y</sub> = ${f0(m.fy)} MPa, so ${f1(m.hole[1])} mm of web, starting ${f1(m.hole[0])} mm below the top of the web, is left out of the effective section (IRC:22-2015 cl. 603.1.3(4)). Method in use: <b>${wm}</b>${m.web_method === 'sp120' ? '' : m.web_ratio >= 0.9999 ? ', web at yield (f<sub>cw</sub> = f<sub>yw</sub>)' : `, actual stresses (f<sub>cw</sub>/f<sub>yw</sub> = ${Number(m.web_ratio).toFixed(3)} from the construction moment)`}; change it under <a href="#" data-go="dd:materials">Design data › Materials › Slender web</a>. The composite columns leave out the same strip.`);
    if (m.trim) why.push(`The top flange outstand ${f1(m.trim.outstand)} mm is over the Semi-Compact limit ${f1(m.trim.limit)} mm, so the flange is cut back to ${f0(m.trim.b_eff)} mm wide (IRC:22 Amendment 1, cl. 603.1.1).`);
    if (!why.length) why.push('The section is not Slender, so the effective steel section is the gross section.');
    return `<div class="card"><h2>${icon('section', 18)} ${esc(n)} <span class="hint">steel class (construction) ${esc(m.class)} · f<sub>y</sub> ${f0(m.fy)} MPa · γ<sub>m0</sub> ${m.gamma_m0}</span></h2>
      <table class="tbl"><thead><tr><th>Property</th><th></th>${cols.map(([, l]) => `<th>${l}</th>`).join('')}<th>Effective vs gross</th><th></th></tr></thead><tbody>${rows}</tbody></table>
      <div class="note" style="margin-top:10px">${why.join('<br>')} Zp is the first moment of area about the equal-area axis of the steel section; Ze uses the fibre with the smaller Z. The ULS flexure checks (construction stage, Md and Md,LT) use the <b>effective</b> column; the composite stage uses the short-term Ze for the high-shear limit.</div></div>`;
  };
  return head('props', 'Section properties', '2 · Sections. Laid out like sheet 3 of your Excel design note. Updates as you type; no Run needed.')
    + (names.length ? xlTable(M, names) + `<h3 style="margin:22px 0 8px">Gross and effective, section by section</h3>` + names.map(card).join('') + propsWorking() : `<div class="card empty"><p>No sections yet.</p></div>`);
}
/* Revised/original tables and the part-by-part working, moved here from Results (Viraj 2026-12-21: "section properties in the Sections tab, not Results"). Needs Run. */
function propsWorking() {
  const res = S.st.results;
  if (!res) return `<div class="card"><h2>${icon('props', 18)} Revised and original tables, part by part</h2><p class="mut">Press <b>Run</b> to add the revised and original property tables and the part-by-part working (A·y, A·h², I<sub>0</sub>) for each section.</p><button class="tbtn run" data-cmd="run">▶&nbsp; Run now</button></div>`;
  const r = res.sections.find((x) => x.label === S.resSec) || res.sections[0]; S.resSec = r.label;
  const stages = S.resView === 'revised' ? r.revised : r.original;
  const chips = `<div class="chips" style="margin:0 0 10px">${res.sections.map((x) => `<button class="chip${x.label === r.label ? ' on' : ''}" data-res="${esc(x.label)}">${esc(x.label)} <span class="cl">${x.class}</span></button>`).join('')}</div>`;
  const tbl = `<table class="tbl"><thead><tr><th>Property</th>${stages.map((s) => `<th>${esc(s.name)}</th>`).join('')}</tr></thead><tbody>`
    + PROPS.map(([k, lab, un]) => `<tr><td>${lab} <span class="u">${u(un)}</span></td>${stages.map((s) => `<td>${fnum(s.props[k], un)}</td>`).join('')}</tr>`).join('') + '</tbody></table>';
  return `<h3 style="margin:22px 0 8px">Revised and original tables, part by part (from the last Run)</h3>${chips}
    <div class="card"><h2>${icon('props', 18)} ${esc(r.label)} section <span class="hint">${S.resView === 'revised' ? 'revised (ineffective web removed)' : 'original (gross)'}</span>
      <span class="seg" style="margin-left:10px"><button data-cmd="view:revised" class="${S.resView === 'revised' ? 'on' : ''}">Revised</button><button data-cmd="view:original" class="${S.resView === 'original' ? 'on' : ''}">Original</button></span></h2>${tbl}</div>`
    + compCard(r, stages);
}
/* Sheet-3 layout (Viraj 2026-12-21): Sr No | Sectional properties | Units | per section: Steel only, Composite m short, m long. SI units as the Excel. */
function xlTable(M, names) {
  /* v0.21.5 (Viraj 2026-12-21): original AND revised properties under one heading per section, so nobody needs
     Results for the final properties. Revised columns only when the section is revised (slender web strip and/or
     slender top flange cut back); otherwise the original columns alone. */
  const ok = names.filter((n) => M[n] && M[n].gross && !M[n].error);
  if (!ok.length) return '';
  const nf = (v, dp) => v == null || !Number.isFinite(v) ? '–' : Number(v).toFixed(dp);
  const sig = (v) => v == null || !Number.isFinite(v) ? '–' : (Math.abs(v) >= 1 ? Number(v).toFixed(4) : Number(v).toPrecision(4));
  const dash = '<span class="mut">--</span>';
  // column keys: original gross / short_gross / long_gross, revised effective / short / long
  const ORIG = ['gross', 'short_gross', 'long_gross'], REV = ['effective', 'short', 'long'];
  const steelCol = (c) => c === 'gross' || c === 'effective', rev = (c) => REV.includes(c);
  const mm = (m, c) => c.startsWith('short') ? m.m_short : m.m_long;
  const comp = (fn) => (m, c) => steelCol(c) ? null : fn(m, c);
  const P = (m, k) => m.plates[k];
  const bt = (m, c) => c === 'effective' && m.plates_eff ? m.plates_eff.bt : P(m, 'bt');
  const At = (m, c) => c === 'effective' && m.plates_eff ? m.plates_eff.At : P(m, 'At');
  const Aw = (m, c) => !rev(c) ? P(m, 'Aw_gross') : c === 'effective' && m.plates_eff ? m.plates_eff.Aw : P(m, 'Aw');
  const R = [
    ['Top flange width', 'm', (m, c) => bt(m, c) / 1e3, 3], ['Top flange thickness', 'm', (m) => P(m, 'tt') / 1e3, 3],
    ['Web thickness', 'm', (m) => P(m, 'tw') / 1e3, 3], ['Web depth (effective in revised columns)', 'm', (m, c) => Aw(m, c) / P(m, 'tw') / 1e3, 3],
    ['Bottom flange width', 'm', (m) => P(m, 'bb') / 1e3, 3], ['Bottom flange thickness', 'm', (m) => P(m, 'tb') / 1e3, 3],
    ['Top flange area', 'm2', (m, c) => At(m, c) / 1e6, 's'], ['Web area', 'm2', (m, c) => Aw(m, c) / 1e6, 's'],
    ['Bottom flange area', 'm2', (m) => P(m, 'Ab') / 1e6, 's'], ['Steel section area', 'm2', (m, c) => (At(m, c) + Aw(m, c) + P(m, 'Ab')) / 1e6, 's'],
    ['Area of deck', 'm2', comp((m) => m.deck.b_eff * m.deck.t / 1e6), 's'], ['Thickness of deck', 'm', comp((m) => m.deck.t / 1e3), 4],
    ['Effective deck width', 'm', comp((m) => m.deck.b_eff / 1e3), 3], ['Effective deck area (÷ m)', 'm2', comp((m, c) => m.deck.b_eff * m.deck.t / mm(m, c) / 1e6), 's'],
    ['Total area of section', 'm2', (m, c) => m[c].A / 1e6, 's'], ['I<sub>yy</sub>', 'm4', (m, c) => m[c].I / 1e12, 's'],
    ['y<sub>bot</sub>', 'm', (m, c) => m[c].ybot / 1e3, 4], ['y<sub>top,girder</sub>', 'm', (m, c) => m[c].ytop / 1e3, 4],
    ['y<sub>top,deck</sub>', 'm', comp((m, c) => m[c].Ztop_deck ? m[c].I / m[c].Ztop_deck / 1e3 : null), 4],
    ['Z<sub>bot</sub>', 'm3', (m, c) => m[c].Zbot / 1e9, 's'], ['Z<sub>top,girder</sub>', 'm3', (m, c) => m[c].Ztop / 1e9, 's'],
    ['Z<sub>top,deck</sub>', 'm3', comp((m, c) => m[c].Ztop_deck != null ? m[c].Ztop_deck / 1e9 : null), 's'],
    ['Z<sub>e</sub> = min(Z<sub>bot</sub>, Z<sub>top,girder</sub>)', 'm3', (m, c) => m[c].Ze / 1e9, 's', true],
    ['Z<sub>p</sub> (plastic modulus)', 'm3', (m, c) => steelCol(c) ? m[c].Zp / 1e9 : null, 's', true],
    ['β<sub>b</sub> = Z<sub>e</sub>/Z<sub>p</sub> (Semi-Compact, or Slender with the web made effective), 1.0 otherwise', '', (m, c) => steelCol(c) ? m[c].beta : null, 3],
    ['M<sub>d</sub> = min(β<sub>b</sub> Z<sub>p</sub>, 1.2 Z<sub>e</sub>) f<sub>y</sub>/γ<sub>m0</sub>, no LTB', 'kNm', (m, c) => steelCol(c) ? m[c].Md : null, 0, true],
  ];
  const cols = (n) => M[n].revised ? [...ORIG, ...REV] : ORIG;
  const why = (m) => [m.hole ? 'slender web' : '', m.trim ? 'slender top flange' : ''].filter(Boolean).join(' + ');
  const th1 = ok.map((n) => `<th colspan="${cols(n).length}" class="c xlsec">${esc(n)} section</th>`).join('');
  const th2 = ok.map((n) => `<th colspan="3" class="c xlsub">Original</th>` + (M[n].revised ? `<th colspan="3" class="c xlsub xlrev">Revised (${why(M[n])})</th>` : '')).join('');
  const th3 = ok.map((n) => cols(n).filter(steelCol).map((c) => `<th rowspan="2" class="c xlsub${rev(c) ? ' xlrev' : ''}">Steel only</th><th colspan="2" class="c xlsub${rev(c) ? ' xlrev' : ''}">Composite</th>`).join('')).join('');
  const th4 = ok.map((n) => cols(n).filter((c) => !steelCol(c)).map((c) => `<th class="c xlsub${rev(c) ? ' xlrev' : ''}">${mm(M[n], c)}</th>`).join('')).join('');
  const body = R.map(([lab, un, fn, dp, hl], i) => `<tr${hl ? ' class="hl"' : ''}><td class="c">${i + 1}</td><td class="xll">${lab}</td><td class="c">${un ? u(un) : ''}</td>`
    + ok.map((n) => cols(n).map((c) => { const v = fn(M[n], c); return `<td class="r xlv${steelCol(c) ? ' xlfirst' : ''}${rev(c) ? ' xlrevv' : ''}">${v == null ? dash : dp === 's' ? sig(v) : nf(v, dp)}</td>`; }).join('')).join('') + '</tr>').join('');
  const none = ok.filter((n) => !M[n].revised);
  return `<div class="card"><h2>${icon('props', 18)} Sectional properties <span class="hint">original (gross) and, where the section is revised, revised (as used in the checks) · composite with the slab ÷ modular ratio m</span></h2>
    <div style="overflow-x:auto"><table class="tbl xltbl"><thead><tr><th rowspan="4" class="c">Sr No</th><th rowspan="4" class="xll">Sectional properties</th><th rowspan="4" class="c">Units</th>${th1}</tr><tr>${th2}</tr><tr>${th3}</tr><tr>${th4}</tr></thead><tbody>${body}</tbody></table></div>
    <div class="note" style="margin-top:8px">Rows 1 to 22 follow sheet 3 of the Excel design note. Rows 23 to 26 add the values the ULS flexure check uses. y<sub>bot</sub> is from the bottom of steel; y<sub>top</sub> are from the neutral axis.
    Revised columns leave out the ineffective web strip (IRC:22-2015 cl. 603.1.3(4), Fig. 4b, Amendment No. 1, July 2017) and, in the steel-only column, cut a slender top flange back (Amendment No. 1, cl. 603.1.1); the checks use the revised values.${none.length ? ` ${none.map(esc).join(', ')}: not revised, so the original properties are the final ones.` : ''}</div></div>`;
}

const PROPS = [['A', 'Area', 'mm2'], ['I', 'Second moment of area I', 'mm4'], ['ybot', 'y bottom', 'mm'], ['ytop_girder', 'y top of girder', 'mm'], ['ytop_deck', 'y top of deck', 'mm'],
  ['Zbot', 'Z bottom', 'mm3'], ['Ztop_girder', 'Z top of girder', 'mm3'], ['Ztop_deck', 'Z top of deck', 'mm3']];
const LADDER = ['Plastic', 'Compact', 'Semi-Compact', 'Slender'];
function pResults() {
  const res = S.st.results;
  if (!res) return head('results', 'Results', 'Section classification and web revision')
    + `<div class="card empty">${SK.emptyArt()}<h2 style="justify-content:center">Nothing calculated yet</h2><p>Press <b>Run</b> to calculate every section with the current inputs.</p><button class="tbtn run" data-cmd="run">▶&nbsp; Run now</button></div>`;
  const r = res.sections.find((x) => x.label === S.resSec) || res.sections[0]; S.resSec = r.label;
  const stages = S.resView === 'revised' ? r.revised : r.original;
  const chips = `<div class="chips">${res.sections.map((x) => `<button class="chip${x.label === r.label ? ' on' : ''}" data-res="${esc(x.label)}">${esc(x.label)} <span class="cl">${x.class}</span></button>`).join('')}</div>`;
  const steel = (S.resView === 'revised' ? r.revised : r.original)[0].props;
  const recs = r.records.map(recHtml).join('');
  return head('results', 'Results', 'Module 2 · Section classification and web revision. The original and revised section properties are under 2 · Sections › Section properties.', chips)
    + `<div class="grid2" style="grid-template-columns:1fr 1.25fr">
      <div class="card"><h2>${icon('section', 18)} ${esc(r.label)} section</h2><div class="sketch">${SK.girder(r.girder, {deck: r.deck, hole: S.resView === 'revised' ? r.hole : null, yna: steel.yna, width: 430, height: 430})}</div>
        <div class="cap2">${r.hole ? 'Hatched: ineffective web strip (IRC:22-2015 cl. 603.1.3(4), Fig. 4b, Amendment No. 1, July 2017). Dashed: neutral axis of the steel section.' : 'Dashed: neutral axis of the steel section.'}</div></div>
      <div><div class="card"><h2>${icon('classify', 18)} Classification</h2><div class="bigclass"><div><div class="mut">Section class for design</div><div class="cls">${r.class}</div></div>
          ${r.class !== r.class_original ? `<span class="pill info">as built: ${r.class_original}</span>` : ''}</div>
          <div class="ladder">${LADDER.map((l) => `<span class="${l === r.class ? 'on' : ''}">${l}</span>`).join('')}</div>
          ${r.hole ? `<div class="banner" style="margin:12px 0 0">${icon('warn', 18)}<div><b>Slender web made effective</b>${f0(r.hole[1])} mm of web, starting ${f0(r.hole[0])} mm below the top of the web, is left out of the revised properties.</div></div>` : ''}</div>
        <div class="card"><h2>${icon('props', 18)} Section properties</h2><p>Section properties now live under <b>2 · Sections</b>, laid out like sheet 3 of your Excel, with the revised and original tables and the part-by-part working below it.</p>
          <button class="tbtn" data-go="secprops">${icon('props', 16)}&nbsp; Open Sections › Section properties</button></div></div></div>`
    + classCard(r) + webCard(r)
    + `<div class="card"><h2>${icon('classify', 18)} Checks, clause by clause</h2>${recs}</div>`;
}
const f1 = (v) => v == null ? '–' : Number(v).toLocaleString('en-US', {minimumFractionDigits: 1, maximumFractionDigits: 1});
const f2 = (v) => Number(v).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const f4 = (v) => Number(v).toFixed(4);
const clsPill = (c) => c === '-' ? '<span class="mut">–</span>' : `<span class="pill ${c === 'Slender' ? 'bad' : c === 'Semi-Compact' ? 'info' : 'ok'}">${c}</span>`;
function classCard(r) {
  const t = r.class_table, groups = ['Top flange', 'Bottom flange', 'Web'];
  let body = '';
  for (const el of groups) {
    const rows = t.rows.filter((x) => x.element === el);
    rows.forEach((x, i) => {
      const lim = x.limits ? x.limits.map((v) => `<td>${f1(v)}</td>`).join('') : '<td colspan="3" class="na">Not applicable</td>';
      const partSpan = rows.filter((y) => y.part === x.part).length, firstOfPart = rows.findIndex((y) => y.part === x.part) === i;
      body += `<tr class="${x.applies ? 'gov' : 'ref'}">${i === 0 ? `<td rowspan="${rows.length}" class="el">${el}</td>` : ''}${firstOfPart ? `<td rowspan="${partSpan}" class="pt">${x.part}</td>` : ''}<td>${x.case}${x.applies ? ' <span class="pill ok" style="margin-left:4px">used</span>' : ''}</td><td class="c">${x.ratio}</td>${lim}</tr>`;
    });
  }
  const tbl = `<table class="tbl ctbl"><thead><tr><th rowspan="2">Element</th><th rowspan="2" colspan="2" class="c">Compression element</th><th rowspan="2" class="c">Ratio</th><th colspan="3" class="c">Limit for class (IRC:22-2015 Table 2)</th></tr>
    <tr><th>1 · Plastic</th><th>2 · Compact</th><th>3 · Semi-Compact</th></tr></thead><tbody>${body}</tbody></table>`;
  const sum = `<table class="tbl" style="margin-top:14px"><thead><tr><th>Element</th><th>t <span class="u">mm</span></th><th>f<sub>y</sub> <span class="u">MPa</span></th><th>ε</th><th>b or d <span class="u">mm</span></th><th>b/t</th><th class="c">Steel stage</th><th class="c">Composite stage</th></tr></thead><tbody>`
    + t.summary.map((x) => `<tr><td>${x.element}</td><td>${f0(x.t)}</td><td>${f0(x.fy)}</td><td>${f4(x.eps)}</td><td>${f1(x.b)}</td><td>${f2(x.ratio)}</td><td class="c">${clsPill(x.steel)}</td><td class="c">${clsPill(x.composite)}${x.element === 'Top flange' ? ' *' : ''}</td></tr>`).join('')
    + `<tr class="tot"><td colspan="6">Section classification</td><td class="c">${clsPill(t.overall[0])}</td><td class="c">${clsPill(t.overall[1])}</td></tr></tbody></table>`;
  return `<div class="card"><h2>${icon('classify', 18)} Section classification <span class="hint">${esc(r.label)} section · ${r.girder.flange_type} flanges · IRC:22-2015 cl. 603.1.4, Fig. 5, Table 2; IRC:24-2010 cl. 503.7</span></h2>${tbl}${sum}
    <div class="note" style="margin-top:10px">* IRC:22-2015 cl. 603.1.3(1): a compression flange restrained by the concrete deck through shear connectors spaced as cl. 606.9 may be taken as Class 1, so the top flange is Plastic in the composite stage. The bottom flange is in tension under sagging and is not classified.</div></div>`;
}
function webCard(r) {
  const w = r.web_rev;
  if (!w) return '';
  const L = (lab, f, v, un = 'mm', cls = '') => `<tr class="${cls}"><td>${lab}</td><td class="fm2">${f}</td><td><b>${v}</b> <span class="u">${un}</span></td></tr>`;
  const amd = w.method !== 'sp120', f3 = (x) => Number(x).toFixed(3);
  const steps = amd ? `<table class="tbl wtbl"><tbody>
    ${L('ε', `(250/${f0(r.class_table.summary[1].fy)})<sup>0.5</sup>`, f3(w.eps), '')}
    ${L('Web depth in compression, gross section', `y<sub>t</sub> − t<sub>f</sub> = ${f1(w.yt)} − ${f0(w.tf)}`, f1(w.dc_gross))}
    ${L('Stress ratio f<sub>tw</sub>/f<sub>cw</sub> (f<sub>cw</sub> = f<sub>yw</sub>)', `(d − d<sub>c</sub>)/d<sub>c</sub> = (${f1(w.d)} − ${f1(w.dc_gross)}) / ${f1(w.dc_gross)}`, f3(w.psi), '')}
    ${L('Effective compression width d<sub>c(eff)</sub>', `120 ε t<sub>w</sub> / [(1 + (f<sub>cw</sub> − f<sub>tw</sub>)/f<sub>yw</sub>)(1 + f<sub>tw</sub>/f<sub>cw</sub>)] = 120 × ${f3(w.eps)} × ${f0(w.tw)} / (${f3(w.k1)} × ${f3(w.k2)})`, f1(w.dc))}
    ${L('Web in compression, effective section (iterated)', `y<sub>t,eff</sub> − t<sub>f</sub> = ${f1(w.yt_eff)} − ${f0(w.tf)}`, f1(w.comp_web))}
    ${L('Ineffective width of web', `${f1(w.comp_web)} − d<sub>c(eff)</sub> = ${f1(w.comp_web)} − ${f1(w.dc)}`, f1(w.excess), 'mm', 'hl')}
    ${L('Start of ineffective web from top of web', `0.4 d<sub>c(eff)</sub> = 0.4 × ${f1(w.dc)}`, f1(w.start))}
    ${L('End of ineffective web from top of web', `${f1(w.start)} + ${f1(w.excess)}`, f1(w.end))}
    ${L('Effective web just above the NA', `0.6 d<sub>c(eff)</sub>`, f1(w.lower_eff))}
    </tbody></table>` : `<table class="tbl wtbl"><tbody>
    ${L('Limit for Semi-Compact web', `126 ε = 126 × (250/${f0(r.class_table.summary[1].fy)})<sup>0.5</sup>`, f2(w.limit_ratio), '')}
    ${L('Web depth limit for Semi-Compact', `126 ε t<sub>w</sub> = ${f2(w.limit_ratio)} × ${f0(w.tw)}`, f1(w.limit_depth))}
    ${L('Ineffective excess width of web', `d − 126 ε t<sub>w</sub> = ${f1(w.d)} − ${f1(w.limit_depth)}`, f1(w.excess), 'mm', 'hl')}
    ${L('Effective web in compression d<sub>c</sub>', `y<sub>t</sub> − excess − t<sub>f</sub> = ${f1(w.yt)} − ${f1(w.excess)} − ${f0(w.tf)}`, f1(w.dc))}
    ${L('Start of ineffective web from top of web', `0.4 d<sub>c</sub> = 0.4 × ${f1(w.dc)}`, f1(w.start))}
    ${L('End of ineffective web from top of web', `${f1(w.start)} + ${f1(w.excess)}`, f1(w.end))}
    ${L('Effective web just above the NA', `0.6 d<sub>c</sub>`, f1(w.lower_eff))}
    </tbody></table>`;
  const dc = (r.deck.t || 0) + (r.deck.haunch || 0);
  const depths = `<table class="tbl" style="margin-top:12px"><tbody>
    <tr><td>Total depth of section, steel only</td><td><b>${f0(w.depth_steel)}</b> <span class="u">mm</span></td></tr>
    <tr><td>Total depth of section, composite</td><td><b>${f0(w.depth_steel + dc)}</b> <span class="u">mm</span></td></tr>
    <tr><td>Actual depth of web</td><td><b>${f1(w.d)}</b> <span class="u">mm</span></td></tr>
    <tr class="hl"><td>Revised (effective) depth of web</td><td><b>${f1(w.d_revised)}</b> <span class="u">mm</span></td></tr></tbody></table>`;
  return `<div class="card"><h2>${icon('warn', 18)} Revised web width <span class="hint">${amd ? 'IRC:22-2015 cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017)' : 'IRC:SP:120-2018 Annexure 2 (as the Excel design note)'}</span></h2>
    <p class="mut" style="margin:0 0 12px">${amd ? 'The web is Slender. Per IRC:22 Amendment No. 1 the compression part of the web keeps d<sub>c(eff)</sub>: 0.4 d<sub>c(eff)</sub> next to the compression flange and 0.6 d<sub>c(eff)</sub> next to the neutral axis of the effective section (found by iteration); the part in between is left out. Stresses from the gross section with the compression edge at yield (default) or at the actual construction-stage stress (Design data › Materials). Switch to the SP:120 working under Design data.' : 'The web is Slender, so it is reduced to the Semi-Compact limit. The effective width is split into 0.4 d<sub>c</sub> from the top of the web and 0.6 d<sub>c</sub> above the elastic neutral axis; the part in between is left out.'}</p>
    <div class="grid2" style="grid-template-columns:1fr 1.05fr;align-items:start"><div>${steps}${depths}</div><div class="sketch">${SK.webRevision(r.girder, w)}</div></div></div>`;
}
function compCard(r, stages) {
  const i = Math.min(S.resStage, stages.length - 1), st = stages[i], p = st.props;
  const tabs = `<span class="seg" style="margin-left:10px">${stages.map((x, k) => `<button data-cmd="stage:${k}" class="${k === i ? 'on' : ''}">${esc(x.name)}</button>`).join('')}</span>`;
  const sumA = st.components.reduce((a, c) => a + c.A, 0), sumAy = st.components.reduce((a, c) => a + c.Ay, 0), sumI = st.components.reduce((a, c) => a + c.I_total, 0);
  const rows = st.components.map((c) => `<tr><td>${esc(c.name)}</td><td>${f1(c.b)} × ${f1(c.h)}</td><td>${fnum(c.A)}</td><td>${f1(c.y)}</td><td>${fnum(c.Ay, 'mm3')}</td><td>${f1(c.lever)}</td><td>${fnum(c.Ah2, 'mm4')}</td><td>${fnum(c.I0, 'mm4')}</td><td>${fnum(c.I_total, 'mm4')}</td></tr>`).join('');
  const tbl = `<table class="tbl"><thead><tr><th>Component</th><th>b × h <span class="u">mm</span></th><th>A <span class="u">mm²</span></th><th>y <span class="u">mm</span></th><th>A·y <span class="u">mm³</span></th><th>h = y − ȳ <span class="u">mm</span></th><th>A·h² <span class="u">mm⁴</span></th><th>I<sub>0</sub> <span class="u">mm⁴</span></th><th>I<sub>0</sub> + A·h² <span class="u">mm⁴</span></th></tr></thead>
    <tbody>${rows}<tr class="tot"><td>Total</td><td></td><td>${fnum(sumA)}</td><td></td><td>${fnum(sumAy, 'mm3')}</td><td></td><td></td><td></td><td>${fnum(sumI, 'mm4')}</td></tr></tbody></table>`;
  const res = `<div class="kpis" style="margin-top:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
    <div class="kpi"><div class="k">ȳ = ΣA·y / ΣA</div><div class="v">${f1(p.yna)}<small>mm</small></div></div><div class="kpi"><div class="k">y top of girder</div><div class="v">${f1(p.ytop_girder)}<small>mm</small></div></div>
    <div class="kpi"><div class="k">Z bottom</div><div class="v">${fnum(p.Zbot, 'mm3')}<small>mm³</small></div></div><div class="kpi"><div class="k">Z top of girder</div><div class="v">${fnum(p.Ztop_girder, 'mm3')}<small>mm³</small></div></div>
    ${p.Ztop_deck ? `<div class="kpi"><div class="k">Z top of deck</div><div class="v">${fnum(p.Ztop_deck, 'mm3')}<small>mm³</small></div></div>` : ''}</div>`;
  return `<div class="card"><h2>${icon('props', 18)} ${S.resView === 'revised' ? 'Revised section' : 'Section'} properties, part by part ${tabs}<span class="grow"></span><span class="hint">y from the bottom of steel${st.name.startsWith('Composite') ? '; slab b<sub>eff</sub>/m, IRC:22-2015 cl. 603.1, 603.2.1, 604.3' : ''}</span></h2>${tbl}${res}</div>`;
}
function pnaSvg(k) {
  // section to scale (depth) on the left, plastic stress blocks on the right, as IRC:22 Fig. I.1 to I.3
  const D = k.ds + k.haunch + k.tf + k.dw + k.tb, H = 260, sy = 210 / D, y0 = 26, sx = 220 / k.beff, x0 = 50;
  const Y = (y) => y0 + y * sy;
  const r = (x, y, w, h, c) => `<rect x="${x0 + 110 - w * sx / 2}" y="${Y(y)}" width="${Math.max(w * sx, 2)}" height="${Math.max(h * sy, 1.5)}" fill="${c}" stroke="#33475B" stroke-width=".6"/>`;
  const yb = k.ds + k.haunch, yw = yb + k.tf, yf = yw + k.dw, xu = k.xu, lam = 0.8;
  const sec = r(0, 0, k.beff, k.ds, '#D9DDE3') + r(0, yb, k.bf, k.tf, '#4A90D9') + r(0, yw, k.tw, k.dw, '#4A90D9') + r(0, yf, k.bb, k.tb, '#4A90D9');
  const bx = 500, bw = 60;           // stress diagram axis and block width
  const blk = (ya, yb2, side, c, lab) => yb2 > ya ? `<rect x="${side < 0 ? bx - bw : bx}" y="${Y(ya)}" width="${bw}" height="${(yb2 - ya) * sy}" fill="${c}" stroke="#33475B" stroke-width=".5"/>`
    + (lab ? `<text x="${side < 0 ? bx - bw - 4 : bx + bw + 4}" y="${Y((ya + yb2) / 2) + 4}" font-size="10.5" text-anchor="${side < 0 ? 'end' : 'start'}" fill="currentColor">${lab}</text>` : '') : '';
  const cBot = k.case === 1 ? lam * xu : k.ds;       // concrete stress block
  const sTop = k.ds + k.haunch;
  let st = blk(0, cBot, -1, '#C9CED6', 'F<tspan font-size="8" dy="3">cc</tspan>');
  if (k.case === 1) st += blk(sTop, D, 1, '#9EC3EC', 'F<tspan font-size="8" dy="3">st</tspan><tspan dy="-3"> = A</tspan><tspan font-size="8" dy="3">s</tspan><tspan dy="-3"> f</tspan><tspan font-size="8" dy="3">y</tspan><tspan dy="-3"> / γ</tspan><tspan font-size="8" dy="3">m</tspan>');
  else st += blk(sTop, xu, -1, '#F2C4C4', 'F<tspan font-size="8" dy="3">sc</tspan>') + blk(xu, D, 1, '#9EC3EC', 'F<tspan font-size="8" dy="3">st</tspan><tspan dy="-3"> (f</tspan><tspan font-size="8" dy="3">y</tspan><tspan dy="-3">/γ</tspan><tspan font-size="8" dy="3">m</tspan><tspan dy="-3">)</tspan>');
  const na = `<line x1="${x0 - 10}" x2="${bx + bw + 120}" y1="${Y(xu)}" y2="${Y(xu)}" class="na" stroke="#d70015" stroke-dasharray="6 4" stroke-width="1.4"/>`
    + `<text x="${x0 - 12}" y="${Y(xu) - 4}" font-size="11" font-weight="600" class="na" fill="#d70015">PNA</text>`
    + `<line x1="${x0 + 270}" x2="${x0 + 270}" y1="${Y(0)}" y2="${Y(xu)}" class="na" stroke="#d70015" stroke-width="1" marker-end="url(#ar)" marker-start="url(#ar)"/>`
    + `<text x="${x0 + 276}" y="${Y(xu / 2) + 4}" font-size="11" font-weight="600" class="na" fill="#d70015">x<tspan font-size="8" dy="3">u</tspan><tspan dy="-3"> = ${fnum(xu)} mm</tspan></text>`;
  const dims = `<text x="${x0 + 110}" y="${y0 - 8}" font-size="10.5" text-anchor="middle" fill="currentColor" opacity=".75">b<tspan font-size="8" dy="3">eff</tspan><tspan dy="-3"> = ${fnum(k.beff)}</tspan></text>`
    + `<text x="${x0 + 110 + k.beff * sx / 2 + 4}" y="${Y(k.ds / 2) + 4}" font-size="10.5" fill="currentColor" opacity=".75">d<tspan font-size="8" dy="3">s</tspan><tspan dy="-3"> = ${fnum(k.ds)}</tspan></text>`
    + `<line x1="${bx}" x2="${bx}" y1="${Y(0) - 6}" y2="${Y(D) + 6}" stroke="#33475B" stroke-width=".8"/>`
    + `<text x="${bx}" y="${Y(D) + 20}" font-size="10" text-anchor="middle" fill="currentColor" opacity=".75">compression ← | → tension (f<tspan font-size="7" dy="3">y</tspan><tspan dy="-3">/γ</tspan><tspan font-size="7" dy="3">m</tspan><tspan dy="-3">, 0.36 f</tspan><tspan font-size="7" dy="3">ck</tspan><tspan dy="-3">)</tspan></text>`;
  return `<svg class="pna" viewBox="0 0 720 ${H + 20}" width="720" height="${H + 20}"><defs><marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#d70015"/></marker></defs>${sec}${st}${na}${dims}</svg>`;
}
function recHtml(rec) {
  const pill = rec.verdict === 'OK' ? '<span class="pill ok">OK</span>' : rec.verdict === 'NOT OK' ? '<span class="pill bad">NOT OK</span>' : rec.verdict === 'WARNING' ? '<span class="pill warn">WARNING</span>' : '<span class="pill info">INFO</span>';
  const util = rec.limit ? Math.min(rec.result / rec.limit, 1.4) : null;
  const d = rec.desc || {};
  const inputs = rec.values.length ? `<table class="wk"><tbody>${rec.values.map(([k, v, un]) => `<tr><td class="sy">${esc(k)}</td><td class="eq">=</td><td class="vl"><b>${fnum(v)}</b> ${esc(u(un))}</td><td class="ds">${esc(d[k] || '')}</td></tr>`).join('')}</tbody></table>` : '';
  const rhs = (sym, f) => sym && f.startsWith(sym + ' =') ? f.slice(sym.length + 2).trim() : f;
  const steps = (rec.steps || []).length ? `<table class="wk steps"><tbody>${rec.steps.map((st) => {
    if (st.text) return `<tr><td colspan="3" class="tx">${esc(st.text)}</td></tr>`;
    const parts = [esc(rhs(st.sym, st.formula))]; if (st.subst && st.subst !== st.formula) parts.push(esc(st.subst));
    if (st.value != null) parts.push(`<b>${fnum(st.value)}</b> ${esc(u(st.unit))}${st.desc ? ` <span class="mut">${esc(st.desc)}</span>` : ''}`);
    const ps = parts.filter(Boolean), one = ps.join(' = ');
    if (one.replace(/<[^>]+>/g, '').length < 110) return `<tr><td class="sy">${esc(st.sym)}</td><td class="eq">=</td><td>${one}</td></tr>`;
    return ps.map((l, k) => `<tr><td class="sy">${k ? '' : esc(st.sym)}</td><td class="eq">=</td><td>${l}</td></tr>`).join('');
  }).join('')}</tbody></table>` : `<div class="fm">${(rec.flines || []).join('<br>')}</div>`;
  const tbl = (rec.table || []).length ? `<table class="tbl cases"><thead><tr>${rec.table[0].map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rec.table.slice(1).map((r) => `<tr class="${r[r.length - 1].startsWith('Applicable') ? 'app' : ''}">${r.map((c) => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>` : '';
  const [rs, ls] = rec.syms || ['Result', 'Capacity'];
  const res = `${esc(rs)} = <b>${fnum(rec.result)}</b> ${esc(u(rec.unit))}` + (rec.limit != null ? ` &nbsp;${rec.result <= rec.limit ? '≤' : '>'}&nbsp; ${esc(ls)} = <b>${fnum(rec.limit)}</b> ${esc(u(rec.unit))}${rec.limit ? ` &nbsp; ratio ${(rec.result / rec.limit).toFixed(2)}` : ''}` : '');
  return `<div class="rec"><div class="rh">${pill}<span class="rt">${esc(rec.title)}</span><span class="grow"></span><span class="cl">${clauseLinks(rec.clause, ' · ')}</span></div>
    ${inputs}${steps}${tbl}${rec.sketch && rec.sketch.type === 'pna' ? pnaSvg(rec.sketch) : ''}
    <div class="resline v-${rec.verdict.replace(' ', '')}">${res} ${pill}</div>
    ${util != null ? `<div class="bar"><i class="${rec.verdict === 'INFO' ? 'info' : rec.verdict === 'WARNING' ? 'warn' : util > 1 ? 'over' : ''}" style="width:${Math.min(util, 1) * 100}%"></i></div>` : ''}
    ${rec.note ? `<div class="note${rec.verdict === 'WARNING' ? ' warn' : ''}">${rec.verdict === 'WARNING' ? icon('warn', 14) + ' ' : ''}${esc(rec.note)}</div>` : ''}
    ${codeBasis(rec)}</div>`;
}
function pReport() {
  const i = S.st.project.info;
  return head('pdf', 'Report', 'A design note ready for submission', `<button class="tbtn prim" data-cmd="pdf">${icon('pdf', 16)} Export PDF…</button>`)
    + `<div class="grid2"><div class="card"><h2>${icon('pdf', 18)} What goes in</h2><ol style="line-height:1.9;margin:0;padding-left:20px">
        <li>Cover: ${esc(i.client || '[client]')}, ${esc(i.project || '[project]')}, ${esc(i.structure || '[structure]')}</li><li>Contents</li>
        <li><b>Design data</b>: every input and each derived value with its clause</li><li><b>Section properties</b>: sketch, original and revised tables per section</li><li><b>Classification</b>: each check with formula, values and verdict</li><li><b>Design forces</b>: the force tables per location, with the axis convention</li><li><b>Design checks, modules 4 to 15</b>: summary table, then every criterion in the IRC:22 / IRC:SP:120 layout (formula, where-list, sample calculation, table for all locations)</li><li><b>References</b> and <b>Basis of design</b> (Annex A)</li></ol></div>
      <div class="card"><h2>${icon('info', 18)} Names on the report</h2><p class="mut">Client, project, structure, designed by and checked by come from Project info.</p><button class="tbtn" data-go="info">Edit project info</button></div></div>`;
}


/* ---------------- 4–15 · design checks ---------------- */
const CHK_KEYS = ['uls_flexure', 'uls_shear', 'sls', 'fatigue', 'shear_studs', 'stiffeners', 'welds', 'splice', 'tension_flange', 'cross_girder', 'bracing', 'seismic_stopper'];
const CHK_SUB = {
  uls_flexure: 'Steel girder in construction (IRC:24 cl. 509.2) and composite plastic moment (IRC:22 Annex I), with the high-shear reduction',
  uls_shear: 'Plastic and simple post-critical shear strength on the full web by default (revised web switch in Inputs); tension field shown, not relied on (IRC:22 cl. 603.3.3.2, IRC:24 cl. 509.4)',
  sls: 'Stage-by-stage elastic stresses, shrinkage, frequent stress range, deck compression and deflection (IRC:22 cl. 604.3, IRC:112 cl. 12.2.1)',
  fatigue: 'Stress ranges against the detail category strength (IRC:22 cl. 605)',
  shear_studs: 'Spacing from ultimate, full-connection and fatigue criteria, detailing, transverse shear and reinforcement (IRC:22 cl. 606)',
  stiffeners: 'Web thickness, intermediate and bearing stiffeners, torsional restraint (IRC:24 cl. 509.6, 509.7)',
  welds: 'Web-to-flange fillet welds for the shear flow and minimum size (IRC:24 cl. 512.4)',
  splice: 'HSFG cover-plate splices of flanges and web: plate area, bolt layout, slip at service, bearing at ULS and construction (IRC:24 cl. 512.5, 512.6)',
  tension_flange: 'Bolt holes in the tension flange at each splice, then the flexure checks repeated on the net flange (IRC:24 cl. 509.2.1.4)',
  cross_girder: 'End cross girder in service and at jacking: shear, bending with LTB, jacking stiffeners (IRC:24 cl. 509.2, 509.4, 509.7)',
  bracing: 'Intermediate cross frame: 2.5 % flange restraint force and wind; angles in compression and tension, bolts, gusset (IRC:24 cl. 506, 507, 509.3.4)',
  seismic_stopper: 'Longitudinal and transverse steel stoppers for the seismic force: shear, bending and weld (IRC:6 cl. 219, IRC:24 cl. 509, 512.4.8)',
};

/* ---------------- component inputs with live sketches (v0.10.0) ---------------- */
const COMP_GROUPS = {
  uls_flexure: ['Web panels and lateral restraint'],
  uls_shear: ['Web panels and lateral restraint'],
  sls: ['Serviceability'],
  fatigue: ['Fatigue'],
  shear_studs: ['Shear connectors'],
  stiffeners: ['Stiffeners', 'Web panels and lateral restraint'],
  welds: ['Welds'],
  splice: ['Splices: HSFG bolts', 'Splice I: top flange', 'Splice I: bottom flange', 'Splice I: web', 'Splice II: top flange', 'Splice II: bottom flange', 'Splice II: web'],
  tension_flange: ['Splices: HSFG bolts', 'Splice I: bottom flange', 'Splice II: bottom flange'],
  cross_girder: ['End cross girder', 'End cross girder: jacking stiffener', 'End cross girder: forces (unfactored)'],
  bracing: ['Cross-frame bracing'],
  seismic_stopper: ['Seismic stoppers'],
};
const COMP_SKETCH = {shear_studs: 1, splice: 1, tension_flange: 1, stiffeners: 1, bracing: 1, seismic_stopper: 1, cross_girder: 1, welds: 1};
const BOLT_GRADES = [[800, 'Grade 8.8'], [1000, 'Grade 10.9']];
function ckField(fl, d) {
  const shown = Number((d[fl.name] / fl.factor).toFixed(fl.decimals));
  if (fl.name === 'bolt_fub') {
    const opts = BOLT_GRADES.map(([v, l]) => `<option value="${v}"${Math.abs(shown - v) < 1 ? ' selected' : ''}>${l}</option>`).join('')
      + (BOLT_GRADES.some(([v]) => Math.abs(shown - v) < 1) ? '' : `<option value="${shown}" selected>fub ${shown} MPa</option>`);
    return `<div class="field hf"><label>Bolt grade${fl.help ? `<span class="fh">${esc(fl.help)}</span>` : ''}</label><div class="inp"><select data-ck="bolt_fub">${opts}</select></div></div>`;
  }
  if (fl.name === 'br_type') {
    const opts = [[1, 'X, bolted gussets'], [2, 'X, welded gussets'], [3, 'K (V) frame']]
      .map(([v, l]) => `<option value="${v}"${Math.round(shown) === v ? ' selected' : ''}>${l}</option>`).join('');
    return `<div class="field hf"><label>Frame type${fl.help ? `<span class="fh">${esc(fl.help)}</span>` : ''}</label><div class="inp"><select data-ck="br_type">${opts}</select></div></div>`;
  }
  if ((fl.name === 'c1' || fl.name === 'cg_c1') && S.meta.c123) {          /* IRC:24 Table C.1 case drop-down that fills c1-c3; the values stay typeable (Viraj v0.18) */
    const pre = fl.name === 'cg_c1' ? 'cg_' : '', ok = (k) => !pre || Math.abs(k - 1) < 1e-9;   /* cross girder: K = 1.0 rows only */
    const hit = S.meta.c123.cases.findIndex(([, k, a, b, c]) => ok(k) && Math.abs(a - d[pre + 'c1']) < 1e-6 && Math.abs(b - d[pre + 'c2']) < 1e-6 && Math.abs(c - d[pre + 'c3']) < 1e-6);
    const opts = S.meta.c123.cases.map(([l, k], i) => ok(k) ? `<option value="${i}"${i === hit ? ' selected' : ''}>${esc(l)}</option>` : '').join('') + `<option value="-1"${hit < 0 ? ' selected' : ''}>Typed values</option>`;
    return `<div class="field hf c123f"><label>Loading and support (c1, c2, c3)<span class="fh">${esc(S.meta.c123.source)}: picks c1, c2, c3${pre ? '' : ' and K'} below; type over them for another case.</span></label><div class="inp pk"><select class="c123" data-pre="${pre}">${opts}</select></div></div>`
      + `<div class="field hf"><label>${esc(fl.label)}${fl.help ? `<span class="fh">${esc(fl.help)}</span>` : ''}</label>${pickInp(fl.name, shown, `data-ck="${fl.name}"`, fl.unit)}</div>`;
  }
  const lab = S.meta.picks && S.meta.picks[fl.name] && S.meta.picks[fl.name].strict ? fl.label.replace(/\s*\([^)]*\b[01] = [^)]*\)/, '') : fl.label;
  return `<div class="field hf"><label>${esc(lab)}${fl.help ? `<span class="fh">${esc(fl.help)}</span>` : pickSrc(fl.name)}</label>${pickInp(fl.name, shown, `data-ck="${fl.name}"`, fl.unit)}</div>`;
}
function compInputs(mk) {
  let titles = COMP_GROUPS[mk];
  if (!titles) return '';
  if (mk === 'splice' || mk === 'tension_flange') {     // only the splice being designed (v0.11.1)
    const other = spliceWhich() === 2 ? 'Splice I:' : 'Splice II:';
    titles = titles.filter((t) => !t.startsWith(other));
  }
  const d = CK();
  const groups = titles.map((t) => S.meta.check_groups.find((g) => g.title === t)).filter(Boolean);
  const cards = groups.map((g) => `<div class="cgrp"><h3>${esc(g.title)}</h3>${g.fields.map((fl) => ckField(fl, d)).join('')}</div>`).join('');
  const sk = COMP_SKETCH[mk] ? `<div class="compsk" id="compSketch">${compSketch(mk)}</div>` : '';
  const extra = mk === 'sls' ? slsLocInputs() : '';
  return `<details class="card comp" open><summary><b>What you can change</b> <span class="mut">the sketch follows as you type</span></summary>
    <div id="ckBanner">${(S.errors.checks || []).length ? banner(S.errors.checks) : ''}</div>
    <div class="compgrid${sk ? '' : ' nosk'}">${sk}<div class="compfields">${extra}${cards}</div></div></details>`;
}
/* SLS page: this location's temperature stresses by hand and deflections, edited here as on the Forces page (v0.19) */
function slsLocInputs() {
  const f = FD(), l = f.locations.find((x) => x.name === S.chkLoc) || f.locations[f.locations.length - 1];
  if (!l) return '';
  const df = l.defl || {}, tr = l.temp_rise || {}, tf = l.temp_fall || {};
  const inp = (a, k, v) => `<input class="num" inputmode="decimal" data-sx="${a}.${k}" data-sl="${esc(l.name)}" value="${fNum(v || 0)}" placeholder="0">`;
  const byHand = CK().temp_method === 0;
  return `<div class="cgrp"><h3>Temperature stresses by hand · ${esc(l.name)}</h3>
      <div class="mut" style="margin-bottom:4px">${byHand ? 'Used now (Temperature difference = by hand).' : 'Used only when Temperature difference below is set to "by hand"; now they are calculated.'} Compression +, MPa.</div>
      <table class="tbl ftbl tmp"><thead><tr><th class="nm">Level</th><th>Rise</th><th>Fall</th></tr></thead><tbody>${TLEVELS.map(([k, nm]) => `<tr><td class="nm">${esc(nm)}</td><td>${inp('temp_rise', k, tr[k])}</td><td>${inp('temp_fall', k, tf[k])}</td></tr>`).join('')}</tbody></table></div>
    <div class="cgrp"><h3>Deflections from the analysis · ${esc(l.name)}</h3>
      <div class="mut" style="margin-bottom:4px">Per load case, mm (downwards). Also on the Forces page with the load cases.</div>
      <table class="tbl ftbl tmp"><tbody>${LCASES.map(([k, nm]) => `<tr><td class="nm">${esc(nm)}</td><td>${inp('defl', k, df[k])}</td></tr>`).join('')}</tbody></table></div>`;
}
let tSls = null;
document.addEventListener('input', (e) => {
  const el = e.target; if (!el.dataset || !el.dataset.sx) return;
  const v = fParseCell(el.value); el.classList.toggle('bad', v === null); if (v === null) return;
  const [a, k] = el.dataset.sx.split('.'), l = FD().locations.find((x) => x.name === el.dataset.sl); if (!l) return;
  (l[a] = l[a] || {})[k] = v;
  clearTimeout(tSls); tSls = setTimeout(async () => { const r = await api('set_forces', {forces: FD()}); if (r.errors.length) return toast(esc(r.errors[0]), 'bad'); await refresh(true); markStale(); }, 350);
});
/* current input values (from the form when present, else the stored project) */
function cv(name) {
  const el = document.querySelector(`[data-ck="${name}"]`);
  const spec = S.meta.check_groups.flatMap((g) => g.fields).find((f) => f.name === name);
  if (el && el.value !== '' && spec) return Number(el.value) * spec.factor;
  return CK()[name];
}
function girderOf() {
  const secs = (S.st.project && S.st.project.sections) || {};
  const g = secs.Mid || Object.values(secs)[0];
  const top = g && g.top && g.top[0] ? g.top[0] : {b: 600, t: 25};
  const bot = g && g.bottom && g.bottom[0] ? g.bottom[0] : {b: 800, t: 25};
  return {bf: top.b, tf: top.t, bb: bot.b, tb: bot.t, dw: g ? g.web_d : 1800, tw: g ? g.web_t : 20};
}
const SV = {
  line: (x1, y1, x2, y2, a = '') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" ${a}/>`,
  rect: (x, y, w, h, a = '') => `<rect x="${x}" y="${y}" width="${Math.max(w, 0.5)}" height="${Math.max(h, 0.5)}" ${a}/>`,
  text: (x, y, t, a = '') => `<text x="${x}" y="${y}" ${a}>${t}</text>`,
  circ: (x, y, r, a = '') => `<circle cx="${x}" cy="${y}" r="${r}" ${a}/>`,
  dim(x1, y1, x2, y2, label, off = 0, vert = false) {
    const tx = vert ? x1 + off - 4 : (x1 + x2) / 2, ty = vert ? (y1 + y2) / 2 : y1 + off - 4;
    return `<g class="dim">${vert ? SV.line(x1 + off, y1, x1 + off, y2) : SV.line(x1, y1 + off, x2, y1 + off)}`
      + `${vert ? SV.line(x1 + off - 3, y1, x1 + off + 3, y1) + SV.line(x1 + off - 3, y2, x1 + off + 3, y2) : SV.line(x1, y1 + off - 3, x1, y1 + off + 3) + SV.line(x2, y1 + off - 3, x2, y1 + off + 3)}`
      + `<text x="${tx}" y="${ty}" ${vert ? `text-anchor="end" dominant-baseline="middle"` : 'text-anchor="middle"'}>${label}</text></g>`;
  },
  wrap: (w, h, body, cap) => `<figure class="csk"><svg viewBox="0 0 ${w} ${h}" width="100%" style="max-width:${w}px">${body}</svg><figcaption>${cap}</figcaption></figure>`,
};
const f0s = (v) => Number.isFinite(v) ? Math.round(v).toLocaleString('en-IN') : '–';
function compSketch(mk) {
  try {
    if (mk === 'shear_studs') return skStuds();
    if (mk === 'splice' || mk === 'tension_flange') return skSplice(mk);
    if (mk === 'stiffeners') return skStiff();
    if (mk === 'bracing') return skBracing();
    if (mk === 'seismic_stopper') return skStopper();
    if (mk === 'cross_girder') return skCrossGirder();
    if (mk === 'welds') return skWelds();
  } catch (e) { return `<div class="mut">Sketch not available: ${esc(String(e))}</div>`; }
  return '';
}
function skStuds() {
  const g = girderOf(), d = cv('stud_dia'), h = cv('stud_height'), n = Math.max(1, Math.round(cv('studs_per_row'))), p = cv('stud_pitch_trans');
  const se = cv('stud_spacing_end'), sm = cv('stud_spacing_mid');
  // cross-section
  const W = 360, k = 260 / Math.max(g.bf, (n - 1) * p + 2 * d), cx = W / 2, yF = 150;
  let s = SV.rect(cx - 170, yF - 110, 340, 80, 'class="conc"') + SV.text(cx - 165, yF - 95, 'deck slab', 'class="lbl"');
  s += SV.rect(cx - g.bf * k / 2, yF, g.bf * k, Math.max(g.tf * k, 5), 'class="steel"') + SV.rect(cx - Math.max(g.tw * k, 3) / 2, yF + Math.max(g.tf * k, 5), Math.max(g.tw * k, 3), 50, 'class="steel"');
  const x0 = cx - (n - 1) * p * k / 2;
  for (let i = 0; i < n; i++) { const x = x0 + i * p * k; s += SV.rect(x - d * k / 2, yF - h * k, d * k, h * k, 'class="stud"') + SV.rect(x - d * k, yF - h * k - 4, 2 * d * k, 4, 'class="stud"'); }
  if (n > 1) s += SV.dim(x0, yF + 60, x0 + p * k, yF + 60, `${f0s(p)}`, 14);
  s += SV.dim(x0 + (n - 1) * p * k + 18, yF - h * k, 0, yF, `h = ${f0s(h)}`, 0, true).replace(/x1="0"/, '');
  s += SV.text(cx, yF + 95, `${n} studs Ø${f0s(d)} per row, flange ${f0s(g.bf)} × ${f0s(g.tf)}`, 'class="cap" text-anchor="middle"');
  const sec = SV.wrap(W, 255, s, 'Section through the top flange');
  // plan
  const PW = 420, L = 1500, kp = (PW - 40) / L, kb = 120 / g.bf, yc = 80;
  let q = SV.rect(20, yc - g.bf * kb / 2, L * kp, g.bf * kb, 'class="steelp"');
  const rows = (sp, xa, xb) => { let o = ''; for (let x = xa; x <= xb + 1e-6; x += sp) for (let i = 0; i < n; i++) o += SV.circ(20 + x * kp, yc + (i - (n - 1) / 2) * p * kb, Math.max(2, d * kb / 2), 'class="studp"'); return o; };
  q += rows(se, 0, L / 2 - 50) + rows(sm, L / 2 + 50, L);
  q += SV.line(20 + L / 2 * kp, yc - 75, 20 + L / 2 * kp, yc + 75, 'class="cut"');
  q += SV.dim(20, yc + 78, 20 + se * kp, yc + 78, `${f0s(se)}`, 0) + SV.dim(20 + (L / 2 + 50) * kp, yc + 78, 20 + (L / 2 + 50 + sm) * kp, yc + 78, `${f0s(sm)}`, 0);
  q += SV.text(20, yc - 72, 'End / Splice I zone', 'class="lbl"') + SV.text(20 + (L / 2 + 50) * kp, yc - 72, 'Splice II / Mid zone', 'class="lbl"');
  const plan = SV.wrap(PW, 180, q, 'Plan on the top flange: longitudinal spacing in each zone');
  return sec + plan;
}
function skSplice(mk) {
  const which = (S.chkLoc || '').includes('II') ? 2 : 1, pre = `s${which}_`;
  const g = girderOf(), e = cv('splice_e'), pl = cv('splice_p_long'), bd = cv('bolt_d');
  const g2 = spliceGirder(which), c = cv('splice_web_gap');
  const flange = (part, bfl, label) => {
    const nl = Math.max(1, Math.round(cv(`${pre}${part}_nl`))), nt = Math.max(1, Math.round(cv(`${pre}${part}_nt`))), pt = cv(`${pre}${part}_pt`);
    const ns = Math.ceil(nt / 2), tp = cv(`${pre}${part}_tp`), tf = part === 'top' ? g2.tf : g2.tb, tw = g2.tw;
    const wi = cv(`${pre}${part}_wi`) > 0 ? cv(`${pre}${part}_wi`) : (ns - 1) * pt + 2 * e;      // from the bolts unless typed
    const wo = cv(`${pre}${part}_wo`) > 0 ? cv(`${pre}${part}_wo`) : 2 * wi + tw + 2 * c;
    const z0 = tw / 2 + c, zb = (zs, j) => zs * (z0 + e + j * pt);
    const Lp = 2 * (2 * e + (nl - 1) * pl) + 10, W = 420, k = Math.min((W - 60) / Lp, 150 / Math.max(bfl, wo)), cx = W / 2, cy = 95;
    let s = SV.rect(20, cy - bfl * k / 2, cx - 22, bfl * k, 'class="steelp"') + SV.rect(cx + 2, cy - bfl * k / 2, W - cx - 22, bfl * k, 'class="steelp"');
    s += SV.rect(cx - Lp * k / 2, cy - wo * k / 2, Lp * k, wo * k, 'class="plate"');
    s += SV.line(20, cy, W - 20, cy, 'class="cut" stroke-dasharray="6 3"') + SV.text(24, cy - 3, 'web', 'class="lbl"');
    for (const zs of [-1, 1]) s += SV.rect(cx - Lp * k / 2, cy + (zs < 0 ? -(z0 + wi) : z0) * k, Lp * k, wi * k, 'fill="none" stroke="currentColor" stroke-dasharray="3 2" opacity=".6"');
    for (const side of [-1, 1]) for (let i = 0; i < nl; i++) for (const zs of [-1, 1]) for (let j = 0; j < (zs < 0 ? ns : nt - ns); j++)
      s += SV.circ(cx + side * (5 + e + i * pl) * k, cy + zb(zs, j) * k, Math.max(2.2, bd * k / 2), 'class="bolt"');
    s += SV.dim(cx + (5 + e) * k, cy + wo * k / 2 + 6, cx + (5 + e + pl) * k, 0, `${f0s(pl)}`, 16).replace(/y2="0"/, '');
    s += SV.text(cx, cy + wo * k / 2 + 40, `outer ${f0s(wo)} × ${f0s(tp)}, 2 inner ${f0s(wi)} × ${f0s(tp)} (dashed), length ${f0s(Lp)}; ${nl} × ${nt} bolts each side`, 'class="cap" text-anchor="middle"');
    const plan = SV.wrap(W, cy + wo * k / 2 + 52, s, `${label}, plan (Splice ${which === 2 ? 'II' : 'I'})`);
    // section through the splice: one outer plate on the outside face, two inner plates either side of the web
    const kx = 380 / Math.max(bfl, wo), X = (z) => 210 + z * kx, top = part === 'top';
    const tfp = Math.max(tf * kx, 5), tpp = Math.max(tp * kx, 4), yF = top ? 34 + tpp : 56, H = yF + tfp + tpp + (top ? 60 : 50);
    let q = SV.rect(X(-bfl / 2), yF, bfl * kx, tfp, 'class="steel"');
    q += SV.rect(X(-tw / 2), top ? yF + tfp : yF - 45, Math.max(tw * kx, 3), 45, 'class="steel"');
    q += SV.rect(X(-wo / 2), top ? yF - tpp : yF + tfp, wo * kx, tpp, 'class="plate"');
    for (const zs of [-1, 1]) q += SV.rect(X(zs < 0 ? -(z0 + wi) : z0), top ? yF + tfp : yF - tpp, wi * kx, tpp, 'class="plate"');
    for (const zs of [-1, 1]) for (let j = 0; j < (zs < 0 ? ns : nt - ns); j++) { const x = X(zb(zs, j)); q += SV.line(x, yF - tpp - 5, x, yF + tfp + tpp + 5, 'stroke="#3c4148" stroke-width="2.4"'); }
    q += SV.dim(X(-wo / 2), top ? yF - tpp - 10 : yF + tfp + tpp + 14, X(wo / 2), 0, `wo ${f0s(wo)}`, 0).replace(/y2="0"/, '');
    q += SV.dim(X(z0), top ? yF + tfp + tpp + 16 : yF - tpp - 10, X(z0 + wi), 0, `wi ${f0s(wi)}`, 0).replace(/y2="0"/, '');
    q += SV.text(210, H - 8, `c = ${f0s(c)} clear to the web each side; wi = (nt/2 − 1) pt + 2e; wo = 2wi + tw + 2c`, 'class="cap" text-anchor="middle"');
    return plan + SV.wrap(420, H, q, `${label}, section at the joint: 1 outer plate + 2 inner plates`);
  };
  const web = () => {
    const nc = Math.max(1, Math.round(cv(`${pre}web_nc`))), nr = Math.max(1, Math.round(cv(`${pre}web_nr`))), p = cv(`${pre}web_p`), ew = cv(`${pre}web_e`), tp = cv(`${pre}web_tp`);
    const hp = (nr - 1) * p + 2 * ew, wp = 2 * ((nc - 1) * p + 2 * ew) + 10, W = 420, k = Math.min(220 / g.dw, 300 / wp), cx = W / 2, top = 20;
    let s = SV.rect(cx - 160, top, 320, Math.max(g.tf * k, 4), 'class="steel"') + SV.rect(cx - 160, top + Math.max(g.tf * k, 4), 320, g.dw * k, 'class="steelp"')
      + SV.rect(cx - 160, top + Math.max(g.tf * k, 4) + g.dw * k, 320, Math.max(g.tb * k, 4), 'class="steel"') + SV.line(cx, top, cx, top + g.dw * k + 10, 'class="cut"');
    const y0 = top + Math.max(g.tf * k, 4) + (g.dw - hp) * k / 2;
    s += SV.rect(cx - wp * k / 2, y0, wp * k, hp * k, 'class="plate"');
    for (const side of [-1, 1]) for (let i = 0; i < nc; i++) for (let j = 0; j < nr; j++) s += SV.circ(cx + side * (5 + ew + i * p) * k, y0 + (ew + j * p) * k, Math.max(1.8, bd * k / 2), 'class="bolt"');
    s += SV.text(cx, top + g.dw * k + 40, `2 plates ${f0s(hp)} × ${f0s(tp)}; ${nr} × ${nc} bolts each side; p ${f0s(p)}; e ${f0s(ew)}`, 'class="cap" text-anchor="middle"');
    return SV.wrap(W, g.dw * k + 60, s, 'Web splice, elevation');
  };
  const out = (mk === 'splice' ? flange('top', g.bf, 'Top flange') : '') + flange('bot', g.bb, 'Bottom flange') + (mk === 'splice' ? web() : '');
  return `<div class="mut" style="margin-bottom:4px">Showing Splice ${which === 2 ? 'II' : 'I'}: pick Splice I / II above to switch. Bolts M${f0s(bd)}, hole ${Number((bd + cv('hole_clear')).toFixed(1))} mm.</div>` + out;
}
function skStiff() {
  const g = girderOf(), c = cv('stiffener_spacing'), b = cv('int_stiff_b'), t = cv('int_stiff_t'), bb = cv('brg_stiff_b'), bt = cv('brg_stiff_t'), np = Math.max(1, Math.round(cv('brg_stiff_pairs')));
  const W = 440, L = Math.max(3 * (c || g.dw), 3 * g.dw), k = Math.min((W - 40) / L, 160 / g.dw), top = 20, x0 = 20;
  let s = SV.rect(x0, top, L * k, 5, 'class="steel"') + SV.rect(x0, top + 5, L * k, g.dw * k, 'class="steelp"') + SV.rect(x0, top + 5 + g.dw * k, L * k, 5, 'class="steel"');
  for (let i = 0; i < np; i++) s += SV.rect(x0 + 4 + i * 14, top + 5, 5, g.dw * k, 'class="stiff"');
  if (c > 0) for (let x = c; x < L - 10; x += c) s += SV.rect(x0 + x * k - 2, top + 5, 4, g.dw * k, 'class="stiff"');
  if (c > 0) s += SV.dim(x0 + c * k, top + 10 + g.dw * k, x0 + 2 * c * k, 0, `c = ${f0s(c)}`, 16).replace(/y2="0"/, '');
  s += SV.text(x0, top + g.dw * k + 50, `Bearing: ${np} pair${np > 1 ? 's' : ''} ${f0s(bb)} × ${f0s(bt)}; intermediate ${c > 0 ? `${f0s(b)} × ${f0s(t)} at ${f0s(c)}` : 'none'}`, 'class="cap"');
  const elev = SV.wrap(W, top + g.dw * k + 62, s, 'Girder elevation near the support');
  const PW = 300, kk = 200 / (2 * Math.max(b, bb) + g.tw), cx = PW / 2;
  let q = SV.rect(cx - g.tw * kk / 2, 10, g.tw * kk, 120, 'class="steel"');
  q += SV.rect(cx + g.tw * kk / 2, 40, b * kk, t * kk, 'class="stiff"') + SV.rect(cx - g.tw * kk / 2 - b * kk, 40, b * kk, t * kk, 'class="stiff"');
  q += SV.dim(cx + g.tw * kk / 2, 40 + t * kk, cx + g.tw * kk / 2 + b * kk, 0, `b = ${f0s(b)}`, 14).replace(/y2="0"/, '');
  q += SV.text(cx, 150, `intermediate stiffener ${f0s(b)} × ${f0s(t)}, both sides`, 'class="cap" text-anchor="middle"');
  return elev + SV.wrap(PW, 165, q, 'Plan on the web');
}
function skBracing() {
  const s_ = cv('br_girder_spacing'), h = cv('br_frame_h'), ab = cv('br_angle_b'), at = cv('br_angle_t'), nb = cv('br_bolts'), nd = Math.max(1, Math.round(cv('br_diagonals')));
  const W = 440, k = Math.min((W - 80) / s_, 180 / h), x0 = (W - s_ * k) / 2, y0 = 30;
  let s = '';
  for (const x of [x0, x0 + s_ * k]) s += SV.rect(x - 4, y0 - 10, 8, h * k + 20, 'class="steel"');
  s += SV.line(x0, y0, x0 + s_ * k, y0, 'class="mem"') + SV.line(x0, y0 + h * k, x0 + s_ * k, y0 + h * k, 'class="mem"');
  s += SV.line(x0, y0, x0 + s_ * k, y0 + h * k, 'class="mem"');
  if (nd > 1) s += SV.line(x0 + s_ * k, y0, x0, y0 + h * k, 'class="mem"');
  s += SV.dim(x0, y0 + h * k + 12, x0 + s_ * k, 0, `${f0s(s_)}`, 8).replace(/y2="0"/, '') + SV.dim(x0 + s_ * k + 14, y0, 0, y0 + h * k, `${f0s(h)}`, 0, true).replace(/x1="0"/, '');
  s += SV.text(W / 2, y0 + h * k + 50, `ISA ${f0s(ab)} × ${f0s(ab)} × ${f0s(at)}, ${nd} diagonal${nd > 1 ? 's' : ''}, ${f0s(nb)} bolts at each end`, 'class="cap" text-anchor="middle"');
  return SV.wrap(W, y0 + h * k + 62, s, `Intermediate cross frame (${nd > 1 ? 'X' : 'single diagonal'})`);
}
function skStopper() {
  const one = (p, label) => {
    const e = cv(`st_${p}_e`), D = cv(`st_${p}_d`), tw = cv(`st_${p}_tw`), b = cv(`st_${p}_b`), tf = cv(`st_${p}_tf`), L = cv(`st_${p}_L`);
    const H = 1.3 * e, W = 230, k = Math.min(120 / H, 140 / L), x0 = 20, yb = 160;
    let s = SV.rect(x0 - 8, yb, L * k + 16, 7, 'class="steel"');
    s += SV.rect(x0, yb - H * k, L * k, H * k, 'class="steelp"');
    s += SV.line(x0 + L * k + 30, yb - e * k, x0 + L * k + 3, yb - e * k, 'class="load" marker-end="url(#arr)"');
    s += SV.dim(x0 + L * k + 36, yb - e * k, 0, yb, `e = ${f0s(e)}`, 0, true).replace(/x1="0"/, '').replace('text-anchor="end"', 'text-anchor="start"').replace(/<text x="([\d.]+)"/, (m, x) => `<text x="${Number(x) + 8}"`);
    s += SV.dim(x0, yb + 26, x0 + L * k, yb + 26, `L = ${f0s(L)}`, 0);
    s += SV.text(x0, yb + 44, `I ${f0s(D)} × ${f0s(b)}, tw ${f0s(tw)}, tf ${f0s(tf)}`, 'class="cap"');
    return SV.wrap(W, 210, `<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#d70015"/></marker></defs>` + s, label);
  };
  return `<div class="skrow">${one('l', 'Longitudinal stopper')}${one('t', 'Transverse stopper')}</div>`;
}
function skCrossGirder() {
  const bt = cv('cg_bt'), tt = cv('cg_tt'), D = cv('cg_D'), tw = cv('cg_tw'), bb = cv('cg_bb'), tb = cv('cg_tb');
  const W = 260, k = 200 / Math.max(D, bt, bb), cx = W / 2, y0 = 15;
  let s = SV.rect(cx - bt * k / 2, y0, bt * k, Math.max(tt * k, 3), 'class="steel"') + SV.rect(cx - Math.max(tw * k, 2) / 2, y0 + Math.max(tt * k, 3), Math.max(tw * k, 2), (D - tt - tb) * k, 'class="steel"')
    + SV.rect(cx - bb * k / 2, y0 + (D - tb) * k, bb * k, Math.max(tb * k, 3), 'class="steel"');
  s += SV.dim(cx + Math.max(bt, bb) * k / 2 + 14, y0, 0, y0 + D * k, `D = ${f0s(D)}`, 0, true).replace(/x1="0"/, '');
  s += SV.text(cx, y0 + D * k + 24, `top ${f0s(bt)} × ${f0s(tt)}, web ${f0s(tw)}, bottom ${f0s(bb)} × ${f0s(tb)}`, 'class="cap" text-anchor="middle"');
  return SV.wrap(W, D * k + 40, s, 'End cross girder section');
}
function skWelds() {
  const g = girderOf(), wt = cv('weld_top'), wb = cv('weld_bot');
  const W = 260, cx = 130;
  let s = SV.rect(cx - 90, 20, 180, 14, 'class="steel"') + SV.rect(cx - 6, 34, 12, 130, 'class="steelp"') + SV.rect(cx - 100, 164, 200, 14, 'class="steel"');
  const tri = (y, up, sz) => { const a = 6 + sz; return `<path class="weld" d="M${cx - 6},${y} L${cx - 6 - a},${y} L${cx - 6},${y + (up ? a : -a)} Z M${cx + 6},${y} L${cx + 6 + a},${y} L${cx + 6},${y + (up ? a : -a)} Z"/>`; };
  s += tri(34, true, wt) + tri(164, false, wb);
  s += SV.text(cx + 40, 56, `s = ${f0s(wt)} mm`, 'class="cap"') + SV.text(cx + 40, 150, `s = ${f0s(wb)} mm`, 'class="cap"');
  return SV.wrap(W, 190, s, `Fillet welds, web ${f0s(g.tw)} mm to flanges`);
}

let tChecks = null;
const CK = () => S.ck || (S.ck = JSON.parse(JSON.stringify(S.st.project.checks)));
function pCheckInputs() {
  const d = CK();
  const cards = S.meta.check_groups.map((g) => `<div class="card"><h2>${esc(g.title)}</h2>${g.fields.map((fl) => ckField(fl, d)).join('')}</div>`).join('');
  return head('check', 'Check inputs', 'Values the design checks need beyond Design data. Defaults follow the PP83-PP84 design note.', `<button class="tbtn run" data-cmd="run">▶&nbsp; Run</button>`)
    + `<div id="ckBanner">${(S.errors.checks || []).length ? banner(S.errors.checks) : ''}</div><div class="grid2">${cards}</div>`;
}
const ckBanner = (h) => { const b = $('#ckBanner'); if (b) b.innerHTML = h; };   // the page may have changed while the save waited
async function pushChecks() {
  const d = CK(), spec = Object.fromEntries(S.meta.check_groups.flatMap((g) => g.fields).map((f) => [f.name, f]));
  document.querySelectorAll('[data-ck]').forEach((el) => { const f = spec[el.dataset.ck]; d[f.name] = el.value === '' ? NaN : Number(el.value) * f.factor; });
  if (Object.values(d).some((v) => typeof v === 'number' && !Number.isFinite(v))) { S.errors.checks = ['Fill in every value.']; ckBanner(banner(S.errors.checks)); return; }
  const r = await api('set_checks', {checks: d});
  if (r.errors.length) { S.errors.checks = r.errors; ckBanner(banner(r.errors)); return; }
  delete S.errors.checks; S.ck = null;
  await refresh(); ckBanner(''); renderChrome(); markStale();
}
function markStale() {     // inputs changed since the last run: the ratios shown are old (v0.12.1)
  const ds = document.querySelector('#right .dstat');
  if (ds && !(S.st.results && S.st.results.checks)) { ds.className = 'dstat warn'; ds.innerHTML = 'Inputs changed · press Run to recheck<span>the ratios below are from the last run</span>'; }
}
const vpill = (v, u) => v === 'NOT OK' ? '<span class="pill bad">NOT OK</span>' : v === 'WARNING' ? '<span class="pill warn">WARNING</span>' : `<span class="pill ok">${u ? u.toFixed(2) : 'OK'}</span>`;
function chkEmpty(title, sub) {
  return head('check', title, sub) + `<div class="card empty">${SK.emptyArt()}<h2 style="justify-content:center">Nothing calculated yet</h2><p>Enter the forces in <b>3 · Forces</b>, then press <b>Run</b>.</p><button class="tbtn run" data-cmd="run">▶&nbsp; Run now</button></div>`;
}
function pCheckSummary() {
  const ck = S.st.results && S.st.results.checks;
  if (!ck) return chkEmpty('Design checks', 'Summary of Modules 4 to 15');
  const mods = S.meta.modules.filter((m) => CHK_KEYS.includes(m.key));
  const cell = (mk, loc) => {
    const x = ck.summary.find((y) => y.module === mk && y.location === loc);
    return x ? `<td class="c" title="${esc(x.title)} · ${esc(x.clause)}" data-go="chk:${mk}" data-loc="${esc(loc)}" style="cursor:pointer">${vpill(x.verdict, x.utilisation)}</td>`
      : `<td class="c mut" title="${LOC_APPLIES[mk] ? 'Checked at ' + LOC_APPLIES[mk] + ' only' : ''}">n/a</td>`;
  };
  const tbl = `<table class="tbl"><thead><tr><th>Module</th>${ck.locations.map((l) => `<th class="c">${esc(l)}</th>`).join('')}</tr></thead><tbody>`
    + mods.map((m) => {
      const own = Object.keys(ck.results[m.key] || {}).filter((l) => !ck.locations.includes(l));
      if (own.length) {
        return `<tr><td><b>${m.number}</b> · ${esc(m.name)}</td><td colspan="${ck.locations.length}">${own.map((l) => {
          const x = ck.summary.find((y) => y.module === m.key && y.location === l);
          return `<span class="comp" data-go="chk:${m.key}" data-loc="${esc(l)}" style="cursor:pointer;margin-right:14px">${esc(l)} ${x ? vpill(x.verdict, x.utilisation) : ''}</span>`;
        }).join('')}</td></tr>`;
      }
      return `<tr><td><b>${m.number}</b> · ${esc(m.name)}</td>${ck.locations.map((l) => cell(m.key, l)).join('')}</tr>`;
    }).join('') + '</tbody></table>';
  const bad = ck.summary.filter((x) => x.verdict === 'NOT OK'), warn = ck.summary.filter((x) => x.verdict === 'WARNING');
  const list = (arr, cls) => arr.map((x) => `<div class="dv" data-go="chk:${x.module}" data-loc="${esc(x.location)}" style="cursor:pointer"><span class="t">${esc(x.title)}<span class="c">${esc(x.location)} · ${esc(x.clause)}</span></span><span class="pill ${cls}">${x.utilisation ? x.utilisation.toFixed(2) : x.verdict}</span></div>`).join('');
  const k = (lab, v, cls) => `<div class="kpi"><div class="k">${lab}</div><div class="v" style="color:var(--${cls})">${v}</div></div>`;
  return head('results', 'Design checks', 'Worst utilisation of each module at each location. Click a cell for the clause-by-clause working.')
    + (ck.errors && ck.errors.length ? banner(ck.errors) : '')
    + `<div class="kpis" style="margin-bottom:14px">${k('Locations', ck.locations.length, 'fg')}${k('Checks NOT OK', bad.length, bad.length ? 'bad' : 'ok')}${k('Warnings', warn.length, warn.length ? 'warn' : 'ok')}</div>`
    + `<div class="card"><h2>${icon('results', 18)} Utilisation by module and location</h2>${tbl}<div class="note" style="margin-top:8px">Utilisation = design effect / resistance. A WARNING asks for an action (for example precamber or entering missing forces); it is not a failure.</div></div>`
    + (bad.length ? `<div class="card"><h2>${icon('warn', 18)} Not OK</h2><div class="insp">${list(bad, 'bad')}</div></div>` : '')
    + (warn.length ? `<div class="card"><h2>${icon('warn', 18)} Warnings</h2><div class="insp">${list(warn, 'warn')}</div></div>` : '');
}
function pBasis() {
  const b = S.meta.basis, topics = [...new Set(b.items.map((x) => x.topic))];
  const src = (x) => `<span class="pill ${x === 'Code' ? 'ok' : x === 'Design note' ? 'info' : 'warn'}">${esc(x)}</span>`;
  const cards = topics.map((t) => `<div class="card"><h2>${icon('classify', 18)} ${esc(t)}</h2><table class="tbl basis-t"><thead><tr><th>Method or assumption</th><th>Clause</th><th>Justification</th><th class="c">Source</th></tr></thead><tbody>`
    + b.items.filter((x) => x.topic === t).map((x) => `<tr><td>${esc(x.item)}</td><td class="mut">${clauseLinks(x.clause, '; ')}</td><td>${esc(x.justification)}</td><td class="c">${src(x.source)}</td></tr>`).join('') + '</tbody></table></div>').join('');
  return head('classify', 'Basis of design', 'The order the girder is designed in. Click a box to open its check, or a clause to read it in the code.')
    + flowChart()
    + `<details class="card"><summary><b>${icon('warn', 16)} Points to confirm</b> <span class="mut">${b.confirm.length}</span></summary><ol style="margin:8px 0 0;padding-left:20px;line-height:1.7">${b.confirm.map((x) => `<li>${esc(x)}</li>`).join('')}</ol>
      <div class="note" style="margin-top:8px"><b>Code</b>: clause text checked (IRC:22-2015 through IRC:SP:120-2018). <b>Design note</b>: from PP83-PP84-A where the IRC:22 text is not in the book bank. <b>Assumption</b>: engineering choice to confirm.</div></details>`
    + `<details class="card"><summary><b>${icon('classify', 16)} Every method and assumption</b> <span class="mut">${b.items.length} items, printed as Annex A of the design note</span></summary><div style="margin-top:8px">${cards}</div></details>`;
}
/* Basis of design flow chart (v0.18, Viraj): lanes in design order; a box opens its check, a chip opens the clause */
function flowChart() {
  const ck = S.st.results && S.st.results.checks, worst = (st) => {
    const res = ck && ck.results && ck.results[st.module];
    if (!res) return '';
    const con = (r) => /construction/i.test(r.key + ' ' + r.title);
    const recs = Object.values(res).flat().filter((r) => !['uls_flexure', 'uls_shear'].includes(st.module) || con(r) === st.key.endsWith('_construction'));
    if (!recs.length) return '';
    return recs.some((r) => r.verdict === 'NOT OK') ? 'bad' : recs.some((r) => r.verdict === 'WARNING') ? 'warn' : 'ok';
  };
  const page = (p) => p === 'sec' ? 'sec:' + Object.keys(S.st.project.sections)[0] : p;
  const lock = (mod) => (S.meta.modules.find((m) => m.key === mod) || {}).status === 'Final' ? `<span class="fl-lock" title="Locked (Final)">🔒</span>` : '';
  const box = (st) => `<div class="fl-box ${worst(st)}" data-go="${esc(page(st.page))}" title="Open ${esc(st.title)}">
      <div class="fl-t">${lock(st.module)}${esc(st.title)}</div><div class="fl-w">${esc(st.what)}</div>
      <div class="fl-c">${st.cites.map((c) => `<a class="chip cl" data-cite="${esc(c.cite)}" title="Open the clause">${esc(c.label)}</a>`).join('')}</div></div>`;
  return `<div class="card flow">${S.meta.flow.map((l, i) => `${i ? '<div class="fl-down">▼</div>' : ''}<div class="fl-lane"><div class="fl-lt">${esc(l.title)}</div>
      <div class="fl-row">${l.steps.map(box).join('<div class="fl-arr">▶</div>')}</div></div>`).join('')}
    <div class="note" style="margin-top:10px">Box colour after Run: green all OK, amber a warning, red NOT OK. 🔒 = module locked (Final).</div></div>`;
}
/* ---------------- 3D view of the splice (v0.11, three.js in view3d.js) ---------------- */
const V3D_MODS = ['splice', 'tension_flange', 'stiffeners', 'bracing'];
function spliceWhich() { return (S.chkLoc || '').includes('II') ? 2 : 1; }
function spliceGirder(which) {
  const secs = S.st.project.sections || {}, locs = (S.st.project.forces && S.st.project.forces.locations) || [];
  const L = locs.find((l) => l.name === S.chkLoc && /splice/i.test(l.name)) || locs.find((l) => l.name.replace(/\s+/g, ' ').toLowerCase() === (which === 2 ? 'splice ii' : 'splice i'));
  const g = (L && secs[L.section]) || secs.Mid || Object.values(secs)[0];
  if (!g) return girderOf();
  const sum = (a) => a.reduce((x, p) => x + p.t, 0);
  return {bf: g.top[0].b, tf: sum(g.top), bb: g.bottom[0].b, tb: sum(g.bottom), dw: g.web_d, tw: g.web_t, name: L ? L.section : ''};
}
function splice3dSpec() {
  const which = spliceWhich(), pre = `s${which}_`, f = (part) => ({tp: cv(`${pre}${part}_tp`), wo: cv(`${pre}${part}_wo`), wi: cv(`${pre}${part}_wi`), nl: cv(`${pre}${part}_nl`), nt: cv(`${pre}${part}_nt`), pt: cv(`${pre}${part}_pt`)});
  return {which, g: spliceGirder(which), c: cv('splice_web_gap'), e: cv('splice_e'), pl: cv('splice_p_long'), bd: cv('bolt_d'), top: f('top'), bot: f('bot'),
    web: {tp: cv(`${pre}web_tp`), nc: cv(`${pre}web_nc`), nr: cv(`${pre}web_nr`), p: cv(`${pre}web_p`), e: cv(`${pre}web_e`)}};
}
function v3dSpec(mk) {
  if (mk === 'stiffeners') {
    const locs = (S.st.project.forces && S.st.project.forces.locations) || [], secs = S.st.project.sections;
    const sup = locs.find((l) => /end|support/i.test(l.name)), sn = sup ? sup.section : Object.keys(secs)[0], gg = secs[sn] || Object.values(secs)[0];   // the girder end over the bearing
    const sum = (a) => a.reduce((x, p) => x + p.t, 0);
    return {kind: 'girder', g: {bf: gg.top[0].b, tf: sum(gg.top), bb: gg.bottom[0].b, tb: sum(gg.bottom), dw: gg.web_d, tw: gg.web_t, name: sn || ''},
      c: cv('stiffener_spacing'), int: {b: cv('int_stiff_b'), t: cv('int_stiff_t')}, brg: {b: cv('brg_stiff_b'), t: cv('brg_stiff_t'), np: cv('brg_stiff_pairs')},
      studs: {d: cv('stud_dia'), h: cv('stud_height'), n: cv('studs_per_row'), pt: cv('stud_pitch_trans'), se: cv('stud_spacing_end'), sm: cv('stud_spacing_mid')}};
  }
  if (mk === 'bracing') {
    const secs = S.st.project.sections, gg = secs.Mid || Object.values(secs)[0], sum = (a) => a.reduce((x, p) => x + p.t, 0);
    return {kind: 'frame', g: {bf: gg.top[0].b, tf: sum(gg.top), bb: gg.bottom[0].b, tb: sum(gg.bottom), dw: gg.web_d, tw: gg.web_t},
      type: Math.round(cv('br_type') || 1), spacing: cv('br_girder_spacing'), h: cv('br_frame_h'), ab: cv('br_angle_b'), at: cv('br_angle_t'),
      gt: cv('br_gusset_t'), nbolts: cv('br_bolts'), bd: cv('bolt_d'), cs: {b: cv('br_cs_b'), t: cv('br_cs_t')}};
  }
  return Object.assign({kind: 'splice'}, splice3dSpec());
}
function v3dTitle(mk) {
  if (mk === 'stiffeners') return 'Girder end: bearing and intermediate stiffeners, studs';
  if (mk === 'bracing') return 'Cross frame and its connection to the girders';
  return `Splice ${spliceWhich() === 2 ? 'II' : 'I'} assembly`;
}
function v3dCard(mk) {
  if (!V3D_MODS.includes(mk)) return '';
  return `<details class="card v3card" id="v3card" open><summary><b>3D view · ${v3dTitle(mk)}</b> <span class="mut">built from the inputs on the right; not printed in the report</span></summary>
    <div class="v3bar"><button class="tbtn" data-v3="play">▶ Play assembly</button><button class="tbtn" data-v3="assembled">Show assembled</button><span class="grow"></span>
      <button class="tbtn" data-v3v="iso">3D</button><button class="tbtn" data-v3v="side">Side</button><button class="tbtn" data-v3v="top">Top</button><button class="tbtn" data-v3v="under">Underside</button><button class="tbtn" data-v3v="close">Close-up</button></div>
    <div id="v3d" class="v3d"><div class="mut" style="padding:20px">Loading the 3D view…</div></div><div id="v3info" class="cap2"></div></details>`;
}
let v3Pending = false, v3Assembled = false;
function mount3d(again) {
  const el = document.getElementById('v3d');
  if (!el) { if (window.SCD3D) window.SCD3D.dispose(); return; }
  if (!window.SCD3D) { if (!v3Pending) { v3Pending = true; window.addEventListener('scd3d-ready', () => { v3Pending = false; mount3d(); }, {once: true}); } return; }
  try {
    const lyp = S.page.startsWith('dd:');
    const sp = lyp ? bridge3dSpec() : v3dSpec(S.page.slice(4));
    if (!sp) { window.SCD3D.dispose(); el.innerHTML = '<div class="mut" style="padding:20px">Fix the highlighted layout input to see the bridge.</div>'; return; }
    const r = window.SCD3D.mount(el, sp, {assembled: again || v3Assembled});
    if (lyp) { applyLayers(); bridgeLegend(r); const info = document.getElementById('v3info'); if (r && info) info.textContent = bridgeInfo(r); return; }
    const info = document.getElementById('v3info');
    if (r && info && sp.kind === 'girder') info.textContent = `Girder end over the bearing, section “${sp.g.name}”: ${r.brg} pair${r.brg > 1 ? 's' : ''} of bearing stiffeners ${f0s(sp.brg.b)} × ${f0s(sp.brg.t)}, ${r.stiff} pairs of intermediate stiffeners ${f0s(sp.int.b)} × ${f0s(sp.int.t)} at ${f0s(sp.c)} mm, ${r.studs} studs Ø${f0s(sp.studs.d)} × ${f0s(sp.studs.h)} on the length shown.`;
    else if (r && info && sp.kind === 'frame') info.textContent = `${['', 'X frame, gussets bolted to the connection stiffeners', 'X frame, gussets welded to the connection stiffeners', 'K frame, diagonals to the bottom chord centre'][sp.type] || ''}: girders ${f0s(sp.spacing)} mm apart, ${r.members} members of 2 ISA ${f0s(sp.ab)} × ${f0s(sp.ab)} × ${f0s(sp.at)} back to back, gussets ${f0s(sp.gt)} mm, ${r.bolts} bolts M${f0s(sp.bd)}.`;
    else if (r && info) info.textContent = `Splice ${sp.which === 2 ? 'II' : 'I'}${sp.g.name ? ` on section “${sp.g.name}”` : ''}: ${r.plates} plates (each flange: 1 outer + 2 inner, either side of the web; web: 2), ${r.bolts} bolts M${Math.round(sp.bd)}.`;
  } catch (e) { el.innerHTML = `<div class="mut" style="padding:20px">3D view not available: ${esc(String(e))}</div>`; }
}
let t3d = null;
function remount3dSoon() { clearTimeout(t3d); t3d = setTimeout(() => mount3d(true), 500); }
function pCheckModule(mk) {
  const m = S.meta.modules.find((x) => x.key === mk) || {number: '', name: mk, codes: []};
  const ck = S.st.results && S.st.results.checks;
  const title = `${m.number} · ${esc(m.name)}`;
  if (!ck) return chkEmpty(title, CHK_SUB[mk] || '') + v3dCard(mk);
  const by = ck.results[mk] || {};
  const locs = ck.locations.filter((l) => by[l]).concat(Object.keys(by).filter((l) => !ck.locations.includes(l)));
  if (!S.chkLoc || !locs.includes(S.chkLoc)) S.chkLoc = locs[0];
  const chips = `<div class="chips">${locs.map((l) => {
    const x = ck.summary.find((y) => y.module === mk && y.location === l);
    return `<button class="chip${l === S.chkLoc ? ' on' : ''}" data-chkloc="${esc(l)}">${esc(l)} ${x ? `<span class="cl">${x.verdict === 'OK' ? (x.utilisation || 0).toFixed(2) : x.verdict}</span>` : ''}</button>`;
  }).join('')}</div>`;
  const one = [S.chkLoc];      // one location at a time (Viraj, v0.11)
  const groups = critGroups(by, one);
  const body = stagedBody(mk, m.number, groups, one) || '<div class="mut">No checks.</div>';
  return head(MODULE_ICON[mk] || 'check', title, CHK_SUB[mk] || '', chips) + v3dCard(mk)
    + `<div class="card sp"><div class="locbar">Design of <b>${esc(S.chkLoc)}</b>${locs.length > 1 ? ' <span class="mut">· pick another location above</span>' : ''}${LOC_APPLIES[mk] ? ` <span class="mut">· this check runs at ${LOC_APPLIES[mk]} (set the location type on the Forces page)</span>` : ''}</div>${body}</div>`;
}
function critGroups(by, locs) {
  const order = [], map = {};
  locs.forEach((l) => {
    const seen = {};
    (by[l] || []).forEach((r) => {
      seen[r.key] = (seen[r.key] || 0) + 1;
      const gk = r.key + '#' + seen[r.key];
      if (!map[gk]) { map[gk] = {}; order.push(gk); }
      map[gk][l] = r;
    });
  });
  return order.map((k) => map[k]);
}
/* Design-note flow (Viraj's Excel sheet 6A, v0.17): the construction stage on the bare steel girder first, then the
   service stage on the composite section, each a numbered heading with its clauses on the right. */
const STAGES = {
  sls: [
    ['Stresses due to differential shrinkage', 'IRC:22-2015 cl. 604.3; IRC:SP:120 Appendix IV', 'The slab shrinks against the steel girder; the restrained force is released on the long-term composite section.', ['sls_shrinkage']],
    ['Stresses due to differential temperature', 'IRC:6-2017 cl. 215.3, Fig. 16b; IRC:22-2015 cl. 604.5', 'Positive (rise) and reverse (fall) temperature differences across the composite section, calculated or typed by hand.', ['sls_temp_heating', 'sls_temp_reverse', 'sls_temp_hand', 'sls_extra']],
    ['Stresses by load case', 'IRC:22-2015 cl. 604.3', 'Each load acts on the section that exists when it is applied: steel girder and wet concrete on the steel section, SIDL and wearing coat on the long-term section, live load on the short-term section.', ['sls_stage', 'sls_none']],
    ['Rare combinations and stress checks', 'IRC:22-2015 cl. 604.3.1; IRC:6-2017 Table B.4', 'Live load leading and thermal leading combinations; each level takes the worst.', ['sls_combos', 'sls_girder_top', 'sls_girder_bot', 'sls_shear', 'sls_combined', 'sls_concrete']],
    ['Frequent and quasi-permanent combinations', 'IRC:22-2015 cl. 604.3.1; IRC:112-2020 cl. 12.2.1', '', ['sls_freq_girder_top', 'sls_freq_girder_bot', 'sls_quasi']],
    ['Check for deflection', 'IRC:22-2015 cl. 604.3.2', 'Deflections of each load case from the analysis (Forces page); live load within span/800, total within span/600 or offset by precamber.', ['defl_stages', 'defl_ll', 'defl_total']]],
  uls_flexure: [
    ['Construction stage: bare steel girder', 'IRC:24-2010 cl. 509.2, 509.3; IRC:22-2015 cl. 603.3.3.1',
      'The steel girder alone carries its self weight, the wet concrete and the construction load. The compression flange is held only at the cross frames, so lateral torsional buckling governs.',
      ['steel_md', 'ltb_mcr', 'ltb_md', 'flex_construction']],
    ['Service stage: composite section', 'IRC:22-2015 cl. 603.3.3.3, Annex I',
      'Once the slab has hardened the composite section carries the full ULS moment, with the plastic moment of Annex I.',
      ['plastic_mp', 'hybrid_rh', 'shear_connection', 'flex_uls', 'flex_seismic']]],
  uls_shear: [
    ['Design shear strength of the web, V<sub>d</sub>', 'IRC:24-2010 cl. 509.4; IRC:22-2015 cl. 603.3.3.2',
      'V<sub>d</sub> = V<sub>n</sub> / γ<sub>m0</sub>, where the nominal strength V<sub>n</sub> is governed by either 1) plastic shear resistance or 2) shear buckling resistance. The steel web carries all the shear in both stages.',
      ['shear_plastic', 'shear_buckling', 'shear_tension_field', 'shear_vd', 'shear_end_panel']],
    ['Construction stage: bare steel girder', 'IRC:24-2010 cl. 509.4', '', ['shear_construction']],
    ['Service stage: composite section', 'IRC:22-2015 cl. 603.3.3.2', '', ['shear_uls', 'shear_seismic']]],
};
/* Modules 4 and 5 on one page in Viraj's Excel order (v0.22.0, 2026-12-21): the shear strength first, because whether
   V exceeds 0.6 Vd decides Md or Mdv; then each stage checks shear and then the moment. Same records as the two
   module pages, only regrouped. */
STAGES.uls = [
  ['Design shear strength of the web, V<sub>d</sub>', 'IRC:24-2010 cl. 509.4; IRC:22-2015 cl. 603.3.3.2',
    'Shear is designed first: V<sub>d</sub> = V<sub>n</sub> / γ<sub>m0</sub>, the lesser of plastic shear and shear buckling. It decides below whether V &gt; 0.6 V<sub>d</sub>, and so whether the moment capacity is M<sub>d</sub> or the reduced M<sub>dv</sub>.',
    ['shear_plastic', 'shear_buckling', 'shear_tension_field', 'shear_vd', 'shear_end_panel']],
  ['Construction stage: bare steel girder, shear then flexure', 'IRC:24-2010 cl. 509.4, 509.2, 509.3; IRC:22-2015 cl. 603.3.3.1',
    'The steel girder alone carries its self weight, the wet concrete and the construction load. Shear V ≤ V<sub>d</sub> first, then the moment against M<sub>d,LT</sub>, reduced to M<sub>dv</sub> where V &gt; 0.6 V<sub>d</sub> (IRC:24 cl. 509.2.1.2).',
    ['shear_construction', 'steel_md', 'ltb_mcr', 'ltb_md', 'flex_construction']],
  ['Service stage: composite section, shear then flexure', 'IRC:22-2015 cl. 603.3.3.2, 603.3.3.3, Annex I',
    'The steel web carries all the shear; check V ≤ V<sub>d</sub>, then the plastic moment M<sub>p</sub> of Annex I, reduced to M<sub>dv</sub> where V &gt; 0.6 V<sub>d</sub>.',
    ['shear_uls', 'shear_seismic', 'plastic_mp', 'hybrid_rh', 'shear_connection', 'flex_uls', 'flex_seismic']]];
function pUlsCombined() {
  const MK = ['uls_shear', 'uls_flexure'], title = '4 + 5 · ULS Design Check';
  const sub = 'Shear and flexure together, in the order of your Excel sheet: V<sub>d</sub> first, then V against 0.6 V<sub>d</sub>, then M<sub>d</sub> or M<sub>dv</sub>.';
  const ck = S.st.results && S.st.results.checks;
  if (!ck) return chkEmpty(title, sub);
  const by = {};
  MK.forEach((mk) => Object.entries(ck.results[mk] || {}).forEach(([l, recs]) => { by[l] = (by[l] || []).concat(recs); }));
  const locs = ck.locations.filter((l) => by[l]).concat(Object.keys(by).filter((l) => !ck.locations.includes(l)));
  if (!locs.length) return chkEmpty(title, sub);
  if (!S.chkLoc || !locs.includes(S.chkLoc)) S.chkLoc = locs[0];
  const chips = `<div class="chips">${locs.map((l) => {
    const xs = ck.summary.filter((y) => MK.includes(y.module) && y.location === l);
    const bad = xs.some((x) => x.verdict === 'NOT OK'), mx = Math.max(0, ...xs.map((x) => x.utilisation || 0));
    return `<button class="chip${l === S.chkLoc ? ' on' : ''}" data-chkloc="${esc(l)}">${esc(l)} ${xs.length ? `<span class="cl">${bad ? 'NOT OK' : mx.toFixed(2)}</span>` : ''}</button>`;
  }).join('')}</div>`;
  const one = [S.chkLoc];
  const body = stagedBody('uls', '4', critGroups(by, one), one) || '<div class="mut">No checks.</div>';
  return head(MODULE_ICON.uls_shear || 'check', title, sub, chips)
    + `<div class="card sp"><div class="locbar">Design of <b>${esc(S.chkLoc)}</b>${locs.length > 1 ? ' <span class="mut">· pick another location above</span>' : ''} <span class="mut">· this check runs at End and Mid (set the location type on the Forces page)</span></div>${body}</div>`;
}
function stagedBody(mk, num, groups, one) {
  const keyOf = (g) => { const r = Object.values(g)[0]; return r && r.key; };
  const st = STAGES[mk];
  if (!st) return groups.map((g, k) => critHtml(`${num}.${k + 1}`, g, one)).join('');
  const used = new Set(), out = [];
  const stages = st.map(([t, c, intro, keys]) => [t, c, intro, groups.filter((g) => keys.includes(keyOf(g)) && !used.has(g) && used.add(g))]);
  const rest = groups.filter((g) => !used.has(g));
  if (rest.length) stages.push(['Other checks', '', '', rest]);
  let n = 0;
  stages.forEach(([t, c, intro, gs]) => {
    if (!gs.length) return;
    n++;
    out.push(`<div class="stage-h"><div class="stage-t">${num}.${n} ${t}</div><div class="crit-ref">${clauseLinks(c)}</div></div>${intro ? `<div class="stage-i">${intro}</div>` : ''}`);
    gs.forEach((g, k) => out.push(critHtml(`${num}.${n}.${k + 1}`, g, one)));
  });
  return out.join('');
}
function critHtml(num, g, allLocs) {
  const locs = allLocs.filter((l) => g[l]);
  const sl = g[S.chkLoc] ? S.chkLoc : locs[locs.length - 1];
  const rec = g[sl], d = rec.desc || {}, sh = (k) => (rec.symh && rec.symh[k]) || esc(k);
  const head = `<div class="crit-h"><div><div class="crit-t">${num} ${(rec.titleh || esc(rec.title)).replace(/ \([^()]*\)$/, '')}</div>`
    + (rec.steps && rec.steps.length || (rec.sample || []).some((r) => r.fx && r.fx.length) ? '' : `<div class="crit-f">${(rec.flines || []).join('<br>')}</div>`)
    + (!(rec.sample || []).length && Object.keys(d).some((k) => d[k]) ? `<div class="where">where,<table>${rec.values.filter(([k]) => d[k]).map(([k]) => `<tr><td class="sy">${sh(k)}</td><td class="eq">=</td><td>${esc(d[k])}</td></tr>`).join('')}</table></div>` : '')
    + `</div><div class="crit-ref">${clauseLinks(rec.clause)}</div></div>`;
  /* one row per variable, the Excel design-note columns (Viraj v0.17): description | symbol | = | formula | value | unit */
  const rows = (rec.sample || []).map((r) => {
    if (r.text) return `<tr><td colspan="6" class="tx">${r.text}</td></tr>`;
    const fx = r.fx || r.parts.slice(0, -1), val = r.val != null ? r.val : (r.parts[r.parts.length - 1] || '');
    return `<tr><td class="ds">${r.desc || ''}</td><td class="sy">${r.sym}</td><td class="eq">=</td><td class="fx">${fx.join(' = ')}${fx.length && val !== '' ? ' =' : ''}</td><td class="vl">${val !== '' ? `<span class="box${fx.length ? '' : ' in'}">${String(val).replace(/<\/?b>/g, '')}</span>` : ''}</td><td class="un">${r.unit || ''}</td></tr>`;
  }).join('');
  const sample = rows ? `${locs.length > 1 ? `<div class="mut" style="margin:8px 0 2px">At ${esc(sl)}; the other locations are tabulated below.</div>` : ''}<table class="wk steps xl"><tbody>${rows}</tbody></table>` : '';
  let t1 = '';
  if (rec.key === 'plastic_mp' && rec.table && rec.table.length) {
    const applies = {};
    locs.forEach((l) => (g[l].table || []).slice(1).forEach((r) => { if (r[r.length - 1].startsWith('Applicable')) (applies[r[0]] = applies[r[0]] || []).push(l); }));
    const XU = {1: 'x<sub>u</sub> = a A<sub>s</sub> / b<sub>eff</sub>', 2: 'x<sub>u</sub> = d<sub>s</sub> + (a A<sub>s</sub> − b<sub>eff</sub> d<sub>s</sub>) / (2 b<sub>f</sub> a)', 3: 'x<sub>u</sub> = d<sub>s</sub> + t<sub>f</sub> + {a (A<sub>s</sub> − 2 A<sub>f</sub>) − b<sub>eff</sub> d<sub>s</sub>} / (2 a t<sub>w</sub>)'};
    const MP = {1: 'M<sub>p</sub> = A<sub>s</sub> f<sub>y</sub> (d<sub>c</sub> + 0.5 d<sub>s</sub> − λ x<sub>u</sub>/2) / γ<sub>m</sub>', 2: 'M<sub>p</sub> = f<sub>y</sub> [A<sub>s</sub> {d<sub>c</sub> + 0.5 d<sub>s</sub> (1 − λ)} − b<sub>f</sub> (x<sub>u</sub> − d<sub>s</sub>) {x<sub>u</sub> + (1 − λ) d<sub>s</sub>}] / γ<sub>m</sub>', 3: 'M<sub>p</sub> = f<sub>y</sub> [A<sub>s</sub> {d<sub>c</sub> + 0.5 d<sub>s</sub> (1 − λ)} − 2 A<sub>f</sub> {0.5 t<sub>f</sub> + (1 − λ/2) d<sub>s</sub>} − t<sub>w</sub> (x<sub>u</sub> − d<sub>s</sub> − t<sub>f</sub>) {x<sub>u</sub> + (1 − λ) d<sub>s</sub> + t<sub>f</sub>}] / γ<sub>m</sub>'};
    const cond = {1: 'b<sub>eff</sub> d<sub>s</sub> &gt; a A<sub>s</sub>', 2: 'b<sub>eff</sub> d<sub>s</sub> &lt; a A<sub>s</sub> &lt; b<sub>eff</sub> d<sub>s</sub> + 2a A<sub>f</sub>', 3: 'b<sub>eff</sub> d<sub>s</sub> + 2a A<sub>f</sub> &lt; a A<sub>s</sub>'};
    t1 = `<div class="t-cap">Table I.1 Positive moment capacity of composite section with full shear interaction <span class="mut">(IRC:22-2015)</span></div>
      <table class="tbl code"><thead><tr><th>Case</th><th>Position of plastic neutral axis</th><th>Value of x<sub>u</sub></th><th>Moment capacity M<sub>p</sub></th><th>At ${esc(sl)}</th><th>Applies at</th></tr></thead><tbody>`
      + rec.table.slice(1).map((r) => `<tr class="${applies[r[0]] ? 'app' : ''}"><td>${r[0]}</td><td>${esc(r[1])} (Fig. I.${r[0]})<br><i>${cond[r[0]]}</i></td><td>${XU[r[0]]}</td><td>${MP[r[0]]}</td><td>${esc(r[3])}<br><b>${esc(r[4])}</b></td><td>${esc((applies[r[0]] || ['-']).join(', '))}</td></tr>`).join('') + '</tbody></table>';
  }
  if (!t1 && rec.table && rec.table.length > 1) {      /* any other table of a record (v0.19: SLS stresses by load case, combinations, deflections) */
    const num = (c) => /^-?[\d,]+(\.\d+)?$/.test(String(c).trim());
    t1 = `<div class="tscroll"><table class="tbl xtab"><thead><tr>${rec.table[0].map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>`
      + rec.table.slice(1).map((r) => `<tr>${r.map((c, j) => `<td class="${j && num(c) ? 'r' : ''}">${j === 0 ? `<b>${esc(c)}</b>` : esc(c)}</td>`).join('')}</tr>`).join('') + '</tbody></table></div>';
  }
  const fig0 = rec.sketch && rec.sketch.type === 'temp' ? `<div class="figc">${tempSvg(rec.sketch)}<div class="mut">${esc(rec.sketch.caption || '')}</div></div>` : '';
  const fig = fig0 || (rec.sketch && rec.sketch.type === 'pna' ? `<div class="figc">${pnaSvg(rec.sketch)}<div class="mut">Fig. I.${rec.sketch.case}: stress distribution at ${esc(sl)} (IRC:22-2015 Annex I)</div></div>` : '');
  const trows = [], seen = new Set(), symOf = {};
  const add = (sym, un, r) => { if (sym && !seen.has(sym)) { seen.add(sym); trows.push([sym, un]); symOf[sym] = (r.symh && r.symh[sym]) || esc(sym); } };
  locs.forEach((l) => { g[l].values.forEach(([k, , un]) => add(k, un, g[l])); (g[l].steps || []).forEach((st) => { if (st.sym && st.value != null) add(st.sym, st.unit, g[l]); }); });
  const val = (r, sym) => { const v = r.values.find((x) => x[0] === sym); if (v) return fnum(v[1], v[2]); const st = (r.steps || []).find((x) => x.sym === sym && x.value != null); return st ? fnum(st.value, st.unit) : '-'; };
  const [rs, ls] = rec.syms || ['Result', 'Capacity'];
  const body = trows.map(([sym, un]) => [symOf[sym], esc(u(un)), ...locs.map((l) => val(g[l], sym))]);
  if (rec.table && rec.table.length) body.push(['Case (Table I.1)', '-', ...locs.map((l) => ((g[l].table || []).slice(1).find((r) => r[r.length - 1].startsWith('Applicable')) || ['-'])[0])]);
  if (!seen.has(rs) && !(rs === 'Result' && locs.every((l) => g[l].limit == null))) body.push([sh(rs), esc(u(rec.unit)), ...locs.map((l) => fnum(g[l].result))]);
  if (locs.some((l) => g[l].limit != null)) {
    if (!seen.has(ls)) body.push([sh(ls), esc(u(rec.unit)), ...locs.map((l) => g[l].limit != null ? fnum(g[l].limit) : '-')]);
    body.push(['Ratio', '-', ...locs.map((l) => g[l].utilisation != null ? g[l].utilisation.toFixed(2) : '-')]);
    body.push(['Status', '-', ...locs.map((l) => `<span class="st-${g[l].verdict.replace(' ', '')}">${g[l].verdict}</span>`)]);
  }
  const tbl = !body.length || locs.length < 2 ? '' :     /* one location: the lines above already give every value */ `<table class="tbl sno"><thead><tr><th>S. No.</th><th>Component</th><th>Unit</th>${locs.map((l) => `<th class="${l === sl ? 'sel' : ''}">${esc(l)}</th>`).join('')}</tr></thead><tbody>`
    + body.map((r, k) => `<tr><td>${k + 1}</td>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('') + '</tbody></table>';
  const notes = {};
  locs.forEach((l) => { if (g[l].note) (notes[g[l].noteh || esc(g[l].note)] = notes[g[l].noteh || esc(g[l].note)] || []).push(l); });
  const nt = Object.entries(notes).map(([n, at]) => `<div class="cnote"><i>Note${locs.length > 1 ? (at.length === locs.length ? ' (all locations)' : ` (${at.map(esc).join(', ')})`) : ''}:</i> ${n}</div>`).join('');
  const why = codeBasis(rec);
  return `<div class="crit">${head}${sample}${t1}${fig}${tbl}${nt}${why}</div>`;
}

/* ---------------- code basis and the IRC clause window (v0.18, Viraj) ---------------- */
/* Every clause the app prints is a link: a click opens the clause in a small side window, with its text and the
   page of the code PDF from the codes folder on this PC. */
const LIB_CODE = /^(IRC\s?:\s?(?:SP\s?:\s?)?(?:22|24|112|6|120|143)\b(?:-\d{4})?|IS\s?:?\s?(?:800|2062)\b(?::\d{4})?)/i;
function clauseLinks(clause, sep = '<br>') {
  let code = '';
  return (clause || '').split(/;\s*/).map((c) => {
    const m = c.match(LIB_CODE), anyCode = /^(IRC|IS|EN|BS|AASHTO)\b/i.test(c);
    if (m) code = m[1]; else if (anyCode) code = '';
    const cite = m ? (c.slice(m[0].length).trim() ? c : '') : (code && /^(cl\.|Annex|Table|Fig\.|Appendix|\d)/.test(c) ? `${code} ${c}` : '');
    return cite ? `<a class="cl" data-cite="${esc(cite)}" title="Open the clause">${esc(c)}</a>` : esc(c);
  }).join(sep);
}
function codeBasis(rec) {
  if (!rec.basis && !(rec.cites || []).length) return '';
  const chips = (rec.cites || []).map((c) => `<a class="chip cl" data-cite="${esc(c.cite)}" title="Open the clause">${esc(c.label)}</a>`).join('');
  return `<div class="cbasis"><div class="bh">${icon('classify', 14)} Code basis</div>${chips ? `<div class="chips">${chips}</div>` : ''}${rec.basis ? `<div class="bt">${(rec.basish || esc(rec.basis)).replace(/\n/g, '<br>')}</div>` : ''}</div>`;
}
const CW = {cite: '', data: null, tab: 0, big: false, left: false};
function cwFit() {     /* enlarged on the left: end where the right panel starts (device QA v0.18.2) */
  const w = $('#clwin'), rp = document.querySelector('#right');
  if (!w) return;
  if (CW.big && CW.left && rp && rp.offsetWidth) w.style.width = Math.max(440, rp.getBoundingClientRect().left - w.getBoundingClientRect().left - 12) + 'px';
  else w.style.width = '';
}
window.addEventListener('resize', cwFit);
async function openClause(cite) {
  CW.cite = cite; CW.tab = 0;
  let w = $('#clwin');
  if (!w) { w = document.createElement('div'); w.id = 'clwin'; w.className = 'clwin'; document.body.appendChild(w); }
  w.hidden = false; w.classList.toggle('big', CW.big); w.classList.toggle('left', CW.left);
  w.innerHTML = `<div class="cw-h"><b>${esc(cite)}</b></div><div class="cw-b mut">Looking up the clause…</div>`;
  try { CW.data = await api('clause', {cite}); } catch (e) { w.innerHTML = `<div class="cw-h"><b>${esc(cite)}</b><span class="grow"></span><button class="cwb" data-cw="x">✕</button></div><div class="cw-b">${esc(e.message)}</div>`; return; }
  drawClause();
}
function drawClause() {
  const w = $('#clwin'), d = CW.data, its = d.items || [];
  const it = its[CW.tab] || its[0];
  const tabs = its.length > 1 ? `<div class="cw-tabs">${its.map((x, k) => `<button class="${k === CW.tab ? 'on' : ''}" data-cwtab="${k}">${esc((x.code || '').replace(/-\d{4}$/, ''))} ${esc(x.number)}</button>`).join('')}</div>` : '';
  let body;
  if (!it) body = `<p>This citation is not in the code library yet.</p>`;
  else {
    const amd = (it.amended || []).map((a) => `<div class="cw-amd"><b>${esc(a.by || 'Amendment')}</b><br>${esc(a.change || '')}</div>`).join('');
    const page = it.pdf_page ? `Page ${esc(it.page || '?')} of the code (PDF page ${it.pdf_page})` : '';
    const com = (it.commentary || []).map((c) => `<a class="chip cl" data-cite="${esc(c.cite)}">${esc(c.cite.replace(/-\d{4}/, ''))}</a>`).join('');
    const pdf = it.pdf && it.pdf_page
      ? `<iframe class="cw-pdf" src="/api/codepdf/${encodeURIComponent(it.prefix)}#page=${it.pdf_page}&view=FitH" title="${esc(it.code)} page ${it.pdf_page}"></iframe>`
      : `<div class="note warn">${icon('warn', 14)} The PDF of ${esc(it.code)} is not in the codes folder${d.codes_dir ? ` (${esc(d.codes_dir)})` : ''}. Put it there, or choose another folder below, to read the clause page here.</div>`;
    body = `<div class="cw-t">${esc(it.label)}${it.title ? ` · ${esc(it.title)}` : ''}</div>
      <div class="mut cw-p">${page}${it.verified === 'unverified' ? ' · <span class="pill warn">not checked against the code text</span>' : ''}</div>
      ${amd}${it.summary ? `<div class="cw-s"><div class="bh">In short</div>${esc(it.summary)}</div>` : ''}
      ${it.excerpt ? `<details class="cw-x"${it.pdf ? '' : ' open'}><summary>Clause text (extract)</summary>${esc(it.excerpt)}</details>` : ''}
      ${com ? `<div class="cw-c"><span class="mut">Commentary:</span> ${com}</div>` : ''}${pdf}`;
  }
  cwFit();
  w.innerHTML = `<div class="cw-h">${icon('classify', 16)}<b>${esc(CW.cite)}</b><span class="grow"></span>
      <button class="cwb" data-cw="side" title="Move to the ${CW.left ? 'right' : 'left'} side, to see the panel under it">⇆</button><button class="cwb" data-cw="big" title="${CW.big ? 'Smaller' : 'Larger'}">${CW.big ? '⇲' : '⤢'}</button><button class="cwb" data-cw="x" title="Close">✕</button></div>
    ${tabs}<div class="cw-b">${body}</div>
    <div class="cw-f"><span class="mut">Codes folder:</span> ${d.codes_dir ? esc(d.codes_dir) : '<i>not found</i>'} <button class="tbtn" data-cw="dir">Change…</button></div>`;
}
document.addEventListener('click', async (e) => {
  const a = e.target.closest('[data-cite],[data-cw],[data-cwtab]');
  if (!a) return;
  e.preventDefault(); e.stopPropagation();
  if (a.dataset.cite) return openClause(a.dataset.cite);
  if (a.dataset.cwtab) { CW.tab = +a.dataset.cwtab; return drawClause(); }
  const k = a.dataset.cw, w = $('#clwin');
  if (k === 'x') w.hidden = true;
  else if (k === 'side') { CW.left = !CW.left; w.classList.toggle('left', CW.left); drawClause(); }
  else if (k === 'big') { CW.big = !CW.big; w.classList.toggle('big', CW.big); drawClause(); }
  else if (k === 'dir') {
    const p = await pickPath('folder', CW.data && CW.data.codes_dir || '');
    if (p == null) return;
    const r = await api('set_codes_dir', {path: p});
    if (!r.ok) return toast(esc(r.error), 'bad');
    toast('Codes folder: ' + esc(r.codes_dir)); openClause(CW.cite);
  }
}, true);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('#clwin') && !$('#clwin').hidden) $('#clwin').hidden = true; });
/* a click into the PDF takes the keyboard into the viewer, where Esc never reaches the page: take focus back when the
   pointer leaves the PDF, so Esc still closes the window (device QA v0.18.0) */
document.addEventListener('mouseover', () => {
  const a = document.activeElement;
  if (a && a.tagName === 'IFRAME' && a.classList.contains('cw-pdf')) { const h = $('#clwin .cw-h'); if (h) { h.tabIndex = -1; h.focus({preventScroll: true}); } }
});

/* temperature difference profile, IRC:6 Fig. 16b, drawn like Viraj's sheet (v0.19) */
function tempSvg(sk) {
  const W = 360, H = 230, top = 16, zc = Math.min(sk.D, Math.max(...sk.pts.map((p) => p[0]).filter((z) => z < sk.D)) + 120);
  const Y = (z) => z <= zc ? top + (z / zc) * 170 : top + 170 + ((z - zc) / Math.max(sk.D - zc, 1)) * 30;
  const tmax = Math.max(...sk.pts.map((p) => Math.abs(p[1])), 1), ax = sk.case === 'heating' ? 120 : 240, k = 105 / tmax;
  const X = (T) => ax + T * k;
  const pts = sk.pts.concat(sk.case === 'heating' ? [[sk.D, 0]] : []);
  const poly = pts.map(([z, T]) => `${X(T).toFixed(1)},${Y(z).toFixed(1)}`).join(' ');
  const fill = `${ax},${Y(0)} ${poly} ${ax},${Y(pts[pts.length - 1][0])}`;
  const lab = sk.pts.filter(([z, T], i) => i === 0 || Math.abs(T) > 1e-9 || z === sk.h1).map(([z, T]) => `<text x="${T >= 0 ? Math.max(X(T) + 4, ax + 50) : Math.min(X(T) - 4, ax - 50)}" y="${Y(z) + 4}" text-anchor="${T >= 0 ? 'start' : 'end'}" font-size="10">${T.toFixed(T % 1 ? 2 : 0)} °C</text>`).join('');
  const dim = (z1, z2, x, t) => `<line x1="${x}" y1="${Y(z1)}" x2="${x}" y2="${Y(z2)}" stroke="#0a84ff" marker-start="url(#ta)" marker-end="url(#ta)"/><text x="${x - 4}" y="${(Y(z1) + Y(z2)) / 2 + 3}" text-anchor="end" font-size="10" fill="#0a84ff">${t}</text>`;
  const h2a = sk.case === 'heating' ? sk.h1 : sk.h, h2b = h2a + 400;
  return `<svg viewBox="0 0 ${W} ${H}" class="tsk" width="${W}" height="${H}"><defs><marker id="ta" viewBox="0 0 6 6" refX="3" refY="3" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0L6,3L0,6z" fill="#0a84ff"/></marker></defs>
    <rect x="${ax - 46}" y="${Y(0)}" width="92" height="${Y(sk.h) - Y(0)}" fill="#d8d3c8" stroke="#888"/>
    <line x1="${ax}" y1="${Y(sk.h)}" x2="${ax}" y2="${Y(sk.D)}" stroke="#555" stroke-width="3"/>
    <line x1="${ax - 20}" y1="${Y(sk.D)}" x2="${ax + 20}" y2="${Y(sk.D)}" stroke="#555" stroke-width="3"/>
    <polygon points="${fill}" fill="${sk.case === 'heating' ? 'rgba(255,90,40,.22)' : 'rgba(10,132,255,.2)'}" stroke="none"/>
    <polyline points="${poly}" fill="none" stroke="${sk.case === 'heating' ? '#d0461a' : '#0058b0'}" stroke-width="2"/>
    ${lab}${dim(0, sk.h1, ax - 52, 'h₁')}${dim(h2a, h2b, ax - 52, 'h₂')}${dim(0, sk.h, 30, 'h')}
    ${zc < sk.D ? `<text x="${ax + 6}" y="${Y(zc) + 14}" font-size="9" fill="#888">≈ (depth not to scale below)</text>` : ''}</svg>`;
}
/* ---------------- 3 · design forces ---------------- */
const FC = ['N', 'Vy', 'Vz', 'Mx', 'My', 'Mz'];
const FUNIT = {N: 'kN', Vy: 'kN', Vz: 'kN', Mx: 'kNm', My: 'kNm', Mz: 'kNm'};
const FTYPES = ['ULS', 'Seismic', 'Construction', 'Rare', 'Frequent', 'Quasi', 'Fatigue'];
const FTYPE_NOTE = {ULS: 'Ultimate limit state, basic combinations', Seismic: 'Ultimate limit state, seismic combinations', Construction: 'Construction stage, bare steel girder: steel-only section design (factored self weight + wet concrete + construction load)', Rare: 'SLS rare (characteristic)', Frequent: 'SLS frequent', Quasi: 'SLS quasi-permanent', Fatigue: 'Fatigue load model'};
const FMAP = [
  ['N', 'Axial force along the girder. Tension positive.', 'Axial', 'N', 'Fx'],
  ['Vy', 'Shear across the deck (horizontal, along y).', 'Shear-y', 'Vy', 'Fy'],
  ['Vz', 'Vertical shear (along z). Carried by the web.', 'Shear-z', 'Vz', 'Fz'],
  ['Mx', 'Torsion about the girder axis x.', 'Torsion', 'Mt', 'Mx'],
  ['My', 'Main (longitudinal) bending about y. Sagging positive: bottom flange in tension.', 'Moment-y', 'My', 'My'],
  ['Mz', 'Lateral bending about the vertical axis z.', 'Moment-z', 'Mz', 'Mz'],
];
let tForces = null;
const FD = () => S.fd || (S.fd = JSON.parse(JSON.stringify(S.st.project.forces)));
const fLocIdx = () => S.page.startsWith('forces:') ? +S.page.slice(7) : S.page === 'forces' ? Math.min(S.floc || 0, FD().locations.length - 1) : -1;
const fNum = (v) => v === 0 ? '' : String(Number(v.toFixed(3)));
const fFilledAll = () => FD().locations.reduce((a, l) => a + fFilled(l), 0);
const fFilled = (loc) => FTYPES.reduce((a, t) => a + (loc.combos[t] || []).filter((r) => FC.some((c) => r[c] !== 0)).length, 0);

const LOC_ROLE = {end: 'End', mid: 'Mid', splice: 'Splice', other: 'Other'};
function locRole(l) {     /* as scd.modules.forces.model.Location.role */
  if (l.kind) return l.kind;
  const n = l.name.toLowerCase();
  return n.includes('splice') ? 'splice' : n.includes('mid') ? 'mid' : /end|support|pier/.test(n) ? 'end' : 'other';
}
const LOC_APPLIES = {uls_flexure: 'End and Mid', uls_shear: 'End and Mid', sls: 'End and Mid', fatigue: 'End, Mid and splices', shear_studs: 'End, Mid and splices',
  stiffeners: 'End and Mid', welds: 'End and Mid', splice: 'splices only', tension_flange: 'splices only'};
function pForcesHome() {
  const f = FD(), w = S.st.forces_warnings || [];
  const map = `<table class="tbl ftmap"><thead><tr><th>Ours</th><th>What it is</th><th>Midas Civil</th><th>SOFiSTiK</th><th>LUSAS</th><th>Unit</th></tr></thead><tbody>`
    + FMAP.map(([k, m, a, b, c]) => `<tr><td><b>${k}</b></td><td class="wrap">${m}</td><td>${a}</td><td>${b}</td><td>${c}</td><td>${FUNIT[k]}</td></tr>`).join('') + '</tbody></table>';
  const fac = `<table class="tbl"><thead><tr><th>Combination type</th><th>γ on steel stage row</th><th>γ on long-term row</th></tr></thead><tbody>`
    + FTYPES.map((t) => `<tr><td style="white-space:normal">${t} <span class="mut">· ${FTYPE_NOTE[t]}</span></td>${[0, 1].map((j) => `<td><div class="inp" style="display:inline-flex"><input type="number" step="any" min="0" data-ff="${t}.${j}" value="${f.factors[t][j]}"></div></td>`).join('')}</tr>`).join('') + '</tbody></table>';
  return head('forces', 'Axes and signs', 'Module 3 · The sign convention, your software\'s names for each force, and the load factors on the permanent rows')
    + `<div id="fBanner">${(S.errors.forces || []).length ? banner(S.errors.forces) : ''}</div>`
    + `<div class="card"><h2>${icon('axes', 18)} Our sign convention <span class="hint">read this once, then map your software's output to it</span></h2>
      <div class="sketch">${SK.forces3d()}</div>
      <div class="grid2" style="grid-template-columns:1.6fr 1fr;align-items:start;margin-top:10px"><div>${map}</div>
      <div class="note"><b>Axes.</b> x runs along the girder, y across the deck, z points up. Forces are those at the cut face looking towards increasing x.<br><br>
      <b>Check one case before you paste.</b> Programs and element local axes differ in sign. Self weight at mid span must give a <b>positive My</b> (sagging). If your output shows it negative, switch on <b>Flip sign of My</b> for that location.<br><br>
      <b>Units.</b> kN and kNm, per girder (grillage member forces).</div></div></div>`
    + `<div class="card"><h2>${icon('props', 18)} Load factors on the permanent rows <span class="hint">used to split My by construction stage</span></h2>
      <div class="grid2" style="grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);align-items:start">${fac}<div class="note">Each location has two unfactored rows: <b>steel girder + wet concrete</b> (acts on the steel section) and <b>SIDL + wearing coat</b> (acts on the long-term composite section, m = ${S.st.project.design.m_long}). For every combination:<br><br>
      My<sub>short-term</sub> = My<sub>comb</sub> − γ<sub>1</sub>·My<sub>steel</sub> − γ<sub>2</sub>·My<sub>long</sub><br><br>acts on the short-term composite section (m = ${S.st.project.design.m_short}), so Semi-Compact sections can be checked by summing elastic stresses stage by stage (IRC:22-2015 cl. 603.1). Default γ = 1.35 at ULS and seismic (IRC:6 Annex B), 1.0 at SLS, 0 for fatigue. Change them to match your combinations.</div></div></div>`;
}
const fWarn = (w) => `<div id="fBanner">${(S.errors.forces || []).length ? banner(S.errors.forces) : ''}${w.length ? `<div class="banner">${icon('warn', 18)}<div><b>Check the sign of My</b>${w.map(esc).join('<br>')}</div></div>` : ''}</div>`;

function fRowHtml(t, i, r, removable) {
  return `<tr data-row="${t}.${i}"><td class="nm"><input data-fc="${t}.${i}.name" value="${esc(r.name)}"></td>${FC.map((c) => `<td><input class="num" inputmode="decimal" data-fc="${t}.${i}.${c}" value="${fNum(r[c])}" placeholder="0"></td>`).join('')}
    <td class="x">${removable ? `<button class="iconbtn" data-fdel="${t}.${i}" title="Remove this combination">${icon('delete', 15)}</button>` : ''}</td></tr>`;
}
function pForcesLoc(i) {
  const f = FD(), l = f.locations[i];
  if (!l) return '<div class="empty">Location not found.</div>';
  return head('location', `Forces at ${esc(l.name)}`, 'Module 3 · One row is one combination: all six forces act together',
      `<span class="seg">${f.locations.map((x, k) => `<button data-go="forces:${k}" class="${k === i ? 'on' : ''}">${esc(x.name)}</button>`).join('')}</span>`)
    + fWarn(S.st.forces_warnings || [])
    + (S.st.forces_note ? `<div class="banner">${icon('warn', 18)}<div><b>Placeholder forces</b>${esc(S.st.forces_note)}</div></div>` : '')
    + fEditor(i)
    + `<div class="card"><h2>${icon('forces', 18)} Enter the forces <span class="hint">three ways, use any mix</span></h2>
      <div class="grid3" style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px">
        <div class="note"><b>1 · Type them in</b><br>Pick a location just below; each combination type, including Construction stage (bare steel), has its own table.</div>
        <div class="note"><b>2 · Copy and paste</b><br>Copy a block of rows from Excel, Midas, SOFiSTiK or LUSAS, click the first cell of a table, Ctrl+V.</div>
        <div class="note"><b>3 · Import a workbook</b><br><a href="#" data-cmd="fTemplate">Excel template</a>, fill one sheet per location, then <a href="#" data-cmd="fImport">Import</a>.</div></div>
      <div class="frow" style="margin-top:12px"><span class="grow"></span><button class="tbtn" data-cmd="fPlaceholder">${icon('excel', 16)} Fill with PP83-PP84 Excel forces</button></div></div>`
;
}
function fEditor(i) {
  const f = FD(), l = f.locations[i];
  if (!l) return '<div class="empty">Location not found.</div>';
  const secs = Object.keys(S.st.project.sections);
  const hdr = `<tr><th class="nm">Combination</th>${FC.map((c) => `<th>${c} <span class="u">${FUNIT[c]}</span></th>`).join('')}<th class="x"></th></tr>`;
  const blocks = FTYPES.map((t) => {
    const rows = l.combos[t] || [];
    return `<tbody class="fblk"><tr class="fth t-${t}"><td colspan="8"><b>${t === 'Construction' ? 'Construction stage (bare steel)' : t}</b> <span class="mut">· ${FTYPE_NOTE[t]} · ${rows.length} row${rows.length === 1 ? '' : 's'}</span><button class="addplate" data-fadd="${t}">+ Add ${t} combination</button></td></tr>`
      + rows.map((r, k) => fRowHtml(t, k, r, true)).join('') + '</tbody>';
  }).join('');
  const perm = `<table class="tbl ftbl"><thead>${hdr}</thead><tbody>${fRowHtml('perm_steel', 0, l.perm_steel, false).replace(/data-fc="perm_steel\.0\.name"/, 'data-fc="perm_steel.0.name" readonly')}${fRowHtml('perm_long', 0, l.perm_long, false).replace(/data-fc="perm_long\.0\.name"/, 'data-fc="perm_long.0.name" readonly')}</tbody></table>`;
  return `<div class="card"><h2>${icon('location', 18)} Forces at ${esc(l.name)} <span class="hint">one row is one combination: all six forces act together</span></h2><div class="frow">
        <div class="field" style="margin:0"><label>Section at this location</label><div class="inp"><select data-floc="section">${secs.map((s) => `<option${s === l.section ? ' selected' : ''}>${esc(s)}</option>`).join('')}</select></div></div>
        <div class="field" style="margin:0"><label>Location type <span class="mut">decides which checks run here</span></label><div class="inp"><select data-floc="kind">${[['', 'From the name (' + LOC_ROLE[locRole(l)] + ')'], ['end', 'End / support'], ['mid', 'Mid span'], ['splice', 'Splice'], ['other', 'Other']].map(([k, t]) => `<option value="${k}"${k === (l.kind || '') ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></div></div>
        <label class="tog"><input type="checkbox" data-floc="flip_my"${l.flip_my ? ' checked' : ''}><span></span>Flip sign of My <span class="mut">(my software gives sagging as negative)</span></label>
        <span class="grow"></span><button class="tbtn" data-cmd="fTemplate">${icon('excel', 16)} Excel template</button><button class="tbtn" data-cmd="fImport">${icon('import', 16)} Import from Excel</button><button class="tbtn" data-go="forces">${icon('axes', 16)} Sign convention</button></div></div>
      <div class="card"><h2>${icon('props', 18)} <span style="white-space:nowrap">Load cases</span> <span class="hint">unfactored, from your analysis · the SLS stresses are M/Z of each case on its own section, and the rare combinations are built from them · δ = deflection of each case, for the deflection check and precamber</span></h2>${fCasesHtml(l)}
        <div class="frow" style="margin-top:8px"><span class="mut">Paste the five rows straight from your software. Steel DL and wet concrete act on the steel section, SIDL and wearing coat on the long-term section, live load on the short-term section.</span><span class="grow"></span><button class="tbtn" data-cmd="fPermFromCases">Fill the permanent loads below from these</button></div></div>
      <div class="card"><h2>${icon('props', 18)} <span style="white-space:nowrap">Permanent loads by stage</span> <span class="hint">unfactored · used by Semi-Compact ULS and the "rare combination rows" SLS option: splits My between the steel, long-term and short-term sections</span></h2>${perm}</div>
      <div class="card"><h2>${icon('classify', 18)} Temperature stresses by hand <span class="hint">used when Check inputs → Temperature difference = by hand · compression +</span></h2>${fTempHtml(l)}</div>
      <div class="card"><h2>${icon('forces', 18)} Load combinations <span class="hint">paste straight from Excel or your software's table: click the first cell, Ctrl+V</span></h2>
        <table class="tbl ftbl"><thead>${hdr}</thead>${blocks}</table></div>`;
}

const LCASES = [['steel', 'Steel girder dead load'], ['wet', 'Wet concrete (deck slab)'], ['sidl', 'SIDL (crash barrier, railing)'], ['wc', 'Wearing coat'], ['ll', 'Live load incl. impact']];
const TLEVELS = [['deck_top', 'Top of deck slab'], ['deck_bot', 'Bottom of deck slab'], ['girder_top', 'Top of steel girder'], ['girder_bot', 'Bottom of steel girder']];
/* load cases (v0.19, Viraj): unfactored, with the deflection of each case from the analysis */
function fCasesHtml(l) {
  const cs = l.cases || {}, df = l.defl || {};
  const hdr = `<tr><th class="nm">Load case</th>${FC.map((c) => `<th>${c} <span class="u">${FUNIT[c]}</span></th>`).join('')}<th>δ <span class="u">mm</span></th></tr>`;
  const rows = LCASES.map(([k, nm], i) => {
    const r = cs[k] || {name: nm};
    return `<tr data-row="case_${k}.0"><td class="nm"><input value="${esc(nm)}" readonly></td>${FC.map((c) => `<td><input class="num" inputmode="decimal" data-fc="case_${k}.0.${c}" data-ci="${i}" value="${fNum(r[c] || 0)}" placeholder="0"></td>`).join('')}
      <td><input class="num" inputmode="decimal" data-fx="defl.${k}" value="${fNum(df[k] || 0)}" placeholder="0"></td></tr>`;
  }).join('');
  return `<table class="tbl ftbl"><thead>${hdr}</thead><tbody>${rows}</tbody></table>`;
}
function fTempHtml(l) {
  const tr = l.temp_rise || {}, tf = l.temp_fall || {};
  return `<table class="tbl ftbl tmp"><thead><tr><th class="nm">Level</th><th>Rise <span class="u">MPa</span></th><th>Fall <span class="u">MPa</span></th></tr></thead><tbody>`
    + TLEVELS.map(([k, nm]) => `<tr><td class="nm"><input value="${esc(nm)}" readonly></td><td><input class="num" inputmode="decimal" data-fx="temp_rise.${k}" value="${fNum(tr[k] || 0)}" placeholder="0"></td><td><input class="num" inputmode="decimal" data-fx="temp_fall.${k}" value="${fNum(tf[k] || 0)}" placeholder="0"></td></tr>`).join('')
    + '</tbody></table>';
}
function fSet(path, val) {
  const f = FD(), l = f.locations[fLocIdx()], [t, i, c] = path.split('.');
  const row = t.startsWith('case_') ? l.cases[t.slice(5)] : t.startsWith('perm_') ? l[t] : l.combos[t][+i];
  if (c === 'name') row.name = val; else row[c] = val;
}
function fParseCell(s) {
  const t = String(s).trim().replace(/,(?=\d{3}\b)/g, '');
  if (t === '') return 0;
  const v = Number(t); return Number.isFinite(v) ? v : null;
}
function fPaste(e, el) {
  const txt = (e.clipboardData || window.clipboardData).getData('text');
  if (!txt || (!txt.includes('\t') && !txt.includes('\n'))) return;   // a single value: let the browser paste it
  e.preventDefault();
  const grid = txt.replace(/\r/g, '').replace(/\n+$/, '').split('\n').map((ln) => ln.includes('\t') ? ln.split('\t') : ln.trim().split(/\s{2,}|\s(?=[-+\d.])/));
  const [t, i0, c0] = el.dataset.fc.split('.');
  const cols = ['name', ...FC], j0 = cols.indexOf(c0);
  const l = FD().locations[fLocIdx()];
  let skipped = 0, added = 0;
  grid.forEach((cells, k) => {
    let row;
    if (t.startsWith('case_')) { const lk = LCASES[LCASES.findIndex(([x]) => x === t.slice(5)) + k]; if (!lk) return; row = l.cases[lk[0]]; }
    else if (t.startsWith('perm_')) { if (k > 0) return; row = l[t]; }
    else {
      const rows = l.combos[t], idx = +i0 + k;
      while (rows.length <= idx) { rows.push({name: `Comb ${rows.length + 1}`, N: 0, Vy: 0, Vz: 0, Mx: 0, My: 0, Mz: 0}); added++; }
      row = rows[idx];
    }
    cells.forEach((cell, m) => {
      const col = cols[j0 + m]; if (!col) return;
      if (col === 'name') { if (!(t.startsWith('perm_') || t.startsWith('case_'))) row.name = cell.trim(); return; }
      const v = fParseCell(cell); if (v === null) skipped++; else row[col] = v;
    });
  });
  page(); pushForces();
  toast(`Pasted ${grid.length} row${grid.length > 1 ? 's' : ''}${added ? `, added ${added}` : ''}${skipped ? `. ${skipped} cell${skipped > 1 ? 's were' : ' was'} not a number and left as before.` : '.'}`, skipped ? 'bad' : 'ok');
}
async function pushForces(now) {
  clearTimeout(tForces);
  const send = async () => {
    const r = await api('set_forces', {forces: FD()});
    if (r.errors.length) { S.errors.forces = r.errors; } else { delete S.errors.forces; await refresh(true); }
    if (!r.errors.length) S.st.forces_warnings = r.warnings;
    const b = $('#fBanner'); if (b) b.outerHTML = fWarn(r.warnings || []);
    nav(); renderChrome(); inspector();
  };
  if (now) return send();
  tForces = setTimeout(send, 300);
}
function bindForces() {
  const c = $('#content');
  c.querySelectorAll('[data-fx]').forEach((el) => el.addEventListener('input', () => {
    const v = fParseCell(el.value); el.classList.toggle('bad', v === null); if (v === null) return;
    const [a, k] = el.dataset.fx.split('.'), l = FD().locations[fLocIdx()];
    (l[a] = l[a] || {})[k] = v; pushForces();
  }));
  c.querySelectorAll('[data-fc]').forEach((el) => {
    el.addEventListener('paste', (e) => fPaste(e, el));
    el.addEventListener('input', () => {
      const name = el.dataset.fc.endsWith('.name');
      if (name) { fSet(el.dataset.fc, el.value); return pushForces(); }
      const v = fParseCell(el.value); el.classList.toggle('bad', v === null);
      if (v !== null) { fSet(el.dataset.fc, v); pushForces(); }
    });
    el.addEventListener('keydown', (e) => {   // Enter / arrows move like a spreadsheet
      const k = e.key; if (!['Enter', 'ArrowDown', 'ArrowUp'].includes(k)) return;
      const all = [...c.querySelectorAll('[data-fc]')], [t, i, col] = el.dataset.fc.split('.');
      const step = k === 'ArrowUp' ? -1 : 1, nxt = c.querySelector(`[data-fc="${t}.${+i + step}.${col}"]`);
      if (nxt) { e.preventDefault(); nxt.focus(); nxt.select(); } else if (k === 'Enter') { const j = all.indexOf(el); if (all[j + 1]) { e.preventDefault(); all[j + 1].focus(); } }
    });
  });
  c.querySelectorAll('[data-ff]').forEach((el) => el.addEventListener('input', () => {
    const [t, j] = el.dataset.ff.split('.'), v = Number(el.value);
    if (el.value !== '' && Number.isFinite(v)) { FD().factors[t][+j] = v; pushForces(); }
  }));
  c.querySelectorAll('[data-floc]').forEach((el) => el.addEventListener('change', async () => {
    const l = FD().locations[fLocIdx()];
    if (el.dataset.floc === 'flip_my') l.flip_my = el.checked; else if (el.dataset.floc === 'kind') l.kind = el.value; else l.section = el.value;
    await pushForces(true); page();
  }));
  c.querySelectorAll('[data-fadd]').forEach((el) => el.onclick = async () => {
    const cb = FD().locations[fLocIdx()].combos, rows = (cb[el.dataset.fadd] ||= []);
    rows.push({name: `Comb ${rows.length + 1}`, N: 0, Vy: 0, Vz: 0, Mx: 0, My: 0, Mz: 0});
    await pushForces(true); page();
    const last = $(`[data-fc="${el.dataset.fadd}.${rows.length - 1}.N"]`); if (last) last.focus();
  });
  c.querySelectorAll('[data-fsel]').forEach((el) => el.onclick = () => { S.floc = +el.dataset.fsel; page(); });
  c.querySelectorAll('[data-fdel]').forEach((el) => el.onclick = async () => {
    const [t, i] = el.dataset.fdel.split('.'); FD().locations[fLocIdx()].combos[t].splice(+i, 1);
    await pushForces(true); page();
  });
}
Object.assign(CMD, {
  async addLoc() {
    const name = await modal({title: 'Add a location', text: 'Where the forces are taken, for example Quarter span or Pier P2.', input: 'Quarter span'}); if (!name || !name.trim()) return;
    const f = FD(); if (f.locations.some((l) => l.name === name.trim())) return toast('That name is already used.', 'bad');
    const counts = {ULS: 8, Seismic: 3, Construction: 1, Rare: 4, Frequent: 4, Quasi: 1, Fatigue: 1}, z = {N: 0, Vy: 0, Vz: 0, Mx: 0, My: 0, Mz: 0};
    f.locations.push({name: name.trim(), section: Object.keys(S.st.project.sections).slice(-1)[0], flip_my: false,
      combos: Object.fromEntries(FTYPES.map((t) => [t, Array.from({length: counts[t]}, (_, k) => ({name: `Comb ${k + 1}`, ...z}))])),
      perm_steel: {name: 'Steel girder + wet concrete', ...z}, perm_long: {name: 'SIDL + wearing coat', ...z}});
    await pushForces(true); go('forces:' + (FD().locations.length - 1), 'forces');
  },
  async renameLoc() {
    const i = fLocIdx(); if (i < 0) return toast('Open a location first.', 'bad');
    const l = FD().locations[i], name = await modal({title: 'Rename location', input: l.name, ok: 'Rename'}); if (!name || !name.trim()) return;
    l.name = name.trim(); await pushForces(true); go('forces:' + i, 'forces');
  },
  async deleteLoc(at) {
    const i = at != null ? at : fLocIdx(); if (i < 0) return toast('Open a location first.', 'bad');
    if (FD().locations.length < 2) return toast('Keep at least one location.', 'bad');
    const l = FD().locations[i];
    if (!(await modal({title: `Delete location "${l.name}"?`, text: 'Its forces are removed from the project.', ok: 'Delete', danger: true}))) return;
    const open = fLocIdx();
    FD().locations.splice(i, 1);
    /* move off a deleted page BEFORE the save redraws the chrome (v0.16.1: deleting the open last location errored) */
    const target = S.page.startsWith('forces:') ? 'forces:' + Math.max(0, Math.min(open > i ? open - 1 : open, FD().locations.length - 1)) : S.page;
    S.page = target;
    await pushForces(true);
    go(target, target.startsWith('forces') ? 'forces' : undefined);
  },
  async fTemplate() {
    const path = await pickPath('xlsx', (S.st.project.info.structure || 'Design') + ' forces.xlsx'); if (!path) return;
    const r = await api('forces_template', {path});
    r.ok ? toast('Excel template written: ' + esc(r.path) + '. Fill it in and use Import.') : toast(esc(r.error), 'bad');
  },
  async fPlaceholder() {
    if (fFilledAll() && !(await modal({title: 'Replace the forces?', text: 'Every location is replaced by the PP83-PP84 Excel forces (End span, Splice I, Splice II, Mid span).', ok: 'Replace', danger: true}))) return;
    await api('fill_placeholder_forces'); S.fd = null; await refresh(); S.floc = 0; go('forces', 'forces');
    toast('PP83-PP84 Excel forces filled in as placeholders.');
  },
  async fImport() {
    const path = await pickPath('xlsx_open'); if (!path) return;
    const r = await busy('Reading the workbook…', () => api('forces_import', {path}));
    if (!r.ok) return toast(esc(r.error), 'bad');
    S.fd = null; await refresh(); go(S.page.startsWith('forces') ? S.page : 'forces', 'forces');
    toast(`Imported forces for ${S.st.project.forces.locations.length} locations.` + (r.warnings.length ? ' Check the sign warning.' : ''));
  },
});

/* ---------------- right inspector ---------------- */
const INSP = [
  ['Code checks', ['not_designed', 'concrete_min', 'Ecm_aggregate', 'm_short_code', 'm_long_code', 'construction_method', 'lo_continuous']],
  ['Layout', ['deck_width_check', 'clear_carriageway', 't_at_flange']],
  ['Effective width', ['b_eff_inner_irc22', 'b_eff_outer_irc22', 'b_eff_inner', 'b_eff_outer']],
  ['Deck over girder', ['area_inner', 'area_outer', 't_avg_inner', 't_avg_outer', 'w_eq_inner_long', 'w_eq_inner_short', 'w_eq_outer_long', 'w_eq_outer_short']],
  ['Materials', ['fck', 'fctm', 'Ecm_table', 'Es_Ecm', 'fu', 'fy1', 'fy2', 'fy3', 'f_wd']],
];
function inspector() {
  const st = S.st, der = Object.fromEntries(st.derived.map((r) => [r.key, r]));
  let h = '';
  if (S.page.startsWith('chk:') && !['chk:inputs', 'chk:summary', 'chk:basis'].includes(S.page)) {
    h = designPanel(panelMod());
  } else if (S.page.startsWith('chk:') && S.page !== 'chk:inputs') {
    const ck = st.results && st.results.checks;
    h = `<div class="ptitle">Governing checks</div><div class="insp">` + (ck ? ck.locations.map((l) => {
      const rows = ck.summary.filter((x) => x.location === l);
      const w = rows.reduce((a, x) => (x.verdict === 'NOT OK' && (!a || a.verdict !== 'NOT OK')) || (!a || ((x.utilisation || 0) > (a.utilisation || 0) && a.verdict !== 'NOT OK')) ? x : a, null);
      return `<div class="dvhead">${esc(l)}</div>` + (w ? `<div class="dv" data-go="chk:${w.module}" data-loc="${esc(l)}" style="cursor:pointer"><span class="t">${esc(w.title)}<span class="c">${esc(w.clause)}</span></span>${vpill(w.verdict, w.utilisation)}</div>` : '<div class="dv mut">No checks</div>');
    }).join('') : '<div class="mut">Press Run to see results.</div>') + `<div class="cap2" style="padding:8px 4px">Check inputs, forces and sections feed every module. Change any of them and press Run again.</div></div>`;
  } else if (S.page === 'forces') {
    h = `<div class="ptitle">Convention</div><div class="insp">${[['x', 'along the girder'], ['y', 'across the deck'], ['z', 'up'], ['N', 'tension +'], ['My', 'sagging +'], ['Units', 'kN, kNm per girder']]
      .map(([k, v]) => `<div class="dv"><span class="t">${k}</span><span class="v">${v}</span></div>`).join('')}</div>`
      ;
  } else if (S.page.startsWith('forces')) {
    const f = FD(), li = fLocIdx(), locs = li >= 0 ? [f.locations[li]] : f.locations;
    h = `<div class="ptitle">My by stage</div><div class="insp">` + locs.map((l) => {
      const sg = l.flip_my ? -1 : 1, rows = (l.combos.ULS || []).filter((r) => r.My !== 0);
      if (!rows.length) return `<div class="dvhead">${esc(l.name)}</div><div class="dv mut">No ULS rows yet</div>`;
      const g = rows.reduce((a, r) => Math.abs(r.My) > Math.abs(a.My) ? r : a), [g1, g2] = f.factors.ULS;
      const st = g1 * sg * l.perm_steel.My, lt = g2 * sg * l.perm_long.My, tot = sg * g.My;
      return `<div class="dvhead">${esc(l.name)} · ULS ${esc(g.name)}</div>` + [['Steel section', `${g1} × ${f0(sg * l.perm_steel.My)}`, st], ['Long-term composite', `${g2} × ${f0(sg * l.perm_long.My)}`, lt], ['Short-term composite', 'remainder', tot - st - lt], ['Total My', 'governing ULS row', tot]]
        .map(([k, c, v]) => `<div class="dv"><span class="t">${k}<span class="c">${c}</span></span><span class="v">${f0(v)} <span class="mut">kNm</span></span></div>`).join('');
    }).join('') + `<div class="cap2" style="padding:8px 4px">Stresses from each part act on its own section and are added (IRC:22-2015 cl. 603.1, 604.3).</div></div>`;
  } else if (S.page.startsWith('sec:') || S.page === 'results') {
    const dk = st.deck;
    h = `<div class="ptitle">Deck used</div><div class="insp">${[['Girder', st.project.girder], ['Effective width', f0(dk.b_eff) + ' mm'], ['Slab', f0(dk.t) + ' mm'], ['Haunch', f0(dk.haunch) + ' mm'], ['Concrete', `M${dk.fck} · Ecm ${f0(dk.Ecm)}`], ['Modular ratios', `${st.project.design.m_short} / ${st.project.design.m_long}`]]
      .map(([k, v]) => `<div class="dv"><span class="t">${k}</span><span class="v">${esc(v)}</span></div>`).join('')}<button class="tbtn" style="margin-top:8px" data-go="dd:deck">Change in Design data</button></div>`;
    h += `<div class="ptitle">Sections</div><div class="insp">${Object.entries(st.previews).map(([n, pv]) => `<div class="dv" data-go="sec:${esc(n)}" style="cursor:pointer"><span class="t">${esc(n)}<span class="c">${f0(pv.depth)} deep · ${pv.mass ? pv.mass.toFixed(0) : '–'} kg/m</span></span><span class="pill grey">${pv.class || '–'}</span></div>`).join('')}</div>`;
  } else if (st.derived.length) {
    h = `<div class="ptitle">Live values</div><div class="insp">` + INSP.map(([t, keys]) => `<div class="dvhead">${t}</div>` + keys.filter((k) => der[k]).map((k) => {
      const r = der[k], v = r.verdict === 'WARNING' || (r.limit != null && r.verdict !== 'INFO') ? `<span class="pill ${r.verdict === 'OK' ? 'ok' : r.verdict === 'WARNING' ? 'warn' : 'bad'}">${r.verdict}</span>`
        : r.unit ? `${fnum(r.result)} <span class="mut">${esc(u(r.unit))}</span>` : `<span class="pill grey">info</span>`;
      return `<div class="dv" title="${esc(r.formula)}${r.note ? ' — ' + esc(r.note) : ''}"><span class="t">${esc(r.title)}<span class="c">${esc(r.clause)}</span></span><span class="v">${v}</span></div>`;
    }).join('')).join('') + '</div>';
  } else h = `<div class="ptitle">Live values</div><div class="insp mut">Fix the highlighted input to see the derived values.</div>`;
  $('#right').innerHTML = h;
  if (S._rightPage !== S.page) { $('#right').scrollTop = 0; S._rightPage = S.page; }   // new page: start at the top (v0.11.1)
  $('#main').classList.toggle('wide', S.page.startsWith('chk:') && !['chk:inputs', 'chk:summary', 'chk:basis'].includes(S.page));
  requestAnimationFrame(cwFit);   /* the right panel width changes from page to page (device QA v0.18.3) */
  bindRight();
}

/* ---------------- chrome ---------------- */
function renderChrome() {
  const st = S.st;
  $('#ver').textContent = 'v' + S.meta.version;
  $('#fileName').innerHTML = esc(st.path ? st.path.split(/[\\/]/).pop() : 'Untitled project') + (st.dirty ? '<span id="dirtyDot" title="Unsaved changes"></span>' : '');
  document.title = (st.path ? st.path.split(/[\\/]/).pop() : 'Untitled') + ' – Steel Composite Designer';
  $('#stFile').textContent = st.path || 'Not saved yet';
  $('#stMods').textContent = S.meta.modules.filter((m) => m.ready).map((m) => `${m.name} v${m.version} (${m.status})`).join(' · ');
  ribbon(); nav();
}
const ULS_MODS = ['uls_flexure', 'uls_shear'];   // one ULS Design Check page (Viraj 2026-12-21: "keep one single tab")
function go(pageKey, tab) {
  if (ULS_MODS.some((k) => pageKey === 'chk:' + k)) pageKey = 'chk:uls';
  S.page = pageKey;
  if (tab) S.tab = tab;
  else S.tab = pageKey.startsWith('dd:') ? 'dd' : pageKey.startsWith('sec:') || pageKey === 'secprops' ? 'sec' : pageKey.startsWith('forces') ? 'forces' : pageKey.startsWith('chk:') ? 'checks' : pageKey === 'results' ? 'results' : pageKey === 'report' ? 'report' : 'home';
  renderChrome(); page();
}

/* ---------------- live editing ---------------- */
let tDesign = null, tSection = null;
function collectDesign() {
  const d = {...S.st.project.design};
  const spec = Object.fromEntries(S.meta.groups.flatMap((g) => g.fields).map((f) => [f.name, f]));
  document.querySelectorAll('[data-f]').forEach((el) => {
    const f = spec[el.dataset.f];
    if (f.factor == null) d[f.name] = el.value;
    else d[f.name] = el.value === '' ? NaN : Number(el.value) * f.factor;
    if (Number.isFinite(d[f.name]) && (f.name === 'n_girders' || f.name === 'n_cb')) d[f.name] = Math.round(d[f.name]);
  });
  return d;
}
async function pushDesign(girder) {
  const d = collectDesign();
  for (const k in d) if (typeof d[k] === 'number' && !Number.isFinite(d[k])) { S.errors.design = ['Fill in every value.']; $('#ddBanner').innerHTML = banner(S.errors.design); return; }
  const r = await api('set_design', {design: d, girder: girder || S.st.project.girder});
  if (r.errors.length) { S.errors.design = r.errors; if ($('#ddBanner')) $('#ddBanner').innerHTML = banner(r.errors); status('Check the design data'); nav(); return; }
  delete S.errors.design;
  await refresh();
  if (typeof LYPAGES !== 'undefined' && LYPAGES[S.page]) { S.ly = null; remount3dSoon(); }
  if ($('#ddBanner')) $('#ddBanner').innerHTML = '';
  if ($('#ddSketch')) $('#ddSketch').innerHTML = sketchesFor(S.page);
  status(''); inspector(); renderChrome();
}
function collectSection(name) {
  const g = JSON.parse(JSON.stringify(S.st.project.sections[name]));
  document.querySelectorAll('[data-pl]').forEach((el) => { const [side, i, k] = el.dataset.pl.split('.'); g[side][+i][k] = el.value === '' ? NaN : Number(el.value); });
  document.querySelectorAll('[data-web]').forEach((el) => { g[el.dataset.web] = el.dataset.web === 'grade' ? el.value : (el.value === '' ? NaN : Number(el.value)); });
  return g;
}
async function pushSection(name, g) {
  g = g || collectSection(name);
  const bad = [g.web_d, g.web_t, ...g.top.flatMap((p) => [p.b, p.t]), ...g.bottom.flatMap((p) => [p.b, p.t])].some((v) => !Number.isFinite(v));
  if (bad) { S.errors['sec:' + name] = ['Fill in every plate size.']; $('#secBanner').innerHTML = banner(S.errors['sec:' + name]); return; }
  const r = await api('set_section', {name, girder: g});
  if (r.errors.length) { S.errors['sec:' + name] = r.errors; $('#secBanner').innerHTML = banner(r.errors); nav(); return; }
  delete S.errors['sec:' + name];
  await refresh();
  $('#secBanner').innerHTML = '';
  $('#secSketch').innerHTML = SK.girder(S.st.project.sections[name], {deck: S.st.deck, width: 460, height: 460});
  $('#kpis').innerHTML = kpis(name);
  if ($('#secXl')) $('#secXl').innerHTML = secXl(name);
  inspector(); renderChrome();
}

function bindPage() {
  const c = $('#content');
  c.querySelectorAll('[data-v3]').forEach((el) => el.onclick = () => { if (!window.SCD3D) return; v3Assembled = el.dataset.v3 === 'assembled'; el.dataset.v3 === 'play' ? window.SCD3D.play() : window.SCD3D.assembled(); });
  c.querySelectorAll('[data-v3v]').forEach((el) => el.onclick = () => window.SCD3D && window.SCD3D.setView(el.dataset.v3v));
  mount3d();
  if (typeof LYPAGES !== 'undefined' && LYPAGES[S.page]) bindLayout();
  if (S.page.startsWith('forces')) bindForces();
  c.querySelectorAll('[data-ck]').forEach((el) => el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => {
    clearTimeout(tChecks); tChecks = setTimeout(pushChecks, 300);
    const sk = $('#compSketch'); if (sk && S.page.startsWith('chk:')) sk.innerHTML = compSketch(S.page.slice(4));
  }));
  c.querySelectorAll('[data-chkloc]').forEach((el) => el.onclick = () => { S.chkLoc = el.dataset.chkloc; page(); });
  c.querySelectorAll('[data-loc]').forEach((el) => el.addEventListener('click', () => { S.chkLoc = el.dataset.loc; }, true));
  c.querySelectorAll('[data-f]').forEach((el) => el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => {
    if (el.dataset.f === 'concrete_grade') {   // a new grade brings its table Ecm
      const tbl = {M15: 27, M20: 29, M25: 30, M30: 31, M35: 32, M40: 33, M45: 34, M50: 35, M55: 36, M60: 37, M65: 38, M70: 38, M75: 39, M80: 40, M85: 40, M90: 41};
      const e = c.querySelector('[data-f="Ecm"]'); if (e) e.value = tbl[el.value] * 1000;
    }
    clearTimeout(tDesign); tDesign = setTimeout(() => pushDesign(), 280);
  }));
  c.querySelectorAll('[data-info]').forEach((el) => el.addEventListener('change', async () => {
    const info = {...S.st.project.info}; c.querySelectorAll('[data-info]').forEach((x) => info[x.dataset.info] = x.value.trim());
    await api('set_info', {info}); await refresh(); renderChrome();
  }));
  const name = S.page.startsWith('sec:') ? S.page.slice(4) : null;
  if (name) {
    c.querySelectorAll('[data-pl],[data-web]').forEach((el) => el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => { clearTimeout(tSection); tSection = setTimeout(() => pushSection(name), 280); }));
    c.querySelectorAll('[data-addpl]').forEach((el) => el.onclick = async () => { const g = collectSection(name), side = el.dataset.addpl, last = g[side][g[side].length - 1]; g[side].push({b: last.b, t: last.t}); await pushSection(name, g); page(); });
    c.querySelectorAll('[data-delpl]').forEach((el) => el.onclick = async () => { const g = collectSection(name), [side, i] = el.dataset.delpl.split('.'); g[side].splice(+i, 1); await pushSection(name, g); page(); });
    c.querySelectorAll('[data-ftype]').forEach((el) => el.onclick = async () => { const g = collectSection(name); g.flange_type = el.dataset.ftype; await pushSection(name, g); page(); });
  }
}

/* ---------------- global clicks and keys ---------------- */
document.addEventListener('click', async (e) => {
  const t = e.target.closest('[data-tab],[data-cmd],[data-go],[data-open],[data-res]');
  if (!t || t.disabled) return;
  try {
    if (t.dataset.tab) {
      const k = t.dataset.tab; S.tab = k;
      const target = {home: 'welcome', dd: PAGES[S.page] ? S.page : 'dd:geometry', sec: S.page.startsWith('sec:') || S.page === 'secprops' ? S.page : 'secprops', forces: S.page.startsWith('forces') ? S.page : (FD().locations.length ? 'forces:0' : 'forces'), checks: S.page.startsWith('chk:') ? S.page : 'chk:summary', results: 'results', report: 'report'}[k];
      if (target) go(target, k); else { renderChrome(); }
      return;
    }
    if (t.dataset.go) return go(t.dataset.go);
    if (t.dataset.open) return CMD.open(t.dataset.open);
    if (t.dataset.res) { S.resSec = t.dataset.res; return page(), ribbon(); }
    const c = t.dataset.cmd;
    if (c.startsWith('go:')) return go(c.slice(3));
    if (c.startsWith('girder:')) { await pushDesign(c.slice(7)); return go(S.page.startsWith('dd:') ? S.page : 'dd:geometry'); }
    if (c.startsWith('res:')) { S.resSec = c.slice(4); return go(S.page === 'secprops' ? 'secprops' : 'results'); }
    if (c.startsWith('view:')) { S.resView = c.slice(5); return go(S.page === 'secprops' ? 'secprops' : 'results'); }
    if (c.startsWith('stage:')) { S.resStage = +c.slice(6); return go(S.page === 'secprops' ? 'secprops' : 'results'); }
    if (c.startsWith('delsec:')) return CMD.deleteSection(c.slice(7));
    if (c.startsWith('delloc:')) return CMD.deleteLoc(+c.slice(7));
    if (c === 'dupSection') return CMD.addSection(curSection());
    if (c === 'addSection') return CMD.addSection(null);
    if (CMD[c]) return CMD[c]();
  } catch (err) { toast(esc(err.message), 'bad'); }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'F5') { e.preventDefault(); CMD.run(); }
  else if (e.ctrlKey && e.key.toLowerCase() === 's') { e.preventDefault(); e.shiftKey ? CMD.saveas() : CMD.save(); }
  else if (e.ctrlKey && e.key.toLowerCase() === 'o') { e.preventDefault(); CMD.open(); }
  else if (e.ctrlKey && e.key.toLowerCase() === 'n') { e.preventDefault(); CMD.new(); }
  else if (e.ctrlKey && e.key.toLowerCase() === 'p') { e.preventDefault(); CMD.pdf(); }
});

(async function init() {
  try {
    S.meta = await api('meta');
    await refresh();
    go('welcome', 'home');
  } catch (e) {
    document.body.innerHTML = `<div class="empty" style="grid-row:1/-1"><h2>Steel Composite Designer could not start</h2><p>${esc(e.message)}</p></div>`;
  }
})();


/* ---------------- right-hand design panel on each check page (v0.11) ---------------- */
const GIRDER_MODS = ['uls_flexure', 'uls_shear', 'sls', 'fatigue', 'shear_studs', 'stiffeners', 'welds', 'tension_flange'];
function locSection(loc) {
  const f = S.st.project.forces, L = f && f.locations.find((l) => l.name === loc);
  return L ? L.section : null;
}
/* the module behind the right panel; the combined ULS page shows flexure there, so Apply must send that name (v0.22.0) */
const panelMod = () => S.page === 'chk:uls' ? 'uls_flexure' : S.page.slice(4);
function designPanel(mk) {
  const ck = S.st.results && S.st.results.checks;
  if (!S.chkLoc) { const f = S.st.project.forces; S.chkLoc = f && f.locations[0] ? f.locations[0].name : ''; }
  const loc = S.chkLoc;
  let pin = '', h = `<div class="ptitle">Design · ${esc(loc || '')}</div><div class="insp dpanel">`;
  // the girder section used here, editable; pinned at the top while the rest scrolls (Viraj v0.17)
  const sn = locSection(loc);
  if (GIRDER_MODS.includes(mk) && sn && S.st.project.sections[sn]) {
    const g = S.st.project.sections[sn];
    const usedAt = (S.st.project.forces.locations || []).filter((l) => l.section === sn).map((l) => l.name);
    const pl = (side) => g[side].map((p, i) => `<div class="rrow"><span>${side === 'top' ? 'Top' : 'Bottom'} flange${g[side].length > 1 ? ' ' + (i + 1) : ''}</span><input type="number" step="any" data-rpl="${side}.${i}.b" value="${p.b}"><span>×</span><input type="number" step="any" data-rpl="${side}.${i}.t" value="${p.t}"></div>`).join('');
    pin = `<div class="rpin"><div class="dvhead">Girder section “${esc(sn)}” <span class="mut">(also used at ${usedAt.filter((x) => x !== loc).map(esc).join(', ') || 'no other location'})</span></div>
      <div id="rsecSk" class="rsk">${SK.girder(g, {deck: S.st.deck, width: 340, height: 200})}</div>
      <div class="redit"><div class="rhd"><span></span><span>width b</span><span></span><span>thick t</span></div>${pl('top')}
      <div class="rrow"><span>Web</span><input type="number" step="any" data-rweb="web_d" value="${g.web_d}"><span>×</span><input type="number" step="any" data-rweb="web_t" value="${g.web_t}"></div>${pl('bottom')}</div>
      <div id="rsecMsg" class="cap2"></div></div>`;
  }
  // status of this module at this location
  const rows = ck ? (ck.results[mk] || {})[loc] || [] : [];
  const judged = rows.filter((r) => r.limit != null || r.verdict === 'NOT OK' || r.verdict === 'WARNING');
  if (ck) {
    const worst = judged.reduce((a, r) => (!a || (r.verdict === 'NOT OK' && a.verdict !== 'NOT OK') || ((r.utilisation || 0) > (a.utilisation || 0) && a.verdict !== 'NOT OK')) ? r : a, null);
    h += `<div class="dstat ${worst && worst.verdict === 'NOT OK' ? 'bad' : worst && worst.verdict === 'WARNING' ? 'warn' : 'ok'}">${worst ? `${worst.verdict === 'NOT OK' ? 'Fails' : worst.verdict === 'WARNING' ? 'Warning' : 'Passes'} · worst ratio ${worst.utilisation != null ? worst.utilisation.toFixed(2) : '–'}<span>${esc(worst.title)}</span>` : 'No ratios at this location'}</div>`;
    // why it fails and what would make it pass (v0.12)
    const bad = rows.filter((r) => r.verdict === 'NOT OK');
    if (bad.length) {
      h += `<div class="why"><div class="wh">Why it fails</div>` + bad.map((r) => `<p><b>${r.titleh || esc(r.title)}.</b> ${esc(r.why || '')}</p>`).join('') + '</div>';
      const opts = ((ck.whatif || {})[mk] || {})[loc] || [];
      const anyPass = opts.some((o) => o.passes);
      h += `<div class="fix"><div class="wh">${opts.length && !anyPass ? 'Single changes tried: none passes on its own' : 'What would make it pass'}${opts.filter((o) => o.other_change <= 0).length > 1 ? `<button class="tbtn" data-applyall="${esc(opts.filter((o) => o.other_change <= 0).map((o) => o.id).join(','))}" title="Apply the changes listed below at once (the larger step where two change the same input; none that makes another check fail), then run again">Apply all</button>` : ''}</div>`
        + (opts.length && !anyPass ? '<div class="mut">Each change below helps but is not enough alone; combine them (for example a wider and thicker top flange with closer bracing) or prop the girder during the pour.</div>' : '')
        + (opts.length ? opts.map((o) => `<div class="fo">
        <span class="t">${esc(o.label)}<span class="c">${o.check_ratio != null ? `this check ${o.check_ratio.toFixed(2)}, ` : ''}module worst ${o.ratio.toFixed(2)}${o.other_change > 0 ? ` · <b class="bad">${o.other_change} new failure${o.other_change > 1 ? 's' : ''} elsewhere</b>` : o.other_change < 0 ? ` · also fixes ${-o.other_change} failure${o.other_change < -1 ? 's' : ''} elsewhere` : ''}</span></span>
        <span class="pill ${o.passes ? 'ok' : 'bad'}">${(o.check_ratio != null ? o.check_ratio : o.ratio).toFixed(2)}</span><button class="tbtn" data-apply="${esc(o.id)}">Apply</button></div>`).join('')
        + '<div class="cap2">Each option is tried on its own on a copy of the project. Apply changes the input and runs again; undo by typing the old value.</div>'
        : '<div class="mut">No single change from the list fixes this; adjust the inputs below.</div>') + '</div>';
    }
    h += judged.map((r) => `<div class="dv"><span class="t">${r.titleh || esc(r.title)}</span>${r.verdict === 'NOT OK' && r.utilisation ? `<span class="pill bad">${r.utilisation.toFixed(2)}</span>` : vpill(r.verdict, r.utilisation)}</div>`).join('');
    const other = ck.summary.filter((x) => x.verdict === 'NOT OK' && !(x.module === mk && x.location === loc));
    if (other.length) {      // a change here can make another check fail: say so (v0.11.1)
      const nm = (k) => { const m = S.meta.modules.find((y) => y.key === k); return m ? `${m.number} ${m.name}` : k; };
      h += `<div class="elsewhere"><b>Elsewhere ${other.length} check${other.length > 1 ? 's fail' : ' fails'}:</b> ` + other.map((x) => `<a data-go="chk:${x.module}" data-loc="${esc(x.location)}">${esc(nm(x.module))} at ${esc(x.location)} (${(x.utilisation || 0).toFixed(2)})</a>`).join(', ') + '</div>';
    }
  } else h += '<div class="mut" style="padding:6px 2px">Press Run to see the ratios.</div>';
  // the component inputs (levers) with sketch
  h += compInputs(mk);
  if (pin) h = h.replace('<div class="insp dpanel">', '<div class="insp dpanel">' + pin);
  h += `<button class="tbtn run wide" data-cmd="run">▶&nbsp; Run and recheck</button></div>`;
  return h;
}
let tRSec = null;
async function pushRightSection() {
  const sn = locSection(S.chkLoc); if (!sn) return;
  const g = JSON.parse(JSON.stringify(S.st.project.sections[sn]));
  document.querySelectorAll('#right [data-rpl]').forEach((el) => { const [side, i, k] = el.dataset.rpl.split('.'); g[side][+i][k] = Number(el.value); });
  document.querySelectorAll('#right [data-rweb]').forEach((el) => { g[el.dataset.rweb] = Number(el.value); });
  const bad = [g.web_d, g.web_t, ...g.top.flatMap((p) => [p.b, p.t]), ...g.bottom.flatMap((p) => [p.b, p.t])].some((v) => !Number.isFinite(v) || v <= 0);
  if (bad) { $('#rsecMsg').innerHTML = '<span class="bad">Fill in every size.</span>'; return; }
  const r = await api('set_section', {name: sn, girder: g});
  if (r.errors.length) { $('#rsecMsg').innerHTML = `<span class="bad">${esc(r.errors[0])}</span>`; return; }
  S.st.project.sections[sn] = g;
  $('#rsecSk').innerHTML = SK.girder(g, {deck: S.st.deck, width: 340, height: 200});
  markStale();
  $('#rsecMsg').innerHTML = `Section “${esc(sn)}” changed: ${r.preview && r.preview.class ? 'class ' + esc(r.preview.class) + ', ' : ''}press Run to recheck.`;
  renderChrome();
}
function bindRight() {
  const c = $('#right');
  c.querySelectorAll('[data-apply]').forEach((el) => el.onclick = async () => {
    const mk = panelMod(), r = await api('apply_option', {module: mk, location: S.chkLoc, option: el.dataset.apply});
    if (r.errors && r.errors.length) { toast(esc(r.errors[0]), 'bad'); return; }
    await refresh(); page(); await CMD.run();
  });
  c.querySelectorAll('[data-applyall]').forEach((el) => el.onclick = async () => {
    const r = await api('apply_all_options', {module: panelMod(), location: S.chkLoc, ids: el.dataset.applyall.split(',')});
    if (r.errors && r.errors.length) { toast(esc(r.errors[0]), 'bad'); return; }
    toast(`${r.applied.length} changes applied. Running again…`);
    await refresh(); page(); await CMD.run();
  });
  c.querySelectorAll('[data-loc]').forEach((el) => el.addEventListener('click', () => { S.chkLoc = el.dataset.loc; }, true));
  c.querySelectorAll('[data-ck]').forEach((el) => el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => {
    clearTimeout(tChecks); tChecks = setTimeout(pushChecks, 300);
    const sk = $('#compSketch'); if (sk && S.page.startsWith('chk:')) sk.innerHTML = compSketch(S.page.slice(4));
    if (document.getElementById('v3d')) remount3dSoon();
  }));
  c.querySelectorAll('[data-rpl],[data-rweb]').forEach((el) => el.addEventListener('input', () => { clearTimeout(tRSec); tRSec = setTimeout(pushRightSection, 350); }));
}
