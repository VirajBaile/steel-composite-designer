/* Live engineering sketches (SVG). All inputs in mm. */
const SK = (() => {
  const STEEL = '#0a84ff', STEEL_D = '#0058b0', STEEL_L = '#d6dbe3', STEEL_LD = '#9aa3b0',
        CONC = '#e7e3dc', CONC_D = '#a8a196', DIM = '#6e6e73', ACC = '#0071e3', OR = '#ff7a1a', RED = '#d9534f', GRN = '#3a9d5d';
  const f0 = (v) => Math.round(v).toLocaleString('en-US');
  const fm = (v) => (v / 1000).toLocaleString('en-US', {maximumFractionDigits: 3});
  const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" font-size="${o.size || 11}" fill="${o.fill || DIM}" text-anchor="${o.anchor || 'middle'}" font-family="Century Gothic,URW Gothic,Segoe UI,sans-serif"${o.weight ? ` font-weight="${o.weight}"` : ''}${o.italic ? ' font-style="italic"' : ''}>${s}</text>`;
  const arrowDefs = `<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L9 5 0 9" fill="none" stroke="${DIM}" stroke-width="1.4"/></marker>
    <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#fff"/><path d="M0 0v6" stroke="${RED}" stroke-width="1.6"/></pattern>
    <pattern id="conc" width="14" height="14" patternUnits="userSpaceOnUse"><rect width="14" height="14" fill="${CONC}"/><circle cx="3" cy="4" r=".9" fill="${CONC_D}"/><circle cx="10" cy="10" r=".7" fill="${CONC_D}"/><circle cx="11" cy="3" r=".5" fill="${CONC_D}"/></pattern>
    <linearGradient id="stl" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#3d9bff"/><stop offset="1" stop-color="${STEEL}"/></linearGradient></defs>`;
  function hdim(x1, x2, y, label, o = {}) {
    const ext = o.ext ?? 6, col = o.col || DIM;
    return `<g stroke="${col}" stroke-width="1"><path d="M${x1} ${y - ext}V${y + ext}M${x2} ${y - ext}V${y + ext}" opacity=".6"/>
      <path d="M${x1 + 1} ${y}H${x2 - 1}" marker-start="url(#ar)" marker-end="url(#ar)"/></g>` + T((x1 + x2) / 2, y + (o.below ? 14 : -5), label, {fill: col, size: o.size || 11, weight: o.weight});
  }
  function vdim(x, y1, y2, label, o = {}) {
    const col = o.col || DIM, side = o.left ? -1 : 1;
    return `<g stroke="${col}" stroke-width="1"><path d="M${x - 5} ${y1}H${x + 5}M${x - 5} ${y2}H${x + 5}" opacity=".6"/>
      <path d="M${x} ${y1 + 1}V${y2 - 1}" marker-start="url(#ar)" marker-end="url(#ar)"/></g>` +
      `<text x="${x + side * 6}" y="${(y1 + y2) / 2 + 4}" font-size="11" fill="${col}" text-anchor="${o.left ? 'end' : 'start'}" font-family="Century Gothic,URW Gothic,Segoe UI,sans-serif">${label}</text>`;
  }
  const iShape = (x, y, s, g, fill, stroke) => {     // x = centre line, y = top of steel, scale s (px/mm)
    let out = '', yy = y;
    const tf = g.top.slice().reverse();      // outermost first from the top
    for (const p of tf) { out += `<rect x="${x - p.b * s / 2}" y="${yy}" width="${p.b * s}" height="${Math.max(p.t * s, .8)}" fill="${fill}" stroke="${stroke}" stroke-width=".8"/>`; yy += p.t * s; }
    out += `<rect x="${x - g.web_t * s / 2}" y="${yy}" width="${Math.max(g.web_t * s, .8)}" height="${g.web_d * s}" fill="${fill}" stroke="${stroke}" stroke-width=".6"/>`; yy += g.web_d * s;
    for (const p of g.bottom) { out += `<rect x="${x - p.b * s / 2}" y="${yy}" width="${p.b * s}" height="${Math.max(p.t * s, .8)}" fill="${fill}" stroke="${stroke}" stroke-width=".8"/>`; yy += p.t * s; }
    return out;
  };
  const depth = (g) => g.top.reduce((a, p) => a + p.t, 0) + g.web_d + g.bottom.reduce((a, p) => a + p.t, 0);
  const barrier = (x, y, w, h, flip) => {   // x = outer face, y = top of slab; New Jersey profile
    const d = flip ? -1 : 1, X = (f) => x + d * f * w;
    return `<path d="M${X(0)} ${y}L${X(0)} ${y - h}L${X(.45)} ${y - h}L${X(.6)} ${y - h * .3}L${X(1)} ${y - h * .12}L${X(1)} ${y}Z" fill="url(#conc)" stroke="${CONC_D}" stroke-width=".9"/>`;
  };

  function effSides(d, girder) {
    const Lo = d.span_eff, B = d.spacing, B0 = d.cantilever;
    if (d.b_eff_override > 0) return girder === 'outer' ? [Math.min(B0, Lo / 8) / (Math.min(B0, Lo / 8) + Math.min(Lo / 8, B / 2)) * d.b_eff_override, 0].map((v, i, a) => i ? d.b_eff_override - a[0] : v) : [d.b_eff_override / 2, d.b_eff_override / 2];
    return girder === 'outer' ? [Math.min(B0, Lo / 8), Math.min(Lo / 8, B / 2)] : [Math.min(Lo / 4, B) / 2, Math.min(Lo / 4, B) / 2];
  }

  /* Deck cross-section with all girders, barriers, b_eff of the girder being designed. */
  function deckSection(d, girder, g, W = 900) {
    const n = Math.max(1, Math.round(d.n_girders)), Wd = d.deck_width;
    const gd = depth(g), padX = 40, s = (W - 2 * padX) / Math.max(Wd, 1);
    const sv = s * 2;                   // vertical scale x2 so slab and girders read clearly
    const topY = 70 + d.cb_height * sv, slabT = Math.max(d.slab_t * sv, 5), H = topY + slabT + gd * sv + 70;
    let o = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}`;
    const X = (mm) => padX + mm * s;
    const hi = girder === 'outer' ? 0 : Math.floor((n - 1) / 2);
    // b_eff band
    const [l, r] = effSides(d, girder), xg = X(d.cantilever + hi * d.spacing);
    o += `<rect x="${xg - l * s}" y="${topY - 16}" width="${(l + r) * s}" height="${slabT + 16}" rx="4" fill="${ACC}" opacity=".10"/>`;
    o += `<path d="M${xg - l * s} ${topY - 16}V${topY + slabT}M${xg + r * s} ${topY - 16}V${topY + slabT}" stroke="${ACC}" stroke-width="1" stroke-dasharray="3 2"/>`;
    o += T(xg, topY - 20, `b<tspan font-size="8" dy="2">eff</tspan><tspan dy="-2"> = ${f0(l + r)} mm</tspan>`, {fill: ACC, weight: 600});
    // girders
    for (let i = 0; i < n; i++) {
      const x = X(d.cantilever + i * d.spacing), on = i === hi;
      o += iShape(x, topY + slabT + (d.haunch || 0) * sv, sv, g, on ? 'url(#stl)' : STEEL_L, on ? STEEL_D : STEEL_LD);
    }
    // slab + wearing coat + barriers
    o += `<rect x="${X(0)}" y="${topY}" width="${Wd * s}" height="${slabT}" fill="url(#conc)" stroke="${CONC_D}" stroke-width=".9"/>`;
    const wc = Math.max(d.wc_t * sv, 2);
    if (d.wc_t > 0) o += `<rect x="${X(d.cb_width)}" y="${topY - wc}" width="${(Wd - 2 * d.cb_width) * s}" height="${wc}" fill="#3a3a3c" opacity=".75"/>`;
    if (d.n_cb >= 1) o += barrier(X(0), topY, d.cb_width * s, d.cb_height * sv, false);
    if (d.n_cb >= 2) o += barrier(X(Wd), topY, d.cb_width * s, d.cb_height * sv, true);
    // dims
    const yb = topY + slabT + gd * sv + 24;
    o += hdim(X(0), X(Wd), 22, `Total deck width ${fm(Wd)} m`);
    o += hdim(X(d.cb_width), X(Wd - d.cb_width), topY - d.cb_height * sv * 0.35 - 22, `Carriageway ${fm(Wd - d.n_cb * d.cb_width)} m`, {col: '#3a3a3c'});
    o += hdim(X(0), X(d.cantilever), yb, `B0 ${fm(d.cantilever)}`, {below: true});
    if (n > 1) {
      o += hdim(X(d.cantilever), X(d.cantilever + d.spacing), yb, `B ${fm(d.spacing)}`, {below: true});
      if (n > 2) o += hdim(X(d.cantilever + d.spacing), X(d.cantilever + (n - 1) * d.spacing), yb, `${n - 2} × ${fm(d.spacing)} m`, {below: true});
      o += hdim(X(d.cantilever + (n - 1) * d.spacing), X(Wd), yb, fm(Wd - d.cantilever - (n - 1) * d.spacing), {below: true});
    }
    o += T(W - padX, H - 8, 'vertical scale × 2', {anchor: 'end', size: 10, fill: '#8e8e93'});
    o += T(xg, yb + 36, girder === 'outer' ? '▲ outer girder being designed' : '▲ inner girder being designed', {fill: ACC, weight: 600, size: 11.5});
    return o + '</svg>';
  }

  /* Longitudinal elevation: girder, bearings, expansion joints, spans. */
  function elevation(d, W = 900) {
    const padX = 60, L = Math.max(d.span_total, 1), s = (W - 2 * padX) / L, H = 230, y0 = 70;
    const X = (mm) => padX + mm * s, e = Math.min(Math.max(d.bearing_to_ej || 0, 0), L / 2), ge = Math.max(e - (d.bearing_to_end || 0), 0);   // bearing and girder-end positions from the EJ
    let o = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}`;
    // ground / substructure
    for (const xb of [e, L - e]) {
      o += `<rect x="${X(xb) - 22}" y="${y0 + 44}" width="44" height="${H - y0 - 90}" rx="3" fill="url(#conc)" stroke="${CONC_D}" stroke-width=".8"/>`;
    }
    o += `<path d="M10 ${H - 46}H${W - 10}" stroke="#c7c2b8" stroke-width="2"/>`;
    // girder + slab
    o += `<rect x="${X(0)}" y="${y0}" width="${L * s}" height="9" fill="url(#conc)" stroke="${CONC_D}" stroke-width=".8"/>`;
    o += `<rect x="${X(ge)}" y="${y0 + 9}" width="${(L - 2 * ge) * s}" height="22" fill="url(#stl)" stroke="${STEEL_D}" stroke-width=".8"/>`;
    for (let k = 1; k < 12; k++) o += `<path d="M${X(L * k / 12)} ${y0 + 10}V${y0 + 30}" stroke="#fff" stroke-width="1" opacity=".55"/>`;
    // bearings
    const brg = (x, roller) => `<path d="M${x - 9} ${y0 + 40}L${x} ${y0 + 31}L${x + 9} ${y0 + 40}Z" fill="${OR}"/>` + (roller ? `<circle cx="${x - 4}" cy="${y0 + 42}" r="2" fill="${OR}"/><circle cx="${x + 4}" cy="${y0 + 42}" r="2" fill="${OR}"/>` : '');
    o += brg(X(e), false) + brg(X(L - e), true);
    // expansion joints
    for (const [xb, dir] of [[e, -1], [L - e, 1]]) {
      const xj = X(xb + dir * d.bearing_to_ej);
      o += `<path d="M${xj} ${y0 - 12}V${y0 + 9}" stroke="${RED}" stroke-width="2" stroke-dasharray="3 2"/>`;
    }
    o += T(X(e - d.bearing_to_ej), y0 - 16, 'EJ', {fill: RED, size: 10, weight: 600}) + T(X(L - e + d.bearing_to_ej), y0 - 16, 'EJ', {fill: RED, size: 10, weight: 600});
    o += hdim(X(0), X(L), 26, `Total span ${fm(L)} m`);
    o += hdim(X(ge), X(L - ge), H - 12, `Effective span Lo = ${fm(d.span_eff)} m`, {col: ACC, weight: 600});
    o += T(X(e) + 30, y0 + 58, `bearing · ${fm(d.bearing_to_end)} m to girder end`, {size: 10, anchor: 'start'}) + T(X(L - e) - 30, y0 + 58, `${fm(d.bearing_to_ej)} m to EJ · bearing`, {size: 10, anchor: 'end'});
    return o + '</svg>';
  }

  /* Slab over one girder: slab, deck sheet, flange, b_eff and the equivalent widths b/m. */
  function slabDetail(d, girder, g, W = 520) {
    const [l, r] = effSides(d, girder), be = l + r, bf = g.top[g.top.length - 1].b;
    const padX = 30, s = (W - 2 * padX) / Math.max(be * 1.12, 1), H = 250;
    const xc = padX + (W - 2 * padX) * (l / Math.max(be, 1)) * 0.89 + (W - 2 * padX) * 0.055;
    const X = (dx) => xc + dx * s, yS = 110, ts = Math.max(d.slab_t * s, 8), tdk = Math.max(d.deck_sheet_t * s, 4);
    let o = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}`;
    // slab with rib over flange
    o += `<path d="M${X(-l)} ${yS}H${X(r)}V${yS + ts}H${X(bf / 2)}V${yS + ts + tdk}H${X(-bf / 2)}V${yS + ts}H${X(-l)}Z" fill="url(#conc)" stroke="${CONC_D}" stroke-width="1"/>`;
    // deck sheet profile either side
    const prof = (x1, x2) => { let p = `M${x1} ${yS + ts}`; const n = Math.max(2, Math.round(Math.abs(x2 - x1) / 26)); const w = (x2 - x1) / n;
      for (let i = 0; i < n; i++) { const a = x1 + i * w; p += `L${a + w * .2} ${yS + ts + tdk}L${a + w * .55} ${yS + ts + tdk}L${a + w * .75} ${yS + ts}L${a + w} ${yS + ts}`; } return p; };
    if (d.deck_sheet_t > 0) o += `<path d="${prof(X(-l), X(-bf / 2))}" fill="none" stroke="${DIM}" stroke-width="1.2"/><path d="${prof(X(bf / 2), X(r))}" fill="none" stroke="${DIM}" stroke-width="1.2"/>`;
    // steel
    const yF = yS + ts + tdk, tf = Math.max(g.top.reduce((a, p) => a + p.t, 0) * s, 4);
    o += `<rect x="${X(-bf / 2)}" y="${yF}" width="${bf * s}" height="${tf}" fill="url(#stl)" stroke="${STEEL_D}"/>`;
    o += `<rect x="${X(-g.web_t * s < 3 ? -1.5 / s : -g.web_t / 2)}" y="${yF + tf}" width="${Math.max(g.web_t * s, 3)}" height="${H - yF - tf - 6}" fill="url(#stl)" stroke="${STEEL_D}"/>`;
    // studs
    for (const dx of [-bf / 4, bf / 4]) o += `<path d="M${X(dx)} ${yF}V${yF - tdk - ts * .55}" stroke="${DIM}" stroke-width="2.2"/><path d="M${X(dx) - 4} ${yF - tdk - ts * .55}H${X(dx) + 4}" stroke="${DIM}" stroke-width="2.6" stroke-linecap="round"/>`;
    // dims
    o += hdim(X(-l), X(r), yS - 14, `b<tspan font-size="8" dy="2">eff</tspan><tspan dy="-2"> = ${f0(be)}</tspan>`, {col: ACC, weight: 600});
    const wl = be / d.m_long, ws = be / d.m_short;
    o += `<rect x="${xc - ws * s / 2}" y="${yS - 64}" width="${ws * s}" height="9" rx="3" fill="${OR}" opacity=".85"/>` + T(xc, yS - 70, `b/m transient = ${f0(ws)} (m = ${d.m_short})`, {fill: '#a64b00', size: 10.5});
    o += `<rect x="${xc - wl * s / 2}" y="${yS - 42}" width="${wl * s}" height="9" rx="3" fill="${GRN}" opacity=".85"/>` + T(xc, yS - 46, `b/m permanent = ${f0(wl)} (m = ${d.m_long})`, {fill: '#1f6b34', size: 10.5}).replace(`y="${yS - 46}"`, `y="${yS - 47}"`);
    o += vdim(X(r) + 14, yS, yS + ts, `${f0(d.slab_t)}`);
    if (d.deck_sheet_t > 0) o += vdim(X(bf / 2) + 14, yS + ts, yS + ts + tdk, `${f0(d.deck_sheet_t)} deck sheet`);
    o += T(X(0), yF + tf + 16, `top flange ${f0(bf)}`, {size: 10.5, fill: STEEL_D, anchor: 'start'}).replace(`x="${X(0)}"`, `x="${X(0) + 8}"`);
    return o + '</svg>';
  }

  /* One girder section to scale, with plate labels, optional deck, ineffective web strip and NA. */
  function girder(g, o = {}) {
    const W = o.width || 420, Hmax = o.height || 420, deck = o.deck, hole = o.hole;
    const gd = depth(g), deckH = deck ? deck.t + (deck.haunch || 0) : 0, totH = gd + deckH;
    const maxW = Math.max(...g.top.map(p => p.b), ...g.bottom.map(p => p.b), deck ? deck.b_eff : 0);
    const s = Math.min((Hmax - 60) / totH, (W - 170) / maxW);
    const xc = (deck ? (W - 120) / 2 + 10 : W / 2 - 40), y0 = 30;
    let out = `<svg viewBox="0 0 ${W} ${Hmax}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}`;
    if (deck) out += `<rect x="${xc - deck.b_eff * s / 2}" y="${y0}" width="${deck.b_eff * s}" height="${deck.t * s}" fill="url(#conc)" stroke="${CONC_D}"/>` +
      T(xc, y0 - 6, `deck b<tspan font-size="8" dy="2">eff</tspan><tspan dy="-2"> ${f0(deck.b_eff)} × ${f0(deck.t)}</tspan>`, {size: 10.5});
    const yT = y0 + deckH * s;
    out += iShape(xc, yT, s, g, 'url(#stl)', STEEL_D);
    // labels to the right
    let yy = yT, lx = xc + Math.max(...g.top.map(p => p.b), ...g.bottom.map(p => p.b)) * s / 2 + 14;
    const lab = (y, text, x) => `<path d="M${x} ${y}H${lx - 3}" stroke="${DIM}" stroke-width=".7" stroke-dasharray="2 2"/>` + T(lx, y + 4, text, {anchor: 'start', size: 11, fill: '#1d1d1f'});
    const tops = g.top.slice().reverse(); const labs = [];
    tops.forEach((p, i) => { labs.push([yy + p.t * s / 2, `${f0(p.b)} × ${f0(p.t)}`, xc + p.b * s / 2]); yy += p.t * s; });
    const yW = yy; yy += g.web_d * s;
    labs.push([(yW + yy) / 2, `web ${f0(g.web_d)} × ${f0(g.web_t)}`, xc + Math.max(g.web_t * s, 1) / 2]);
    g.bottom.forEach((p) => { labs.push([yy + p.t * s / 2, `${f0(p.b)} × ${f0(p.t)}`, xc + p.b * s / 2]); yy += p.t * s; });
    let last = -1e9;
    for (const [y, t, x] of labs) { const yy2 = Math.max(y, last + 14); out += lab(yy2, t, x); last = yy2; }
    if (hole) {
      const [st, L] = hole;
      out += `<rect x="${xc - 7}" y="${yW + st * s}" width="14" height="${L * s}" fill="url(#hatch)" stroke="${RED}" stroke-width=".8"/>`;
      out += T(xc - 12, yW + (st + L / 2) * s + 4, `ineffective ${f0(L)}`, {anchor: 'end', fill: RED, size: 10.5, weight: 600});
    }
    if (o.yna != null) {
      const yn = yT + (gd - o.yna) * s;
      out += `<path d="M${xc - maxW * s / 2 - 10} ${yn}H${xc + 40}" stroke="${GRN}" stroke-width="1" stroke-dasharray="6 3"/>` + T(xc - maxW * s / 2 - 12, yn + 4, 'NA', {anchor: 'end', fill: GRN, italic: true, size: 10.5});
    }
    const xd = Math.max(26, xc - maxW * s / 2 - 22);
    out += `<g stroke="${DIM}" stroke-width="1"><path d="M${xd - 5} ${yT}H${xd + 5}M${xd - 5} ${yT + gd * s}H${xd + 5}" opacity=".6"/><path d="M${xd} ${yT + 1}V${yT + gd * s - 1}" marker-start="url(#ar)" marker-end="url(#ar)"/></g>`
      + `<text transform="translate(${xd - 6} ${yT + gd * s / 2}) rotate(-90)" font-size="11" fill="${DIM}" text-anchor="middle" font-family="Century Gothic,URW Gothic,Segoe UI,sans-serif">depth ${f0(gd)}</text>`;
    return out + '</svg>';
  }

  function fyBars(bands, fu, W = 300) {
    const H = 120, max = fu * 1.05, bw = 54, gap = 22, x0 = 24, sc = (H - 34) / max;
    let o = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">`;
    const items = [['t < 20', bands[0], STEEL], ['20–40', bands[1], STEEL], ['t > 40', bands[2], STEEL], ['fu', fu, OR]];
    items.forEach(([lab, v, c], i) => { const x = x0 + i * (bw + gap), h = v * sc;
      o += `<rect x="${x}" y="${H - 20 - h}" width="${bw}" height="${h}" rx="5" fill="${c}" opacity="${i === 3 ? .85 : .55 + i * .12}"/>` + T(x + bw / 2, H - 24 - h, `${v}`, {fill: '#1d1d1f', weight: 600}) + T(x + bw / 2, H - 6, lab, {size: 10.5}); });
    return o + '</svg>';
  }

  function concreteCube(c, W = 300) {
    const H = 120;
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}
      <path d="M40 34l40-18 40 18v52l-40 18-40-18z" fill="url(#conc)" stroke="${CONC_D}"/><path d="M40 34l40 18 40-18M80 52v52" fill="none" stroke="${CONC_D}"/>
      ${T(80, 116, c.grade, {weight: 700, fill: '#1d1d1f', size: 12})}
      ${T(150, 40, `fck  ${c.fck} MPa`, {anchor: 'start', fill: '#1d1d1f', size: 12})}${T(150, 62, `fctm  ${c.fctm} MPa`, {anchor: 'start', size: 12})}
      ${T(150, 84, `Ecm  ${f0(c.Ecm)} MPa`, {anchor: 'start', size: 12})}${T(150, 104, 'IRC:112 Table 6.5', {anchor: 'start', size: 10})}</svg>`;
  }

  function studWeld(d, W = 300) {
    const H = 130;
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}
      <rect x="14" y="96" width="120" height="12" fill="url(#stl)" stroke="${STEEL_D}"/>
      <path d="M50 96V40M98 96V40" stroke="#6e6e73" stroke-width="7"/><rect x="40" y="32" width="20" height="9" rx="2" fill="#6e6e73"/><rect x="88" y="32" width="20" height="9" rx="2" fill="#6e6e73"/>
      ${T(74, 22, `studs fu ${d.stud_fu} · fy ${d.stud_fy}`, {size: 10.5, fill: '#1d1d1f'})}
      <rect x="170" y="96" width="120" height="12" fill="url(#stl)" stroke="${STEEL_D}"/><rect x="224" y="24" width="12" height="72" fill="url(#stl)" stroke="${STEEL_D}"/>
      <path d="M224 96l-14 0 14-14zM236 96l14 0-14-14z" fill="${OR}"/>
      ${T(230, 16, `fillet weld fu ${d.weld_fu} · γmw ${d.gamma_mw}`, {size: 10.5, fill: '#1d1d1f'})}</svg>`;
  }

  /* Welcome illustration: composite girder bridge over a river. */
  function hero(W = 1100) {
    const H = 250;
    let o = `<svg class="art" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMax slice">
      <defs><linearGradient id="hs" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#eaf3ff" stop-opacity="0"/><stop offset="1" stop-color="#dcebff"/></linearGradient>
      <linearGradient id="riv" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#9cc7f5"/><stop offset="1" stop-color="#5fa0e8"/></linearGradient>
      <linearGradient id="gird" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#3d9bff"/><stop offset="1" stop-color="#0060c7"/></linearGradient>
      <pattern id="hc" width="14" height="14" patternUnits="userSpaceOnUse"><rect width="14" height="14" fill="#ebe7e0"/><circle cx="3" cy="4" r=".9" fill="#b9b2a6"/><circle cx="10" cy="10" r=".7" fill="#b9b2a6"/></pattern></defs>
      <rect width="${W}" height="${H}" fill="url(#hs)"/>
      <path d="M0 175 C150 130 260 150 380 160 S640 120 760 150 S980 140 ${W} 150 V${H} H0z" fill="#d9e8d4"/>
      <path d="M0 195 C200 170 330 185 470 190 S760 170 900 185 S1040 180 ${W} 182 V${H} H0z" fill="#c4dcbc"/>
      <path d="M260 ${H} C320 215 420 205 550 205 S800 215 860 ${H}z" fill="url(#riv)"/>
      <path d="M330 232 h60 M470 222 h80 M640 236 h50" stroke="#fff" stroke-width="2" opacity=".6" stroke-linecap="round"/>`;
    // piers
    for (const x of [380, 720]) o += `<path d="M${x - 16} 120h32l-6 ${H - 120}h-20z" fill="url(#hc)" stroke="#a8a196"/><rect x="${x - 28}" y="112" width="56" height="10" rx="2" fill="url(#hc)" stroke="#a8a196"/>`;
    o += `<path d="M60 112h48v${H - 112}h-48z M992 112h48v${H - 112}h-48z" fill="url(#hc)" stroke="#a8a196"/>`;
    // girders + deck
    o += `<rect x="60" y="86" width="980" height="26" fill="url(#gird)"/>`;
    for (let x = 90; x < 1040; x += 38) o += `<path d="M${x} 88v22" stroke="#fff" stroke-width="1.2" opacity=".45"/>`;
    o += `<rect x="50" y="76" width="1000" height="11" rx="2" fill="url(#hc)" stroke="#a8a196"/><rect x="50" y="64" width="1000" height="12" fill="none" stroke="#a8a196"/>`;
    for (let x = 58; x < 1050; x += 22) o += `<path d="M${x} 64v12" stroke="#b9b2a6" stroke-width="1.5"/>`;
    // vehicles
    o += `<g transform="translate(520 42)"><rect width="62" height="22" rx="3" fill="#ff7a1a"/><rect x="62" y="6" width="22" height="16" rx="3" fill="#ff9a4d"/><rect x="66" y="9" width="10" height="6" rx="1" fill="#fff" opacity=".8"/><circle cx="14" cy="23" r="5" fill="#3a3a3c"/><circle cx="48" cy="23" r="5" fill="#3a3a3c"/><circle cx="74" cy="23" r="5" fill="#3a3a3c"/></g>
      <g transform="translate(250 52)"><rect width="40" height="12" rx="5" fill="#34c759"/><rect x="8" y="-6" width="22" height="9" rx="3" fill="#34c759"/><circle cx="9" cy="13" r="3.6" fill="#3a3a3c"/><circle cx="31" cy="13" r="3.6" fill="#3a3a3c"/></g>
      <g transform="translate(820 52)"><rect width="40" height="12" rx="5" fill="#0a84ff"/><rect x="10" y="-6" width="20" height="9" rx="3" fill="#0a84ff"/><circle cx="9" cy="13" r="3.6" fill="#3a3a3c"/><circle cx="31" cy="13" r="3.6" fill="#3a3a3c"/></g>`;
    // section bubble
    o += `<g transform="translate(905 6)"><rect width="150" height="54" rx="12" fill="#fff" opacity=".92" stroke="rgba(60,60,67,.12)"/><rect x="18" y="12" width="64" height="6" fill="url(#hc)" stroke="#a8a196"/><path d="M36 18h28v3h-12.5v18H64v3H36v-3h12.5V21H36z" fill="#0a84ff"/><text x="92" y="27" font-size="10.5" fill="#1d1d1f" font-family="Century Gothic,URW Gothic,Segoe UI,sans-serif" font-weight="600">IRC 22</text><text x="92" y="41" font-size="10" fill="#6e6e73" font-family="Century Gothic,URW Gothic,Segoe UI,sans-serif">composite</text></g>`;
    return o + '</svg>';
  }

  function emptyArt() {
    return `<svg class="art" width="160" height="96" viewBox="0 0 160 96"><rect x="10" y="30" width="140" height="10" rx="2" fill="#ebe7e0" stroke="#a8a196"/><rect x="10" y="40" width="140" height="16" fill="#0a84ff" opacity=".85"/><path d="M30 56l-8 14h16zM130 56l-8 14h16z" fill="#ff7a1a"/><circle cx="128" cy="22" r="14" fill="#34c759"/><path d="M121 22l5 5 9-10" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/></svg>`;
  }

  /* Revised web width: girder with the non-effective zone and the stress diagram (as design note sheet 3A). */
  function webRevision(g, r, W = 590, H = 430) {
    const tTop = g.top.reduce((a, p) => a + p.t, 0), tBot = g.bottom.reduce((a, p) => a + p.t, 0);
    const gd = tTop + g.web_d + tBot, s = (H - 70) / gd, y0 = 28;
    const yW = y0 + tTop * s, yN = yW + r.comp_web * s, yB = yW + g.web_d * s;
    const xc = 96, bw = 16;
    const fw = (b) => Math.min(170, 50 + b * 0.16);
    let out = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg">${arrowDefs}`;
    // girder (schematic widths, true vertical scale)
    let yy = y0;
    for (const p of g.top.slice().reverse()) { out += `<rect x="${xc - fw(p.b) / 2}" y="${yy}" width="${fw(p.b)}" height="${Math.max(p.t * s, 5)}" rx="1" fill="url(#stl)" stroke="${STEEL_D}" stroke-width=".8"/>`; yy += Math.max(p.t * s, 5); }
    out += `<rect x="${xc - bw / 2}" y="${yW}" width="${bw}" height="${g.web_d * s}" fill="url(#stl)" stroke="${STEEL_D}" stroke-width=".8"/>`;
    yy = yB;
    for (const p of g.bottom) { out += `<rect x="${xc - fw(p.b) / 2}" y="${yy}" width="${fw(p.b)}" height="${Math.max(p.t * s, 5)}" rx="1" fill="url(#stl)" stroke="${STEEL_D}" stroke-width=".8"/>`; yy += Math.max(p.t * s, 5); }
    const yS = yW + r.start * s, yE = yW + r.end * s;
    out += `<rect x="${xc - bw / 2 - 3}" y="${yS}" width="${bw + 6}" height="${Math.max(yE - yS, 3)}" fill="url(#hatch)" stroke="${RED}" stroke-width="1" stroke-dasharray="3 2"/>`;
    out += `<path d="M${xc + bw / 2 + 4} ${(yS + yE) / 2}H${xc + 42}" stroke="${RED}" stroke-width=".8"/>` + T(xc + 46, (yS + yE) / 2 + 4, 'non-effective', {anchor: 'start', fill: RED, size: 11, weight: 600});
    // neutral axis
    out += `<path d="M14 ${yN}H${W - 14}" stroke="${GRN}" stroke-width="1" stroke-dasharray="10 3 2 3"/>` + T(16, yN - 5, (r.method === 'sp120' ? 'elastic NA (gross steel)' : 'elastic NA (effective section)'), {anchor: 'start', fill: GRN, italic: true, size: 10.5});
    // stress diagram
    const xa = 390, cw = 105, tw = cw * r.below_na / r.comp_web;
    const xAt = (y) => xa - cw * (yN - y) / (yN - yW);
    out += `<path d="M${xa} ${yW - 14}V${yB + 14}" stroke="#1d1d1f" stroke-width="1.2"/>`;
    out += `<path d="M${xa} ${yW}H${xa - cw}L${xa} ${yN}Z" fill="rgba(10,132,255,.13)" stroke="${STEEL}" stroke-width="1.2"/>`;
    out += `<path d="M${xa} ${yN}L${xa + tw} ${yB}H${xa}Z" fill="rgba(255,122,26,.12)" stroke="${OR}" stroke-width="1.2"/>`;
    out += `<path d="M${xa} ${yS}H${xAt(yS)}L${xAt(yE)} ${yE}H${xa}Z" fill="url(#hatch)" stroke="${RED}" stroke-width=".8"/>`;
    out += `<path d="M${xc + bw / 2} ${yW}H${xa}M${xc + bw / 2} ${yB}H${xa}" stroke="${DIM}" stroke-width=".6" stroke-dasharray="2 3"/>`;
    out += T(xa - cw / 2, yW - 18, 'compression', {fill: STEEL_D, size: 10.5}) + T(xa + tw / 2 + 6, yB + 16, 'tension', {fill: '#b4530a', size: 10.5});
    // dimensions: effective / ineffective parts on the left of the axis
    const xl = xa - cw - 22;
    out += vdim(xl, yW, yS, `0.4 d<tspan font-size="8" dy="2">c</tspan><tspan dy="-2"> = ${f0(r.start)}</tspan>`, {left: true});
    out += vdim(xl, yS, yE, `${f0(r.excess)}`, {left: true, col: RED});
    out += vdim(xl, yE, yN, `0.6 d<tspan font-size="8" dy="2">c</tspan><tspan dy="-2"> = ${f0(r.lower_eff)}</tspan>`, {left: true});
    // web in compression / tension on the right
    const xr = xa + Math.max(tw, 30) + 18;
    out += vdim(xr, yW, yN, `${f0(r.comp_web)}`);
    out += vdim(xr, yN, yB, `${f0(r.below_na)}`);
    return out + '</svg>';
  }

  /* Nomenclature of axes and section forces used by the Forces input (three views). */
  function forceAxes(W = 1140, H = 400) {
    const BLUE = STEEL, PUR = '#8e44ad', BRN = '#b4530a';
    const mk = (id, col) => `<marker id="${id}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5 0 10z" fill="${col}"/></marker>`;
    let o = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg"><defs>${mk('aR', RED)}${mk('aB', BLUE)}${mk('aP', PUR)}${mk('aG', GRN)}${mk('aO', BRN)}${mk('aK', '#1d1d1f')}</defs>${arrowDefs}`;
    const arr = (x1, y1, x2, y2, c, id, w = 2.2) => `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${c}" stroke-width="${w}" marker-end="url(#${id})"/>`;
    const arc = (cx, cy, r, a0, a1, c, id, w = 2.2) => {   // degrees, screen angles (0 = right, 90 = down)
      const P = (a) => [cx + r * Math.cos(a * Math.PI / 180), cy + r * Math.sin(a * Math.PI / 180)];
      const [x0, y0] = P(a0), [x1, y1] = P(a1), large = Math.abs(a1 - a0) > 180 ? 1 : 0, sw = a1 > a0 ? 1 : 0;
      return `<path d="M${x0} ${y0}A${r} ${r} 0 ${large} ${sw} ${x1} ${y1}" fill="none" stroke="${c}" stroke-width="${w}" marker-end="url(#${id})"/>`;
    };
    const lab = (x, y, t, c, o2 = {}) => T(x, y, t, {fill: c, size: o2.size || 13, weight: o2.weight || 700, anchor: o2.anchor || 'middle', italic: o2.italic});
    const title = (x, t, sub) => T(x, 24, t, {fill: '#1d1d1f', size: 14, weight: 700}) + T(x, 42, sub, {size: 11.5});
    const axes = (x, y, a, b, la, lb) => arr(x, y, x + a[0], y + a[1], '#1d1d1f', 'aK', 1.4) + arr(x, y, x + b[0], y + b[1], '#1d1d1f', 'aK', 1.4)
      + T(x + a[0] * 1.18, y + a[1] * 1.18 + 4, la, {fill: '#1d1d1f', size: 12, weight: 700, italic: true}) + T(x + b[0] * 1.18, y + b[1] * 1.18 + 4, lb, {fill: '#1d1d1f', size: 12, weight: 700, italic: true});

    // ---- 1. Elevation (x along the span, z up): My, Vz, N on a short length of girder
    let X0 = 95, Y0 = 150, L = 240;
    o += title(X0 + L / 2 + 10, '1 · Elevation', 'looking at the girder from the side');
    o += `<rect x="${X0}" y="${Y0 - 34}" width="${L}" height="22" fill="url(#conc)" stroke="${CONC_D}"/>`;
    o += `<rect x="${X0}" y="${Y0 - 12}" width="${L}" height="8" fill="url(#stl)" stroke="${STEEL_D}"/><rect x="${X0}" y="${Y0 - 4}" width="${L}" height="92" fill="#d9e8fb" stroke="${STEEL_D}" stroke-width=".6"/><rect x="${X0}" y="${Y0 + 88}" width="${L}" height="9" fill="url(#stl)" stroke="${STEEL_D}"/>`;
    const yc = Y0 + 40, xl = X0, xr = X0 + L;
    o += arc(xl - 4, yc, 46, 135, 225, RED, 'aR') + arc(xr + 4, yc, 46, 45, -45, RED, 'aR');
    o += lab(xl - 46, yc - 52, 'My', RED) + lab(xr + 48, yc - 52, 'My', RED);
    o += arr(xl + 22, yc + 34, xl + 22, yc - 26, BLUE, 'aB') + arr(xr - 22, yc - 26, xr - 22, yc + 34, BLUE, 'aB');
    o += lab(xl + 40, yc + 10, 'Vz', BLUE) + lab(xr - 42, yc + 10, 'Vz', BLUE);
    o += arr(xr + 6, yc + 64, xr + 52, yc + 64, GRN, 'aG') + arr(xl - 6, yc + 64, xl - 52, yc + 64, GRN, 'aG') + lab(xr + 36, yc + 84, 'N', GRN) + lab(xl - 36, yc + 84, 'N', GRN);
    o += T(X0 + L / 2, Y0 + 125, 'compression at top', {size: 11}) + T(X0 + L / 2, Y0 + 141, 'tension at bottom = sagging', {size: 11});
    o += axes(X0 + 8, Y0 + 210, [46, 0], [0, -46], 'x', 'z') + T(X0 + 80, Y0 + 214, '(y into the page)', {size: 10.5, anchor: 'start'});

    // ---- 2. Cross-section (seen from the +x end): Vy, Vz, Mx
    X0 = 470; const cx = X0 + 120, top = 96;
    o += title(cx, '2 · Cross-section', 'looking along the span');
    o += `<rect x="${cx - 100}" y="${top}" width="200" height="22" fill="url(#conc)" stroke="${CONC_D}"/>`;
    o += iShape(cx, top + 22, 1, {top: [{b: 90, t: 7}], web_d: 150, web_t: 6, bottom: [{b: 110, t: 8}]}, 'url(#stl)', STEEL_D);
    const cy = top + 22 + 90;
    o += `<circle cx="${cx}" cy="${cy}" r="3.5" fill="#1d1d1f"/>`;
    o += arr(cx + 60, cy + 10, cx + 60, cy - 50, BLUE, 'aB') + lab(cx + 78, cy - 34, 'Vz', BLUE, {anchor: 'start'});
    o += arr(cx + 14, cy + 62, cx + 84, cy + 62, BRN, 'aO') + lab(cx + 94, cy + 67, 'Vy', BRN, {anchor: 'start'});
    o += arc(cx, cy, 34, 200, 330, PUR, 'aP') + lab(cx - 52, cy - 22, 'Mx', PUR) + T(cx - 52, cy - 8, 'torsion', {size: 10.5, fill: PUR});
    o += axes(cx - 110, cy + 110, [46, 0], [0, -46], 'y', 'z') + T(cx - 40, cy + 114, '(x towards you)', {size: 10.5, anchor: 'start'});

    // ---- 3. Plan (from above): Mz, Vy
    X0 = 820; const px = X0, py = 150, PL = 230;
    o += title(px + PL / 2, '3 · Plan', 'looking down on the top flange');
    o += `<rect x="${px}" y="${py - 22}" width="${PL}" height="44" fill="#d9e8fb" stroke="${STEEL_D}"/><path d="M${px} ${py}H${px + PL}" stroke="${STEEL_D}" stroke-dasharray="5 4"/>`;
    o += arc(px - 4, py, 40, 135, 225, '#c27c0e', 'aO') + arc(px + PL + 4, py, 40, 45, -45, '#c27c0e', 'aO');
    o += lab(px - 40, py - 48, 'Mz', BRN) + lab(px + PL + 42, py - 48, 'Mz', BRN);
    o += arr(px + PL - 30, py + 8, px + PL - 30, py - 50, BRN, 'aO') + lab(px + PL - 50, py - 34, 'Vy', BRN);
    o += T(px + PL / 2, py + 50, 'lateral bending and shear,', {size: 11}) + T(px + PL / 2, py + 66, 'small in a grillage', {size: 11});
    o += axes(px + 8, py + 150, [46, 0], [0, -46], 'x', 'y') + T(px + 80, py + 154, '(z towards you)', {size: 10.5, anchor: 'start'});
    return o + '</svg>';
  }

  /* 3D view: girder on bearings, cut open near mid-span to show the axes and section forces. */
  function forces3d(W = 1140, H = 600) {
    const ex = [0.62, 0.36], ey = [-0.85, 0.25], ez = [0, -1], O = [235, 210];
    const P = (x, y, z) => [O[0] + x * ex[0] + y * ey[0], O[1] + x * ex[1] + y * ey[1] + z * ez[1]];
    const pts = (a) => a.map(([x, y, z]) => P(x, y, z).map((v) => v.toFixed(1)).join(' ')).join(' L');
    const poly = (a, fill, stroke = STEEL_D, sw = .8, extra = '') => `<path d="M${pts(a)}Z" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" stroke-linejoin="round"${extra}/>`;
    // box [x0,x1]x[y0,y1]x[z0,z1]: visible faces bottom-up: +z top, +y front, +x end
    const box = (x0, x1, y0, y1, z0, z1, c, o = {}) => {
      let s = '';
      if (!o.noTop) s += poly([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], c.top, c.edge);
      if (!o.noFront) s += poly([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], c.front, c.edge);
      if (!o.noEnd) s += poly([[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]], o.endFill || c.end, c.edge);
      return s;
    };
    const ST = {top: '#7fb8ff', front: '#3d8fea', end: '#1f6fcf', edge: STEEL_D};
    const CU = {top: '#7fb8ff', front: '#3d8fea', end: 'url(#cut)', edge: STEEL_D};
    const CC = {top: '#eeeae2', front: '#d9d3c7', end: '#cbc4b6', edge: CONC_D};
    const BR = {top: '#f2f2f5', front: '#c7c7cc', end: '#aeaeb2', edge: '#6e6e73'};
    const g = {bt: 110, tb: 11, wd: 120, tw: 10, tt: 90, tf: 9, sw: 230, st: 24};
    const zW0 = g.tb, zW1 = g.tb + g.wd, zTF = zW1 + g.tf, zTop = zTF + g.st;
    const girder = (x0, x1, cut) => {
      const c = cut ? CU : ST, cc = cut ? {...CC, end: 'url(#cutc)'} : CC;
      return box(x0, x1, -g.bt / 2, g.bt / 2, 0, g.tb, c)
        + box(x0, x1, -g.tw / 2, g.tw / 2, zW0, zW1, c, {noTop: true})
        + box(x0, x1, g.tw / 2, g.bt / 2, 0, g.tb, c, {noFront: true, noEnd: true})   // front half of flange top over web foot
        + box(x0, x1, -g.tt / 2, g.tt / 2, zW1, zTF, c)
        + box(x0, x1, -g.sw / 2, g.sw / 2, zTF, zTop, cc);
    };
    const L = 760, c = 360, gap = 150;
    const cutDefs = `<pattern id="cut" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="#ffd9c2"/><path d="M0 0v5" stroke="${OR}" stroke-width="1.4"/></pattern>
      <pattern id="cutc" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#f1e6d6"/><path d="M0 0v6" stroke="#b9a27f" stroke-width="1"/></pattern>`;
    const mk = (id, col) => `<marker id="${id}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5 0 10z" fill="${col}"/></marker>`;
    const COL = {N: GRN, Vz: STEEL, Vy: '#b4530a', Mx: '#8e44ad', My: RED, Mz: '#c27c0e'};
    let o = `<svg viewBox="0 0 ${W} ${H}" width="${W}" xmlns="http://www.w3.org/2000/svg"><defs>${Object.entries(COL).map(([k, v]) => mk('m' + k, v)).join('')}${mk('mK', '#1d1d1f')}${cutDefs}</defs>${arrowDefs}`;
    const A = (a, b, col, id, w = 2.4) => { const [x1, y1] = P(...a), [x2, y2] = P(...b); return `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${col}" stroke-width="${w}" marker-end="url(#${id})"/>`; };
    const ring = (f, t0, t1, col, id) => { let d = ''; for (let i = 0; i <= 24; i++) { const t = (t0 + (t1 - t0) * i / 24) * Math.PI / 180; const [x, y] = P(...f(t)); d += (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1); } return `<path d="${d}" fill="none" stroke="${col}" stroke-width="2.4" marker-end="url(#${id})"/>`; };
    const lab = (pt, t, col, o2 = {}) => { const [x, y] = P(...pt); return T(x + (o2.dx || 0), y + (o2.dy || 0), t, {fill: col, size: o2.size || 14, weight: 700, anchor: o2.anchor || 'middle'}); };

    // ground, piers and bearings
    for (const xb of [30, L - 30]) {
      o += box(xb - 34, xb + 34, -80, 80, -70, -22, {top: '#e7e3dc', front: '#d2ccc1', end: '#bdb6aa', edge: CONC_D});
      o += box(xb - 16, xb + 16, -40, 40, -22, -8, BR) + box(xb - 20, xb + 20, -46, 46, -8, 0, {top: '#3a3a3c', front: '#2c2c2e', end: '#1d1d1f', edge: '#1d1d1f'});
    }
    o += lab([30, 80, -70], 'bearing', '#6e6e73', {size: 11, dy: 18}) + lab([L - 30, 80, -70], 'bearing', '#6e6e73', {size: 11, dy: 18});
    // deflected shape (sagging) under the girder
    let d = ''; for (let i = 0; i <= 30; i++) { const x = 30 + (L - 60) * i / 30; const [sx, sy] = P(x, g.bt / 2 + 30, -34 * Math.sin(Math.PI * i / 30)); d += (i ? 'L' : 'M') + sx.toFixed(1) + ' ' + sy.toFixed(1); }
    o += `<path d="${d}" fill="none" stroke="${RED}" stroke-width="1.3" stroke-dasharray="6 4" opacity=".7"/>` + lab([L / 2 - 40, g.bt / 2 + 30, -34], 'sagging under load', RED, {size: 11, dy: 18});
    // girder: left part (cut face visible), then the right part
    o += girder(0, c, true) + girder(c + gap, L, false);
    // traffic load arrows on the deck
    for (const x of [90, 180, 270, c + gap + 60, c + gap + 150]) o += A([x, -60, zTop + 45], [x, -60, zTop + 4], '#48484a', 'mK', 1.4);
    o += lab([180, -60, zTop + 45], 'loads on the deck', '#48484a', {size: 11, dy: -8});
    // forces at the centroid of the cut face (x = c)
    const zc = 85, F = [c, 0, zc];
    o += `<circle cx="${P(...F)[0]}" cy="${P(...F)[1]}" r="4" fill="#1d1d1f"/>`;
    o += A(F, [c + 120, 0, zc], COL.N, 'mN') + lab([c + 132, 0, zc], 'N', COL.N, {dy: 5, anchor: 'start'});
    o += A([c + 40, 0, zc + 40], [c + 40, 0, zc - 70], COL.Vz, 'mVz') + lab([c + 40, 0, zc - 80], 'Vz', COL.Vz, {dy: 12});
    o += A(F, [c, 150, zc], COL.Vy, 'mVy') + lab([c, 160, zc], 'Vy', COL.Vy, {dy: 14});
    o += ring((t) => [c + 75 * Math.cos(t), 0, zc - 20 + 75 * Math.sin(t)], -70, 40, COL.My, 'mMy') + lab([c + 85, 0, zc - 60], 'My', COL.My, {dx: 10, anchor: 'start'});
    o += ring((t) => [c + 150, 70 * Math.cos(t), zc + 70 * Math.sin(t)], 200, 470, COL.Mx, 'mMx') + lab([c + 150, -70, zc + 70], 'Mx', COL.Mx, {dx: 14});
    o += `<path d="M${P(c, 0, zc)[0]} ${P(c, 0, zc)[1]}L${P(c, 0, zTop + 95)[0]} ${P(c, 0, zTop + 95)[1]}" stroke="#c27c0e" stroke-width="1" stroke-dasharray="4 3"/>` + ring((t) => [c + 40 * Math.cos(t), 40 * Math.sin(t), zTop + 80], 150, 420, COL.Mz, 'mMz') + lab([c, -45, zTop + 80], 'Mz', COL.Mz, {dx: -16});
    // axis triad
    const tx = 70, ty = 520, k = 60, ax = (v, t) => `<path d="M${tx} ${ty}l${(v[0] * k).toFixed(1)} ${(v[1] * k).toFixed(1)}" stroke="#1d1d1f" stroke-width="1.6" marker-end="url(#mK)"/>` + T(tx + v[0] * k * 1.25, ty + v[1] * k * 1.25 + 4, t, {fill: '#1d1d1f', size: 14, weight: 700});
    o += ax([0.62 / 0.72, 0.36 / 0.72], 'x') + ax([-0.4, 0.12], 'y') + ax([0, -1], 'z') + T(tx + 90, ty - 40, 'x along the span · y across the deck · z up', {anchor: 'start', size: 11});
    // legend
    const lx = 880; let ly = 70;
    o += `<rect x="${lx - 16}" y="${ly - 30}" width="250" height="300" rx="12" fill="#fff" stroke="rgba(60,60,67,.15)"/>` + T(lx, ly - 8, 'Section forces at a cut', {anchor: 'start', fill: '#1d1d1f', size: 13, weight: 700});
    for (const [k, t1, t2] of [['N', 'axial force along x', 'tension +'], ['Vz', 'vertical shear', 'used for the web'], ['Vy', 'lateral shear', 'across the deck'],
      ['My', 'main bending about y', 'sagging + (bottom in tension)'], ['Mz', 'lateral bending about z', 'small in a grillage'], ['Mx', 'torsion about x', 'twist of the girder']]) {
      ly += 42;
      o += T(lx, ly, k, {anchor: 'start', fill: COL[k], size: 15, weight: 700}) + T(lx + 40, ly - 4, t1, {anchor: 'start', fill: '#1d1d1f', size: 12}) + T(lx + 40, ly + 11, t2, {anchor: 'start', size: 10.5});
    }
    o += T(lx, ly + 40, 'Units: kN and kNm', {anchor: 'start', size: 11});
    return o + '</svg>';
  }

  return {forces3d, forceAxes, webRevision, deckSection, elevation, slabDetail, girder, fyBars, concreteCube, studWeld, hero, emptyArt, depth};
})();
