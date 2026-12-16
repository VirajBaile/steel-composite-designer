/* Module 1 · Bridge layout pages (v0.13): spans and supports, girders and splices, bracing and stoppers,
   stiffeners, and the whole-bridge 3D model. Loaded after app.js and uses its helpers (S, api, esc, icon, ...). */
'use strict';

const LYPAGES = {
  'dd:bridge': {title: 'Bridge in 3D', sub: 'The whole structure from the layout inputs, and every component to be designed', icon: 'geometry'},
  'dd:spans': {title: 'Spans and supports', sub: 'Span type, spans, alignment and bearings', icon: 'geometry'},
  'dd:girders': {title: 'Girders, splices and zones', sub: 'Girder layout, field splices and where each section is used', icon: 'section'},
  'dd:bracing': {title: 'Diaphragms, bracing and stoppers', sub: 'End diaphragms, intermediate cross frames and seismic stoppers', icon: 'check'},
  'dd:stiff': {title: 'Stiffeners', sub: 'Bearing, intermediate vertical and longitudinal web stiffeners', icon: 'flange'},
};
const LY_OPTS = {
  span_type: [['simple', 'Simply supported'], ['continuous', 'Continuous']],
  alignment: [['straight', 'Straight'], ['curved', 'Curved in plan']],
  bearings_under: [['girders', 'Under each girder'], ['diaphragm', 'Under the end diaphragm']],
  end_diaphragm: [['plate', 'Solid plate girder / I beam'], ['frame', 'Cross frame']],
  long_stiff_type: [['flat', 'Flat'], ['angle', 'Angle'], ['tee', 'Tee']],
};
// name, label, unit shown, factor (stored = shown x factor), decimals, help
const LY_FIELDS = {
  span_type: ['Span type', null, null, null, 'Simply supported: one span between expansion joints. Continuous: two or more spans over interior supports (hogging design comes later).'],
  alignment: ['Alignment', null, null, null, 'Curved girders are laid out on an arc of the radius below (girder G1). The design still uses the sections and forces you enter.'],
  radius: ['Plan radius of G1', 'm', 1000, 3, 'Only for a curved alignment. Girders further from the centre of the curve are longer.'],
  bearings_under: ['Bearings are placed', null, null, null, 'Under each girder (as PP83-PP84, 600 × 600 bearing plates) or under the end diaphragm.'],
  n_bearings: ['Bearings on each support line', '', 1, 0, 'Under each girder this is normally the number of girders.'],
  end_diaphragm: ['End diaphragm type', null, null, null, 'Plate girder: designed in Module 13 (End cross girder). Cross frame: designed as a frame in Module 14.'],
  bstiff_pairs: ['Bearing stiffener pairs at each bearing', '', 1, 0, 'Drawing 02: one pair 287.5 × 20. The Excel note checked 2 pairs 250 × 25. Sizes are on Check inputs (Module 9).'],
  vstiff_spacing: ['Intermediate vertical stiffener spacing', 'mm', 1, 0, 'Drawing 02: 170 × 16 at 2 500 typ. This spacing c enters the shear buckling check (IRC:24 cl. 509.4.2.2). 0 = no intermediate stiffeners.'],
  n_long_stiff: ['Number of longitudinal web stiffeners', '', 1, 0, 'Per girder, on one side of the web. 0 = none (as PP83-PP84). Their design is planned (not in the checks yet).'],
  long_stiff_type: ['Longitudinal stiffener type', null, null, null, 'Flat plate, angle or tee.'],
  long_stiff_b: ['Longitudinal stiffener outstand', 'mm', 1, 0, ''],
  long_stiff_t: ['Longitudinal stiffener thickness', 'mm', 1, 0, ''],
  long_stiff_pos: ['Position from the top of the web', '× d', 1, 3, 'Fraction of the web depth d. 0.2 d is the usual place for one stiffener in a sagging girder.'],
};
const LYD = () => S.ly || (S.ly = JSON.parse(JSON.stringify(S.st.project.layout)));
const m3 = (v) => Number((v / 1000).toFixed(3));

