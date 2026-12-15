/* 3D view of the girder splice (v0.11): two girder segments, flange cover plates, web plates and HSFG bolts,
   built from the splice inputs, with an assembly animation. three.js r187 (MIT), vendored in ./vendor/three.
   Units: the model is built in metres (inputs are mm). x along the span, y up, z across. */
import * as THREE from './vendor/three/three.module.js';
import {OrbitControls} from './vendor/three/OrbitControls.js';
import {RoomEnvironment} from './vendor/three/RoomEnvironment.js';

const MM = 0.001;
let cur = null;           // the live viewer (only one at a time)

const STEPS = [
  [0.0, 1.6, '1 · The two girder segments are brought together, leaving a small gap at the joint'],
  [1.6, 3.4, '2 · The cover plates come in: outer and inner plates on each flange, a plate each side of the web'],
  [3.4, 7.4, '3 · HSFG bolts go through the holes, then the nuts are run on and tightened'],
  [7.4, 1e9, 'Assembled. Drag to orbit, scroll to zoom, right-drag to pan'],
];
const ease = (t) => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
const seg = (t, a, b) => ease((t - a) / Math.max(b - a, 1e-6));

const EDGE = new THREE.LineBasicMaterial({color: 0x1b2129, transparent: true, opacity: 0.55});
function box(w, h, d, mat) {
  const geo = new THREE.BoxGeometry(w, h, d), m = new THREE.Mesh(geo, mat); m.castShadow = true; m.receiveShadow = true;
  m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo), EDGE));          // crisp plate edges, as in a CAD view
  return m;
}

/* one girder segment: I-section of length L, its near end at x = x0, running away in direction dir (+1 / -1) */
function girderSeg(g, L, dir, mat) {
  const grp = new THREE.Group();
  const yb = 0, ybt = g.tb * MM, ywt = ybt + g.dw * MM;
  const add = (m, x, y, z) => { m.position.set(x, y, z); grp.add(m); };
  add(box(L, g.tb * MM, g.bb * MM, mat), dir * L / 2, yb + g.tb * MM / 2, 0);
  add(box(L, g.dw * MM, g.tw * MM, mat), dir * L / 2, ybt + g.dw * MM / 2, 0);
  add(box(L, g.tf * MM, g.bf * MM, mat), dir * L / 2, ywt + g.tf * MM / 2, 0);
  return grp;
}

/* bolts as instanced meshes: head, washer, shank, nut. Each bolt has a final matrix and a direction (unit vector,
   from head to nut). The animation moves the shank+head in along the axis, then the nut comes on from the far side. */
function boltSet(bolts, d, mats) {
  const n = bolts.length, D = d * MM;
  const head = new THREE.CylinderGeometry(D * 0.95, D * 0.95, D * 0.62, 6); head.rotateY(Math.PI / 6);
  const nut = new THREE.CylinderGeometry(D * 0.95, D * 0.95, D * 0.8, 6); nut.rotateY(Math.PI / 6);
  const washer = new THREE.CylinderGeometry(D * 1.05, D * 1.05, D * 0.16, 20);
  const shank = new THREE.CylinderGeometry(D / 2, D / 2, 1, 14);    // scaled to length per bolt
  const mk = (geo, mat) => { const m = new THREE.InstancedMesh(geo, mat, Math.max(n, 1)); m.castShadow = true; m.count = n; m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); return m; };
  const set = {heads: mk(head, mats.bolt), nuts: mk(nut, mats.bolt), washers: mk(washer, mats.washer), shanks: mk(shank, mats.bolt), bolts, D};
  set.group = new THREE.Group(); set.group.add(set.heads, set.nuts, set.washers, set.shanks);
  return set;
}
const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _up = new THREE.Vector3(0, 1, 0);
function placeBolts(set, t, t0, t1) {
  const {bolts, D} = set, n = bolts.length, span = t1 - t0;
  for (let i = 0; i < n; i++) {
    const b = bolts[i];
    const start = t0 + (span * 0.55) * (i / Math.max(n - 1, 1));          // staggered
    const fIn = seg(t, start, start + span * 0.25), fNut = seg(t, start + span * 0.2, start + span * 0.45);
    const away = (1 - fIn) * 0.35, hide = t < start ? 0 : 1;
    _q.setFromUnitVectors(_up, b.dir);
    // shank: from the head face (b.a) to beyond the nut (b.b + 0.9 D)
    const len = b.len + D * 1.1;
    _p.copy(b.dir).multiplyScalar(-away).add(b.a).addScaledVector(b.dir, len / 2);
    _s.set(hide, len * hide || 1e-6, hide);
    set.shanks.setMatrixAt(i, _m.compose(_p, _q, _s));
    _p.copy(b.dir).multiplyScalar(-away - D * 0.31).add(b.a); _s.set(hide, hide || 1e-6, hide);
    set.heads.setMatrixAt(i, _m.compose(_p, _q, _s));
    // washer and nut come on from the far side, spinning
    const nutAway = (1 - fNut) * 0.25, show = t < start + span * 0.2 ? 0 : 1;
    const qs = new THREE.Quaternion().setFromAxisAngle(b.dir, (1 - fNut) * 6 * Math.PI);
    _p.copy(b.dir).multiplyScalar(nutAway + D * 0.08).add(b.b); _s.set(show, show || 1e-6, show);
    set.washers.setMatrixAt(i, _m.compose(_p, _q, _s));
    _p.copy(b.dir).multiplyScalar(nutAway + D * 0.56).add(b.b);
    set.nuts.setMatrixAt(i, _m.compose(_p, qs.multiply(_q), _s));
  }
  for (const k of ['heads', 'nuts', 'washers', 'shanks']) set[k].instanceMatrix.needsUpdate = true;
}