function lyField(name) {
  const [label, unit, factor, dec, help] = LY_FIELDS[name], v = LYD()[name];
  const h = help ? `<span class="fh">${esc(help)}</span>` : '';
  if (factor == null) return `<div class="field hf"><label>${esc(label)}${h}</label><div class="inp"><select data-ly="${name}">${LY_OPTS[name].map(([k, t]) => `<option value="${k}"${k === v ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></div></div>`;
  return `<div class="field hf"><label>${esc(label)}${h}</label><div class="inp"><input type="number" step="any" data-ly="${name}" data-fac="${factor}" value="${Number((v / factor).toFixed(dec))}"><span class="u">${esc(unit)}</span></div></div>`;
}
/* a list of distances in m, one row each, with add / remove */
function lyList(name, rowLabel, help) {
  const xs = LYD()[name];
  return `<div class="lylist">${help ? `<div class="fh" style="margin:0 0 8px">${esc(help)}</div>` : ''}`
    + xs.map((x, i) => `<div class="plate"><span class="tag">${esc(rowLabel)} ${i + 1}</span><div class="inp"><input type="number" step="any" data-lyl="${name}.${i}" value="${m3(x)}"><span class="u">m</span></div>
      ${xs.length > (name === 'spans' ? 1 : 0) ? `<button class="iconbtn" data-lydel="${name}.${i}" title="Remove">${icon('delete', 16)}</button>` : ''}</div>`).join('')
    + `<button class="addplate" data-lyadd="${name}">+ Add ${esc(rowLabel.toLowerCase())}</button></div>`;
}
function designField(name) {
  const fl = S.meta.groups.flatMap((g) => g.fields).find((f) => f.name === name);
  return fl ? fieldHtml(fl, S.st.project.design) : '';
}
function lyBanner() {
  const b = S.st.bridge, errs = S.errors.layout || b.errors;
  return errs && errs.length ? banner(errs) : '';
}
function lyCard3d(big) {
  return `<div class="card v3card" id="v3card"><h2>${icon('geometry', 18)} Whole bridge <span class="hint">for understanding the structure and listing what is to be designed; the design runs on the sections you define</span></h2>
    <div class="v3bar"><button class="tbtn" data-v3="play">▶ Play erection</button><button class="tbtn" data-v3="assembled">Show assembled</button><span class="grow"></span>
      <button class="tbtn" data-v3v="iso">3D</button><button class="tbtn" data-v3v="side">Elevation</button><button class="tbtn" data-v3v="top">Plan</button><button class="tbtn" data-v3v="under">Underside</button><button class="tbtn" data-v3v="close">Support</button><button class="tbtn" data-v3v="stop">Stoppers</button><button class="tbtn" data-v3v="studs">Studs</button></div>
    <div class="lylayers">${[['girders', 'Girders'], ['studs', 'Shear studs'], ['splices', 'Splice plates'], ['bolts', 'Bolts'], ['frames', 'Cross frames'], ['diaphragms', 'End diaphragms'], ['stiffeners', 'Stiffeners'], ['bearings', 'Bearings'], ['lstop', 'Longitudinal stoppers'], ['tstop', 'Transverse stoppers'], ['pedestals', 'Pedestals'], ['piers', 'Pier caps'], ['deck', 'Deck slab'], ['labels', 'Labels']]
      .map(([k, t]) => `<label class="chk"><input type="checkbox" data-layer="${k}"${(S.lyHidden || {deck: true, piers: true})[k] ? '' : ' checked'}> ${t}</label>`).join('')}</div>
    <div class="v3wrap"><div id="v3d" class="v3d" style="height:${big ? 560 : 400}px"><div class="mut" style="padding:20px">Loading the 3D view…</div></div><div id="v3legend" class="v3legend"></div></div><div id="v3info" class="cap2"></div></div>`;
}
function lyComponents() {
  const b = S.st.bridge;
  if (!b.components.length) return '<div class="mut">Fix the layout inputs to see the components.</div>';
  return `<table class="tbl lycomp"><thead><tr><th>Component</th><th>Number</th><th>Designed in</th><th>Notes</th></tr></thead><tbody>`
    + b.components.map((c) => `<tr><td>${esc(c.name)}</td><td>${c.count == null ? '–' : f0(c.count)}</td><td>${esc(c.module)}</td><td class="mut">${esc(c.note)}</td></tr>`).join('') + '</tbody></table>';
}
function lyDiffs() {
  const d = S.st.bridge.diffs;
  if (!d.length) return '';
  return `<div class="banner" style="margin:0 0 12px">${icon('warn', 18)}<div><b>Check inputs differ from this layout</b>`
    + d.map((x) => `${esc(x.label)}: Check inputs ${f0(x.checks)}, layout ${f0(x.layout)}`).join('<br>')
    + `<div style="margin-top:8px"><button class="tbtn" data-cmd2="syncLayout">Use the layout values in the checks</button></div></div></div>`;
}
function lyZones() {
  const z = LYD().zones, plan = S.st.bridge.plan, secs = Object.keys(S.st.project.sections);
  const tapers = plan ? plan.zones.filter((q) => q.kind === 'taper') : [];
  let ti = 0;
  return `<div class="fh" style="margin:0 0 8px">From the start of girder G1: each zone uses one section from Module 2 for its constant length, then tapers into the next over the taper length (0 = change at a point). The last zone runs to the girder end. A taper can change the web depth, the flanges or both, depending on the two sections.</div>`
    + `<table class="tbl lyz"><thead><tr><th>Zone</th><th>Section</th><th>Constant length</th><th>Taper to next</th><th>What tapers</th><th></th></tr></thead><tbody>`
    + z.map((q, i) => {
      const last = i === z.length - 1, tp = !last && q.taper > 0 ? tapers[ti++] : null;
      return `<tr><td>${i + 1}</td><td><div class="inp"><select data-lyz="${i}.section">${secs.map((s) => `<option${s === q.section ? ' selected' : ''}>${esc(s)}</option>`).join('')}${secs.includes(q.section) ? '' : `<option selected>${esc(q.section)}</option>`}</select></div></td>
        <td>${last ? '<span class="mut">to the girder end</span>' : `<div class="inp"><input type="number" step="any" data-lyz="${i}.length" value="${m3(q.length)}"><span class="u">m</span></div>`}</td>
        <td>${last ? '' : `<div class="inp"><input type="number" step="any" data-lyz="${i}.taper" value="${m3(q.taper)}"><span class="u">m</span></div>`}</td>
        <td class="mut">${tp ? esc(tp.what) : ''}</td><td>${z.length > 1 ? `<button class="iconbtn" data-lyzdel="${i}" title="Remove zone">${icon('delete', 16)}</button>` : ''}</td></tr>`;
    }).join('') + `</tbody></table><button class="addplate" data-lyzadd="1">+ Add zone</button>`;
}
const rangeTxt = (xs) => xs.join(', ');
function pLayout(p) {
  const cfg = LYPAGES[p], L = LYD();
  let h = head(cfg.icon, cfg.title, cfg.sub) + `<div id="lyBanner">${lyBanner()}</div>`;
  if (p === 'dd:bridge') {
    return h + lyDiffs() + lyCard3d(true) + `<div class="card"><h2>${icon('check', 18)} Components to be designed</h2>${lyComponents()}</div>`;
  }
  h += `<div class="card lygo"><span>The 3D model of the whole bridge is on the <b>Bridge in 3D</b> page, so this page stays light.</span><button class="tbtn" data-go="dd:bridge">Open Bridge in 3D</button></div>`;
  if (p === 'dd:spans') {
    h += `<div class="grid2"><div class="card"><h2>Spans</h2><div class="fields">${lyField('span_type')}${designField('span_total')}${designField('bearing_to_ej')}${designField('bearing_to_end')}</div>
        <h3 class="lyh">Bearing to bearing, each span (along G1)</h3>${lyList('spans', 'Span', 'Centre-to-centre of bearings. Drawing 02: 57.174 m c/c bearing, 59.074 m pier c/c.')}</div>
      <div class="card"><h2>Alignment and supports</h2><div class="fields">${lyField('alignment')}${L.alignment === 'curved' ? lyField('radius') : ''}${lyField('bearings_under')}${lyField('n_bearings')}</div></div></div>`;
  } else if (p === 'dd:girders') {
    const plan = S.st.bridge.plan;
    h += `<div class="grid2"><div class="card"><h2>Girders</h2><div class="fields">${designField('n_girders')}${designField('spacing')}${designField('cantilever')}${designField('deck_width')}</div>
        ${plan ? `<div class="cap2">Girder length ${m3(plan.girders[0].length)} m (bearing c/c + 2 × bearing to girder end${S.ly && S.ly.alignment === 'curved' || LYD().alignment === 'curved' ? ', measured along G1' : ''}).</div>` : ''}</div>
      <div class="card"><h2>Field splices</h2>${lyList('splices', 'Splice', 'Distance of each splice from the start of girder G1 (splices are square to the girders). Splices near a support use the Splice I inputs, those in the middle part use Splice II, as in the design note.')}</div></div>
      <div class="card"><h2>Section zones and tapers</h2>${lyZones()}</div>`;
  } else if (p === 'dd:bracing') {
    h += `<div class="grid2"><div class="card"><h2>End diaphragms</h2><div class="fields">${lyField('end_diaphragm')}</div>
        <h2 style="margin-top:16px">Seismic stoppers</h2>
        <div class="field hf"><label>Longitudinal stoppers under girders<span class="fh">Girder numbers, at both ends. Drawing 01: G1 to G11.</span></label><div class="inp"><input style="width:180px;text-align:left" data-lyset="long_stopper_girders" value="${esc(rangeTxt(L.long_stopper_girders))}"></div></div>
        <div class="field hf"><label>Transverse stoppers in bays<span class="fh">Bay numbers (bay 1 is between G1 and G2), at each end support. Each bay gets a pair, one against each girder's pedestal. Please check against your drawing.</span></label><div class="inp"><input style="width:180px;text-align:left" data-lyset="trans_stopper_bays" value="${esc(rangeTxt(L.trans_stopper_bays))}"></div></div></div>
      <div class="card"><h2>Intermediate cross frames</h2>
        <div class="lyfill"><span>Fill evenly: first at</span><div class="inp"><input type="number" step="any" id="lyF0" value="${m3(L.bracing_x[0] || 2570)}"><span class="u">m</span></div><span>every</span><div class="inp"><input type="number" step="any" id="lyFs" value="${L.bracing_x.length > 1 ? m3(L.bracing_x[1] - L.bracing_x[0]) : 5}"><span class="u">m</span></div><span>×</span><div class="inp"><input type="number" step="1" id="lyFn" value="${L.bracing_x.length || 11}"></div><button class="tbtn" data-cmd2="lyFill">Fill</button></div>
        ${lyList('bracing_x', 'Frame', 'Distance of each cross frame line from the start of G1. Frame type, members and connections are on the Module 14 page.')}</div></div>`;
  } else if (p === 'dd:stiff') {
    h += `<div class="grid2"><div class="card"><h2>Vertical stiffeners</h2><div class="fields">${lyField('bstiff_pairs')}${lyField('vstiff_spacing')}</div>
        <div class="cap2">Connection stiffeners are placed at every cross frame (size on the Module 14 page). Stiffener sizes are on Check inputs and the Module 9 page.</div></div>
      <div class="card"><h2>Longitudinal stiffeners</h2><div class="fields">${lyField('n_long_stiff')}${L.n_long_stiff > 0 ? lyField('long_stiff_type') + lyField('long_stiff_b') + lyField('long_stiff_t') + lyField('long_stiff_pos') : ''}</div></div></div>`;
  }
  return h;
}
function bridge3dSpec() { return S.st.bridge && S.st.bridge.spec ? S.st.bridge.spec : null; }
function bridgeLegend(r) {
  const el = document.getElementById('v3legend'); if (!el || !r || !r.legend) return;
  el.onclick = () => el.classList.toggle('min');
  el.title = 'Click to fold or unfold the legend';
  el.innerHTML = '<b>Legend</b>' + r.legend.map(([t, hex]) => `<span><i style="background:#${hex.toString(16).padStart(6, '0')}"></i>${esc(t)}</span>`).join('');
}
function bridgeInfo(r) {
  const b = S.st.bridge, c = Object.fromEntries((b.components || []).map((x) => [x.key, x.count]));
  return `${c.girders} girders (${(S.st.project.layout.splices || []).length + 1} pieces each), ${c.splices} splices, ${f0(r.bolts)} bolts shown, ${c.cross_frames} intermediate cross frames, ${c.end_diaphragms} end diaphragm bays, ${c.bearings} bearings, ${c.long_stoppers + c.trans_stoppers} seismic stoppers.`;
}

let tLayout = null;
async function pushLayout(now, full) {
  clearTimeout(tLayout);
  const send = async () => {
    const r = await api('set_layout', {layout: LYD()});
    document.querySelectorAll('.lyerr').forEach((e) => e.remove());
    if (r.errors.length) {
      S.errors.layout = r.errors; const b = $('#lyBanner'); if (b) b.innerHTML = banner(r.errors);
      const at = S.lyLast && S.lyLast.isConnected && S.lyLast.closest('.plate, .field, tr');   // the message also beside the box being typed in (v0.13.4)
      if (at) at.insertAdjacentHTML('afterend', `<div class="lyerr">${icon('warn', 14)} ${r.errors.map(esc).join('<br>')}<br><span class="mut">The last valid value is kept until this is fixed.</span></div>`);
      nav(); return;
    }
    delete S.errors.layout;
    await refresh(); S.ly = null;
    if (full) { const y = $('#content').scrollTop, was = v3Assembled; v3Assembled = true; page(); v3Assembled = was; $('#content').scrollTop = y; }   // stay in place, no replay
    else { const b = $('#lyBanner'); if (b) b.innerHTML = ''; remount3dSoon(); }
    renderChrome(); inspector();
  };
  if (now) return send();
  tLayout = setTimeout(send, 400);
}
function parseSet(txt) {
  const out = [];
  for (const part of txt.split(/[,\s]+/).filter(Boolean)) {
    const m = part.match(/^(\d+)\s*[-–]\s*(\d+)$/);
    if (m) { for (let k = +m[1]; k <= +m[2]; k++) out.push(k); } else if (/^\d+$/.test(part)) out.push(+part); else return null;
  }
  return [...new Set(out)].sort((a, b) => a - b);
}
function bindLayout() {
  if (!S.lyBound) {           // once: remember the box being edited, for the message beside it
    S.lyBound = true;
    $('#content').addEventListener('input', (e) => { if (e.target.matches('input, select')) S.lyLast = e.target; }, true);
    $('#content').addEventListener('change', (e) => { if (e.target.matches('select')) S.lyLast = e.target; }, true);
  }
  const c = $('#content'), L = new Proxy({}, {get: (_, k) => LYD()[k], set: (_, k, v) => { LYD()[k] = v; return true; }});   // always the live draft
  c.querySelectorAll('[data-ly]').forEach((el) => el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => {
    const k = el.dataset.ly;
    if (el.tagName === 'SELECT') { L[k] = el.value; if (k === 'alignment' && el.value === 'curved' && !(L.radius > 0)) L.radius = 300000;   // a starting radius, so the box shows (v0.13.2)
      if (k === 'span_type' && el.value === 'continuous' && L.spans.length < 2) L.spans.push(L.spans[0]); if (k === 'span_type' && el.value === 'simple') L.spans = [L.spans[0]]; /* keep the first span (v0.15.2: the sum clashed with the splices) */ return pushLayout(true, true); }
    const v = Number(el.value) * Number(el.dataset.fac); if (el.value === '' || !Number.isFinite(v)) return;
    L[k] = ['n_bearings', 'bstiff_pairs', 'n_long_stiff'].includes(k) ? Math.round(v) : v;
    pushLayout(false, k === 'n_long_stiff');
  }));
  c.querySelectorAll('[data-lyl]').forEach((el) => el.addEventListener('input', () => {
    const [k, i] = el.dataset.lyl.split('.'), v = Number(el.value) * 1000; if (el.value === '' || !Number.isFinite(v)) return;
    L[k][+i] = v; pushLayout();
  }));
  c.querySelectorAll('[data-lydel]').forEach((el) => el.onclick = () => { const [k, i] = el.dataset.lydel.split('.'); L[k].splice(+i, 1); if (k === 'spans' && L.spans.length < 2) L.span_type = 'simple'; pushLayout(true, true); });
  c.querySelectorAll('[data-lyadd]').forEach((el) => el.onclick = () => {
    const k = el.dataset.lyadd, xs = L[k];
    if (k === 'spans') { xs.push(xs[xs.length - 1]); L.span_type = 'continuous'; }
    else { const last = xs.length ? xs[xs.length - 1] : 0, gap = xs.length > 1 ? xs[xs.length - 1] - xs[xs.length - 2] : 5000; xs.push(last + gap); }
    pushLayout(true, true);
  });
  c.querySelectorAll('[data-lyz]').forEach((el) => el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => {
    const [i, k] = el.dataset.lyz.split('.');
    if (k === 'section') { L.zones[+i].section = el.value; return pushLayout(true, true); }
    const v = Number(el.value) * 1000; if (el.value === '' || !Number.isFinite(v)) return;
    L.zones[+i][k] = v; pushLayout(false, false);
  }));
  c.querySelectorAll('[data-lyzdel]').forEach((el) => el.onclick = () => { L.zones.splice(+el.dataset.lyzdel, 1); pushLayout(true, true); });
  c.querySelectorAll('[data-lyzadd]').forEach((el) => el.onclick = () => {
    const z = L.zones, last = z[z.length - 1]; if (!last.length) last.length = 5000; z.push({section: last.section, length: 0, taper: 0}); pushLayout(true, true);
  });
  c.querySelectorAll('[data-lyset]').forEach((el) => el.addEventListener('input', () => {
    const v = parseSet(el.value); el.classList.toggle('bad', v === null); if (v === null) return;
    L[el.dataset.lyset] = v; pushLayout();
  }));
  c.querySelectorAll('[data-layer]').forEach((el) => el.onchange = () => {
    S.lyHidden = S.lyHidden || {deck: true, piers: true}; S.lyHidden[el.dataset.layer] = !el.checked;
    if (window.SCD3D && window.SCD3D.layer) window.SCD3D.layer(el.dataset.layer, el.checked);
  });
  c.querySelectorAll('[data-cmd2]').forEach((el) => el.onclick = async () => {
    if (el.dataset.cmd2 === 'syncLayout') { await api('sync_layout', {}); await refresh(); S.ly = null; page(); renderChrome(); toast('Check inputs now use the layout values. Press Run to recheck.'); }
    if (el.dataset.cmd2 === 'lyFill') {
      const x0 = Number($('#lyF0').value) * 1000, sp = Number($('#lyFs').value) * 1000, nn = Math.round(Number($('#lyFn').value));
      if (!(x0 > 0 && sp > 0 && nn > 0)) return toast('Give the first distance, the spacing and the number of frames.', 'bad');
      L.bracing_x = Array.from({length: nn}, (_, k) => x0 + k * sp); pushLayout(true, true);
    }
  });
}
function applyLayers() { if (!window.SCD3D || !window.SCD3D.layer) return; Object.entries(S.lyHidden || (S.lyHidden = {deck: true, piers: true})).forEach(([k, hid]) => window.SCD3D.layer(k, !hid)); }