/* the splice model from the inputs (all in mm). s = {g, e, pl, bd, top:{tp,wo,wi,nl,nt,pt}, bot:{...}, web:{tp,nc,nr,p,e}} */
function buildSplice(scene, s, mats) {
  const g = s.g, gap = 10;
  const lp = (f) => f ? 2 * (2 * s.e + (Math.max(1, Math.round(f.nl)) - 1) * s.pl) : 0;
  const lw = s.web ? 2 * ((Math.max(1, Math.round(s.web.nc)) - 1) * s.web.p + 2 * s.web.e) : 0;
  const L = Math.max(1500, Math.max(lp(s.top), lp(s.bot), lw) / 2 + 900);      // each segment: the plates plus some girder
  const yTop = (g.tb + g.dw) * MM, yTopOut = (g.tb + g.dw + g.tf) * MM;
  const parts = {segL: girderSeg(g, L * MM, -1, mats.girder), segR: girderSeg(g, L * MM, +1, mats.girder2), plates: [], bolts: []};
  parts.segL.position.x = -gap / 2 * MM; parts.segR.position.x = gap / 2 * MM;
  scene.add(parts.segL, parts.segR);
  const plate = (lx, ty, wz, x, y, z, from) => {
    const m = box(lx * MM, ty * MM, wz * MM, mats.plate); m.userData.final = new THREE.Vector3(x, y, z); m.userData.from = from;
    m.position.copy(m.userData.final).add(from); scene.add(m); parts.plates.push(m); return m;
  };
  const bolts = []; let skipped = 0;
  // flanges: outer plate on the outside face, two inner plates either side of the web, bolts through all three
  const flange = (f, bfl, tfl, top) => {
    if (!f) return;
    const nl = Math.max(1, Math.round(f.nl)), nt = Math.max(1, Math.round(f.nt));
    const Lp = 2 * (2 * s.e + (nl - 1) * s.pl) + gap, sg = top ? 1 : -1;
    const yFace = top ? yTopOut : 0, yIn = top ? yTop : g.tb * MM;
    const wo = Math.max(f.wo, 10), wi = Math.max(Math.min(f.wi, (bfl - g.tw) / 2 - 5), 10);
    plate(Lp, f.tp, wo, 0, yFace + sg * f.tp * MM / 2, 0, new THREE.Vector3(0, sg * 0.9, 0));
    const zi = (g.tw / 2 + 8 + wi / 2) * MM;
    for (const zs of [-1, 1]) plate(Lp, f.tp, wi, 0, yIn - sg * f.tp * MM / 2, zs * zi, new THREE.Vector3(0, -sg * 0.55, zs * 0.7));
    const ya = top ? yFace + f.tp * MM : yFace - f.tp * MM, yb = top ? yIn - f.tp * MM : yIn + f.tp * MM;
    const dir = new THREE.Vector3(0, top ? -1 : 1, 0);
    for (const side of [-1, 1]) for (let i = 0; i < nl; i++) for (let j = 0; j < nt; j++) {
      const z = (j - (nt - 1) / 2) * f.pt;
      if (Math.abs(z) < g.tw / 2 + 8 + s.bd) { skipped++; continue; }            // no bolt through the web
      const x = side * (gap / 2 + s.e + i * s.pl) * MM;
      bolts.push({a: new THREE.Vector3(x, ya, z * MM), b: new THREE.Vector3(x, yb, z * MM), dir: dir.clone(), len: Math.abs(ya - yb)});
    }
  };
  flange(s.top, g.bf, g.tf, true);
  flange(s.bot, g.bb, g.tb, false);
  // web: a plate on each face
  if (s.web) {
    const w = s.web, nc = Math.max(1, Math.round(w.nc)), nr = Math.max(1, Math.round(w.nr));
    const hp = Math.min((nr - 1) * w.p + 2 * w.e, g.dw - 20), wp = 2 * ((nc - 1) * w.p + 2 * w.e) + gap;
    const yc = (g.tb + g.dw / 2) * MM, zf = (g.tw / 2 + w.tp / 2) * MM;
    for (const zs of [-1, 1]) plate(wp, hp, w.tp, 0, yc, zs * zf, new THREE.Vector3(0, 0, zs * 0.9));
    const za = (g.tw / 2 + w.tp) * MM, dir = new THREE.Vector3(0, 0, -1);
    const y0 = yc - ((nr - 1) * w.p / 2) * MM;
    for (const side of [-1, 1]) for (let i = 0; i < nc; i++) for (let j = 0; j < nr; j++) {
      const x = side * (gap / 2 + w.e + i * w.p) * MM, y = y0 + j * w.p * MM;
      bolts.push({a: new THREE.Vector3(x, y, za), b: new THREE.Vector3(x, y, -za), dir: dir.clone(), len: 2 * za});
    }
  }
  const ord = (b) => b.dir.y < 0 ? 0 : b.dir.y === 0 ? 1 : 2;          // top flange, web, bottom flange
  bolts.sort((p, q) => ord(p) - ord(q) || p.a.x - q.a.x || p.a.y - q.a.y);
  parts.bolts = boltSet(bolts, s.bd, mats);
  scene.add(parts.bolts.group);
  parts.L = L * MM; parts.H = (g.tb + g.dw + g.tf) * MM; parts.W = Math.max(g.bf, g.bb) * MM;
  parts.count = bolts.length; parts.skipped = skipped;
  return parts;
}

function pose(parts, t) {
  const f = seg(t, STEPS[0][0], STEPS[0][1]);
  parts.segL.position.x = -0.005 - (1 - f) * 1.4; parts.segR.position.x = 0.005 + (1 - f) * 1.4;
  parts.plates.forEach((m, i) => {
    const a = STEPS[1][0] + (i / Math.max(parts.plates.length, 1)) * 1.0, k = seg(t, a, a + 0.8);
    m.position.copy(m.userData.final).addScaledVector(m.userData.from, 1 - k);
    m.visible = t >= a - 0.05;
  });
  placeBolts(parts.bolts, t, STEPS[2][0], STEPS[2][1]);
}

export function mount(el, spec, opts = {}) {
  dispose();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true}); }
  catch (e) { el.innerHTML = '<div class="mut" style="padding:20px">3D view needs WebGL, which this PC\'s graphics driver did not provide.</div>'; return null; }
  const dark = document.documentElement.classList.contains('dark');
  const W = el.clientWidth || 800, H = el.clientHeight || 460;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(W, H);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
  el.innerHTML = ''; el.appendChild(renderer.domElement);
  const cap = document.createElement('div'); cap.className = 'v3cap'; el.appendChild(cap);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(dark ? 0x1d2127 : 0xeef2f6);
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(3, 6, 4); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); 
  scene.add(sun, new THREE.HemisphereLight(0xffffff, 0x445566, 0.35));

  const mats = {
    girder: new THREE.MeshStandardMaterial({color: 0x5b6a7a, metalness: 0.45, roughness: 0.55}),
    girder2: new THREE.MeshStandardMaterial({color: 0x66768a, metalness: 0.45, roughness: 0.55}),
    plate: new THREE.MeshStandardMaterial({color: 0xc98a3c, metalness: 0.5, roughness: 0.42}),
    bolt: new THREE.MeshStandardMaterial({color: 0x3c4148, metalness: 0.85, roughness: 0.32}),
    washer: new THREE.MeshStandardMaterial({color: 0x9aa3ad, metalness: 0.9, roughness: 0.25}),
  };
  const parts = buildSplice(scene, spec, mats);
  const state0 = {};
  const R = Math.max(parts.H, parts.L) + 1;
  Object.assign(sun.shadow.camera, {left: -R, right: R, top: R, bottom: -R, near: 0.5, far: 6 * R}); sun.position.set(R * 0.8, R * 1.6, R);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.ShadowMaterial({opacity: dark ? 0.35 : 0.18}));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -((spec.bot && spec.bot.tp) || 0) * MM - 0.08; ground.receiveShadow = true; scene.add(ground);

  const cam = new THREE.PerspectiveCamera(36, W / H, 0.01, 200);
  const cy = parts.H / 2;
  state0.k = Math.max(parts.H * 1.15 + 0.8, parts.L * 1.3);
  cam.position.copy(viewPos('iso', cy, state0.k));
  const ctl = new OrbitControls(cam, renderer.domElement);
  ctl.target.set(0, cy, 0); ctl.enableDamping = true; ctl.dampingFactor = 0.08; ctl.minDistance = 0.3; ctl.maxDistance = 14; ctl.update();

  const state = Object.assign(state0, {renderer, scene, cam, ctl, parts, el, t: opts.assembled ? 99 : 0, playing: !opts.assembled, speed: 1, last: performance.now(), raf: 0, pm, cap, mats});
  cur = state;
  pose(parts, state.t);
  const ro = new ResizeObserver(() => { const w = el.clientWidth, h = el.clientHeight; if (w && h) { renderer.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); } });
  ro.observe(el); state.ro = ro;
  const loop = (now) => {
    if (!el.isConnected) { dispose(); return; }
    const dt = Math.min((now - state.last) / 1000, 0.1); state.last = now;
    if (state.playing) { state.t += dt * state.speed; pose(parts, state.t); if (state.t > STEPS[3][0] + 0.2) state.playing = false; }
    const st = STEPS.find(([a, b]) => state.t >= a && state.t < b) || STEPS[3];
    if (cap.dataset.s !== st[2]) { cap.dataset.s = st[2]; cap.textContent = st[2]; }
    ctl.update(); renderer.render(scene, cam);
    state.raf = requestAnimationFrame(loop);
  };
  state.raf = requestAnimationFrame(loop);
  return {bolts: parts.count, plates: parts.plates.length, skipped: parts.skipped};
}

export function play() { if (!cur) return; cur.t = 0; cur.playing = true; pose(cur.parts, 0); }
export function assembled() { if (!cur) return; cur.t = 99; cur.playing = false; pose(cur.parts, cur.t); }
function viewPos(v, cy, k) {
  if (v === 'side') return new THREE.Vector3(0, cy, k * 1.75);
  if (v === 'top') return new THREE.Vector3(0.001, cy + k * 1.6, 0.35 * k);
  if (v === 'under') return new THREE.Vector3(k * 0.7, -k * 0.75, k * 1.0);
  return new THREE.Vector3(k * 0.95, cy + k * 0.42, k * 1.3);
}
export function setView(v) {
  if (!cur) return; const cy = cur.parts.H / 2;
  if (v === 'close') {             // close-up of the bottom flange splice and the foot of the web plates
    cur.cam.position.set(0.55, 0.45, 0.95); cur.ctl.target.set(0, 0.12, 0); cur.ctl.update(); return;
  }
  cur.cam.position.copy(viewPos(v, cy, cur.k)); cur.ctl.target.set(0, cy, 0); cur.ctl.update();
}
export function seek(t) { if (!cur) return; cur.t = t; cur.playing = false; pose(cur.parts, t); }
export function resetView() { setView('iso'); }
export function dispose() {
  if (!cur) return;
  const s = cur; cur = null;
  cancelAnimationFrame(s.raf); if (s.ro) s.ro.disconnect();
  s.scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); });
  Object.values(s.mats).forEach((m) => m.dispose());
  if (s.scene.environment) s.scene.environment.dispose(); s.pm.dispose();
  s.ctl.dispose(); s.renderer.dispose(); if (s.renderer.domElement.parentNode) s.renderer.domElement.remove();
}

window.SCD3D = {mount, play, seek, assembled, resetView, setView, dispose, ready: true};
window.dispatchEvent(new Event('scd3d-ready'));
