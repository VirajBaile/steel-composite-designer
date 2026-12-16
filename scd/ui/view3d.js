/* 3D view of the girder splice (v0.11): two girder segments, flange cover plates, web plates and HSFG bolts,
   built from the splice inputs, with an assembly animation. three.js r187 (MIT), vendored in ./vendor/three.
   Units: the model is built in metres (inputs are mm). x along the span, y up, z across. */
import * as THREE from './vendor/three/three.module.js';
import {OrbitControls} from './vendor/three/OrbitControls.js';
import {RoomEnvironment} from './vendor/three/RoomEnvironment.js';

const MM = 0.001;
let cur = null;           // the live viewer (only one at a time)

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

/* ---------- animation: every part has a final position, a direction it flies in from and a time window ---------- */
function anim(parts, obj, from, a, b) {
  obj.userData.final = obj.position.clone(); obj.userData.from = from; obj.userData.a = a; obj.userData.b = b;
  parts.anim.push(obj); return obj;
}
function pose(parts, t) {
  parts.anim.forEach((m) => {
    const {a, b} = m.userData, k = seg(t, a, b);
    m.position.copy(m.userData.final).addScaledVector(m.userData.from, 1 - k);
    m.visible = t >= a - 0.02 && !m.userData.hidden;
  });
  parts.boltsets.forEach(([set, a, b]) => placeBolts(set, t, a, b));
}
const newParts = () => ({anim: [], boltsets: [], plates: 0, count: 0});

/* ---------- splice ---------- */
const STEPS_SPLICE = [
  [0.0, 1.6, '1 · The two girder segments are brought together, leaving a small gap at the joint'],
  [1.6, 3.4, '2 · Cover plates: one outer plate on each flange, two inner plates either side of the web, a plate each side of the web'],
  [3.4, 7.4, '3 · HSFG bolts go through the holes, then the nuts are run on and tightened'],
  [7.4, 1e9, 'Assembled. Drag to orbit, scroll to zoom, right-drag to pan'],
];
function buildSplice(scene, s, mats) {
  const g = s.g, gap = 10, parts = newParts();
  const lp = (f) => f ? 2 * (2 * s.e + (Math.max(1, Math.round(f.nl)) - 1) * s.pl) : 0;
  const lw = s.web ? 2 * ((Math.max(1, Math.round(s.web.nc)) - 1) * s.web.p + 2 * s.web.e) : 0;
  const L = Math.max(1500, Math.max(lp(s.top), lp(s.bot), lw) / 2 + 900);
  const yTop = (g.tb + g.dw) * MM, yTopOut = (g.tb + g.dw + g.tf) * MM;
  const segL = girderSeg(g, L * MM, -1, mats.girder), segR = girderSeg(g, L * MM, +1, mats.girder2);
  segL.position.x = -gap / 2 * MM; segR.position.x = gap / 2 * MM; scene.add(segL, segR);
  anim(parts, segL, new THREE.Vector3(-1.4, 0, 0), 0, 1.6); anim(parts, segR, new THREE.Vector3(1.4, 0, 0), 0, 1.6);
  const plates = [];
  const plate = (lx, ty, wz, x, y, z, from) => { const m = box(lx * MM, ty * MM, wz * MM, mats.plate); m.position.set(x, y, z); scene.add(m); plates.push([m, from]); return m; };
  const bolts = [];
  const flange = (f, top) => {
    if (!f) return;
    const nl = Math.max(1, Math.round(f.nl)), nt = Math.max(1, Math.round(f.nt)), ns = Math.ceil(nt / 2), c = s.c;
    const Lp = 2 * (2 * s.e + (nl - 1) * s.pl) + gap, sg = top ? 1 : -1;
    const yFace = top ? yTopOut : 0, yIn = top ? yTop : g.tb * MM;
    const wi = f.wi > 0 ? f.wi : (ns - 1) * f.pt + 2 * s.e;
    const wo = f.wo > 0 ? f.wo : 2 * wi + g.tw + 2 * c;
    plate(Lp, f.tp, wo, 0, yFace + sg * f.tp * MM / 2, 0, new THREE.Vector3(0, sg * 0.9, 0));
    const z0 = g.tw / 2 + c;
    for (const zs of [-1, 1]) plate(Lp, f.tp, wi, 0, yIn - sg * f.tp * MM / 2, zs * (z0 + wi / 2) * MM, new THREE.Vector3(0, -sg * 0.55, zs * 0.7));
    const ya = top ? yFace + f.tp * MM : yFace - f.tp * MM, yb = top ? yIn - f.tp * MM : yIn + f.tp * MM;
    const dir = new THREE.Vector3(0, top ? -1 : 1, 0);
    for (const side of [-1, 1]) for (let i = 0; i < nl; i++) for (const zs of [-1, 1]) for (let j = 0; j < (zs < 0 ? ns : nt - ns); j++) {
      const z = zs * (z0 + s.e + j * f.pt), x = side * (gap / 2 + s.e + i * s.pl) * MM;
      bolts.push({a: new THREE.Vector3(x, ya, z * MM), b: new THREE.Vector3(x, yb, z * MM), dir: dir.clone(), len: Math.abs(ya - yb)});
    }
  };
  flange(s.top, true); flange(s.bot, false);
  if (s.web) {
    const w = s.web, nc = Math.max(1, Math.round(w.nc)), nr = Math.max(1, Math.round(w.nr));
    const hp = Math.min((nr - 1) * w.p + 2 * w.e, g.dw - 20), wp = 2 * ((nc - 1) * w.p + 2 * w.e) + gap;
    const yc = (g.tb + g.dw / 2) * MM, zf = (g.tw / 2 + w.tp / 2) * MM;
    for (const zs of [-1, 1]) plate(wp, hp, w.tp, 0, yc, zs * zf, new THREE.Vector3(0, 0, zs * 0.9));
    const za = (g.tw / 2 + w.tp) * MM, dir = new THREE.Vector3(0, 0, -1), y0 = yc - ((nr - 1) * w.p / 2) * MM;
    for (const side of [-1, 1]) for (let i = 0; i < nc; i++) for (let j = 0; j < nr; j++) {
      const x = side * (gap / 2 + w.e + i * w.p) * MM, y = y0 + j * w.p * MM;
      bolts.push({a: new THREE.Vector3(x, y, za), b: new THREE.Vector3(x, y, -za), dir: dir.clone(), len: 2 * za});
    }
  }
  plates.forEach(([m, from], i) => { const a = 1.6 + (i / Math.max(plates.length, 1)) * 1.0; anim(parts, m, from, a, a + 0.8); });
  const ord = (b) => b.dir.y < 0 ? 0 : b.dir.y === 0 ? 1 : 2;
  bolts.sort((p, q) => ord(p) - ord(q) || p.a.x - q.a.x || p.a.y - q.a.y);
  const bs = boltSet(bolts, s.bd, mats); scene.add(bs.group); parts.boltsets.push([bs, 3.4, 7.4]);
  Object.assign(parts, {steps: STEPS_SPLICE, L: L * MM, H: (g.tb + g.dw + g.tf) * MM, W: Math.max(g.bf, g.bb) * MM,
    count: bolts.length, plates: plates.length, ground: -((s.bot && s.bot.tp) || 0) * MM - 0.08, center: new THREE.Vector3(0, 0, 0)});
  return parts;
}

/* ---------- girder end with stiffeners and studs ---------- */
const STEPS_GIRDER = [
  [0.0, 1.2, '1 · The plate girder is set on its bearing'],
  [1.2, 2.8, '2 · Bearing stiffeners in pairs over the support, both sides of the web, ground to bear on the bottom flange'],
  [2.8, 4.4, '3 · Intermediate stiffeners in pairs at spacing c, welded to the web'],
  [4.4, 6.4, '4 · Shear studs welded on the top flange: closer in the end zone, wider towards mid-span'],
  [6.4, 1e9, 'Assembled. Drag to orbit, scroll to zoom, right-drag to pan'],
];
function stud(d, h, mat) {
  const grp = new THREE.Group(), D = d * MM, H = h * MM;
  const sh = new THREE.Mesh(new THREE.CylinderGeometry(D / 2, D / 2, H - 0.6 * D, 12), mat); sh.position.y = (H - 0.6 * D) / 2; sh.castShadow = true;
  const hd = new THREE.Mesh(new THREE.CylinderGeometry(D * 0.8, D * 0.8, 0.6 * D, 14), mat); hd.position.y = H - 0.3 * D; hd.castShadow = true;
  grp.add(sh, hd); return grp;
}
function buildGirder(scene, s, mats) {
  const g = s.g, parts = newParts();
  const c = s.c > 0 ? s.c : 0, xb = 300;                         // bearing centre 300 mm from the girder end
  const L = Math.min(Math.max(c > 0 ? xb + 3 * c + 600 : 6000, 5000), 12000);
  const seg = girderSeg(g, L * MM, 1, mats.girder); scene.add(seg); anim(parts, seg, new THREE.Vector3(0, 1.0, 0), 0, 1.2);
  const pad = box(500 * MM, 60 * MM, Math.max(g.bb, 400) * MM, mats.bearing); pad.position.set(xb * MM, -30 * MM, 0); scene.add(pad);
  anim(parts, pad, new THREE.Vector3(0, -0.4, 0), 0, 0.8);
  const ybt = g.tb * MM, H = g.dw * MM, yc = ybt + H / 2;
  const pair = (x, b, t, mat, a) => {
    for (const zs of [-1, 1]) {
      const m = box(t * MM, H, b * MM, mat); m.position.set(x * MM, yc, zs * (g.tw / 2 + b / 2) * MM); scene.add(m);
      anim(parts, m, new THREE.Vector3(0, 0, zs * 0.8), a, a + 0.6); parts.plates++;
    }
  };
  const np = Math.max(1, Math.round(s.brg.np)), sp = Math.max(s.brg.t * 6, 180);
  for (let i = 0; i < np; i++) pair(xb + (i - (np - 1) / 2) * sp, s.brg.b, s.brg.t, mats.plate, 1.2 + i * 0.4);
  let k = 0;
  if (c > 0) for (let x = xb + c; x < L - 200; x += c, k++) pair(x, s.int.b, s.int.t, mats.plate2, 2.8 + k * 0.3);
  // studs
  const st = s.studs, n = Math.max(1, Math.round(st.n)), yTop = (g.tb + g.dw + g.tf) * MM;
  const zone = L / 2;
  let x = 60, i = 0;
  while (x < L - 60 && i < 400) {
    for (let j = 0; j < n; j++) {
      const z = (j - (n - 1) / 2) * st.pt, m = stud(st.d, st.h, mats.stud);
      m.position.set(x * MM, yTop, z * MM); scene.add(m); anim(parts, m, new THREE.Vector3(0, 0.6, 0), 4.4 + (x / L) * 1.6, 4.4 + (x / L) * 1.6 + 0.35);
      i++;
    }
    x += x < zone ? st.se : st.sm;
  }
  Object.assign(parts, {steps: STEPS_GIRDER, L: L * MM, H: (g.tb + g.dw + g.tf + st.h) * MM, W: Math.max(g.bf, g.bb) * MM,
    count: i, ground: -0.07, center: new THREE.Vector3(L * MM / 2, 0, 0), studs: i, stiff: k, brg: np});
  return parts;
}

/* ---------- cross frame between two girders ---------- */
const STEPS_FRAME = [
  [0.0, 1.2, '1 · Two girders at their spacing'],
  [1.2, 2.4, '2 · Full-depth connection stiffeners, welded to the web and to both flanges'],
  [2.4, 3.6, '3 · Gusset plates at the top and bottom of each stiffener'],
  [3.6, 5.2, '4 · Chords and diagonals (two angles back to back) come in'],
  [5.2, 8.2, '5 · Bolts through the angles and gussets'],
  [8.2, 1e9, 'Assembled. Drag to orbit, scroll to zoom, right-drag to pan'],
];
/* two equal angles back to back along P→Q, the gusset plane x = xg between them */
function doubleAngle(P, Q, b, t, gt, xg, mat) {
  const grp = new THREE.Group(), L = P.distanceTo(Q), B = b * MM, T = t * MM, G = gt * MM;
  for (const ws of [-1, 1]) {
    const flat = box(L, B, T, mat); flat.position.set(0, 0, ws * (G / 2 + T / 2));
    const out = box(L, T, B, mat); out.position.set(0, -B / 2 + T / 2, ws * (G / 2 + B / 2));
    grp.add(flat, out);
  }
  // local x along the member, local z normal to the frame plane (world x)
  const u = Q.clone().sub(P).normalize(), w = new THREE.Vector3(1, 0, 0), v = new THREE.Vector3().crossVectors(w, u);
  grp.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, w));
  grp.position.copy(P).add(Q).multiplyScalar(0.5); grp.position.x = xg;
  return grp;
}
function buildFrame(scene, s, mats) {
  const g = s.g, parts = newParts(), S = s.spacing, len = 1600;
  const zA = -S / 2, zB = S / 2, yTopU = (g.tb + g.dw) * MM, yBotU = g.tb * MM;
  for (const [z, mat, dz] of [[zA, mats.girder, -1], [zB, mats.girder2, 1]]) {
    const seg = girderSeg(g, len * MM, 1, mat); seg.position.set(-len / 2 * MM, 0, z * MM); scene.add(seg);
    anim(parts, seg, new THREE.Vector3(0, 0, dz * 0.8), 0, 1.2);
  }
  // connection stiffeners, both sides of each web, full depth
  const cs = s.cs, xs = 0;
  for (const z of [zA, zB]) for (const zs of [-1, 1]) {
    const m = box(cs.t * MM, g.dw * MM, cs.b * MM, mats.plate2); m.position.set(xs, yBotU + g.dw * MM / 2, (z + zs * (g.tw / 2 + cs.b / 2)) * MM); scene.add(m);
    anim(parts, m, new THREE.Vector3(0, 0, zs * 0.6), 1.2, 1.9); parts.plates++;
  }
  // work points, gussets and members in the plane just beside the stiffener (bolted lap) or in it (welded)
  const welded = s.type === 2, gt = s.gt, xg = welded ? 0 : (cs.t / 2 + gt / 2) * MM;
  const h = Math.min(s.h, g.dw - 300), yt = yBotU + (g.dw / 2 + h / 2) * MM, yb = yBotU + (g.dw / 2 - h / 2) * MM;
  const gw = 420, gh = 340;
  const inner = (z, sgn) => z + sgn * (g.tw / 2 + (welded ? cs.b : 10));      // gusset edge nearest the web
  const gus = (z, sgn, y) => {
    const m = box(gt * MM, gh * MM, gw * MM, mats.plate); m.position.set(xg, y, (inner(z, sgn) + sgn * gw / 2) * MM); scene.add(m);
    anim(parts, m, new THREE.Vector3(0.5, 0, 0), 2.4 + parts.plates * 0.04, 3.0 + parts.plates * 0.04); parts.plates++;
    return m;
  };
  for (const [z, sgn] of [[zA, 1], [zB, -1]]) { gus(z, sgn, yt - gh / 2 * MM + 40 * MM); gus(z, sgn, yb + gh / 2 * MM - 40 * MM); }
  const k = s.type === 3, zL = (inner(zA, 1) + (welded ? 40 : cs.b - 10)) * MM, zR = (inner(zB, -1) - (welded ? 40 : cs.b - 10)) * MM;
  if (k) { const m = box(gt * MM, 360 * MM, 520 * MM, mats.plate); m.position.set(xg, yb + 120 * MM, 0); scene.add(m); anim(parts, m, new THREE.Vector3(0.5, 0, 0), 3.0, 3.6); parts.plates++; }
  const V = (z, y) => new THREE.Vector3(0, y, z);
  const trim = 0.1, dy = (s.ab + 70) * MM;                     // diagonals land on the gusset clear of the chord angles
  const members = [[V(zL, yt), V(zR, yt)], [V(zL, yb), V(zR, yb)]];
  if (k) members.push([V(zL, yt - dy), V(0, yb + dy)], [V(zR, yt - dy), V(0, yb + dy)]);
  else members.push([V(zL, yb + dy), V(zR, yt - dy)], [V(zL, yt - dy), V(zR, yb + dy)]);
  const bolts = [], d = s.bd, pitch = 2.5 * d + 5, nb = Math.max(1, Math.round(s.nbolts));
  members.forEach(([P, Q], i) => {
    const u = Q.clone().sub(P).normalize(), P2 = P.clone().addScaledVector(u, trim), Q2 = Q.clone().addScaledVector(u, -trim);
    const m = doubleAngle(P2, Q2, s.ab, s.at, gt, xg, mats.angle); scene.add(m);
    anim(parts, m, new THREE.Vector3(1.2, 0.3, 0), 3.6 + i * 0.35, 4.3 + i * 0.35);
    // bolts in line at each end, through both angles and the gusset (along x)
    for (const [E, sg] of [[P2, 1], [Q2, -1]]) for (let j = 0; j < nb; j++) {
      const c = E.clone().addScaledVector(u, sg * (0.04 + j * pitch * MM)); const half = (gt / 2 + s.at) * MM;
      bolts.push({a: new THREE.Vector3(xg + half, c.y, c.z), b: new THREE.Vector3(xg - half, c.y, c.z), dir: new THREE.Vector3(-1, 0, 0), len: 2 * half});
    }
  });
  if (!welded) for (const z of [zA, zB]) for (const y of [yt - 0.11, yb + 0.11]) for (let j = 0; j < 2; j++) for (let r = 0; r < 2; r++) {   // gusset to stiffener
    const zz = (z + Math.sign(-z) * (g.tw / 2 + 30 + r * 55)) * MM, yy = y + (j - 0.5) * 0.1, half = (cs.t / 2 + gt) * MM;
    bolts.push({a: new THREE.Vector3(half, yy, zz), b: new THREE.Vector3(-cs.t / 2 * MM, yy, zz), dir: new THREE.Vector3(-1, 0, 0), len: half + cs.t / 2 * MM});
  }
  const bs = boltSet(bolts, d, mats); scene.add(bs.group); parts.boltsets.push([bs, 5.2, 8.2]);
  Object.assign(parts, {steps: STEPS_FRAME, L: Math.max(S * MM, len * MM), H: (g.tb + g.dw + g.tf) * MM, W: S * MM, count: bolts.length,
    ground: -0.07, center: new THREE.Vector3(0, 0, 0), members: members.length});
  return parts;
}

/* ---------- whole bridge (v0.13): girders by zone and taper, splices, cross frames, end diaphragms, bearings,
   stiffeners, seismic stoppers and the deck, laid out from Module 1. For understanding only. ---------- */
const STEPS_BRIDGE = [
  [0.0, 1.4, '1 · Pier caps and bearings'],
  [1.4, 4.2, '2 · Girder pieces are lifted in, span by span'],
  [4.2, 5.6, '3 · Field splices bolted up'],
  [5.6, 7.4, '4 · End diaphragms and intermediate cross frames'],
  [7.4, 8.6, '5 · Stiffeners and seismic stoppers'],
  [8.6, 10.0, '6 · Deck slab (shown see-through)'],
  [10.0, 1e9, 'Assembled. Drag to orbit, scroll to zoom, right-drag to pan. Tick the boxes to show or hide parts'],
];
function label(text, scale = 1) {
  const c = document.createElement('canvas'), x = c.getContext('2d'); c.width = 256; c.height = 96;
  x.font = 'bold 54px Century Gothic, Segoe UI, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
  x.fillStyle = 'rgba(20,24,30,0.72)'; x.beginPath(); x.roundRect(8, 10, 240, 76, 18); x.fill();
  x.fillStyle = '#ffffff'; x.fillText(text, 128, 50);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({map: tex, depthTest: false, transparent: true, sizeAttenuation: false}));
  s.scale.set(0.075, 0.028, 1); s.renderOrder = 10; return s;
}
const _X = new THREE.Vector3(1, 0, 0);
/* a box from A to B (centre line), cross-section h (up) x w (across) */
const barE = (...a) => bar(...a);
function bar(A, B, h, w, mat, edges = true) {
  const L = A.distanceTo(B), m = edges ? box(L, h, w, mat) : new THREE.Mesh(new THREE.BoxGeometry(L, h, w), mat);
  m.castShadow = true; m.position.copy(A).add(B).multiplyScalar(0.5);
  const u = B.clone().sub(A).normalize(), hz = new THREE.Vector3(u.x, 0, u.z).normalize();
  m.quaternion.setFromUnitVectors(_X, hz);                                   // heading in plan
  if (Math.abs(u.y) > 1e-6) m.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3().crossVectors(hz, u).normalize(), hz.angleTo(u)));
  return m;
}
/* seismic stopper (arrestor) built from steel plates, as drawing 02 (R0) Detail 1 / Detail 5. Local axes: x from the
   end plate face (x = 0, facing the pedestal) along the stopper, y down from the flange (y = 0) to -d, z across width b.
   25 end plate, central plate tw on the stopper axis, bottom plate flat for `flat` then sloping up to the flange at L,
   nst horizontal stiffener plates at equal spacing between the end plate and the sloping plate. All sizes in mm. */
function stopperBox(o, mat) {
  const grp = new THREE.Group(), L = o.L * MM, F = o.flat * MM, D = o.d * MM, B = o.b * MM, te = o.te * MM, tp = o.tp * MM;
  const add = (m) => { m.castShadow = true; grp.add(m); return m; };
  add(box(L, tp, B, mat)).position.set(L / 2, -tp / 2, 0);                                 // 20 top plate against the flange
  add(box(te, D, B, mat)).position.set(te / 2, -D / 2, 0);                                 // 25 end plate
  const sh = new THREE.Shape(); sh.moveTo(te, 0); sh.lineTo(L, 0); sh.lineTo(F, -D + tp); sh.lineTo(te, -D + tp); sh.closePath();
  const geo = new THREE.ExtrudeGeometry(sh, {depth: o.tw * MM, bevelEnabled: false});
  const web = add(new THREE.Mesh(geo, mat)); web.position.z = -o.tw * MM / 2; web.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo), EDGE));
  add(bar(new THREE.Vector3(te, -D + tp / 2, 0), new THREE.Vector3(F, -D + tp / 2, 0), tp, B, mat));   // flat bottom plate
  add(bar(new THREE.Vector3(F, -D + tp / 2, 0), new THREE.Vector3(L, -tp / 2, 0), tp, B, mat));        // sloping plate
  for (let j = 1; j <= o.nst; j++) {                                                         // horizontal stiffeners
    const h = (D - tp) * j / (o.nst + 1), xs = L - (L - F) * h / (D - tp / 2);
    add(bar(new THREE.Vector3(te, -h, 0), new THREE.Vector3(xs - tp, -h, 0), o.tst * MM, B, mat));
  }
  return grp;
}
function buildBridge(scene, s, mats) {
  const parts = newParts(), n = s.n, S = s.spacing, plan = s.plan, Lg = plan.length;
  const curved = s.alignment === 'curved' && s.radius > 0, R = s.radius;
  const ys = plan.girders.map((g) => g.y);
  const secs = s.sections, names = Object.keys(secs), first = secs[names[0]];
  const Dmax = Math.max(...Object.values(secs).map((g) => g.tb + g.dw + g.tf));
  const yTop = Dmax * MM;                                            // girder tops level, bottoms follow the depth
  // plan position of a point x along G1, y across (mm) -> world X, Z (m) and heading
  const P = (x, y) => {
    if (!curved) return {X: x * MM, Z: y * MM, a: 0};
    const r = R - y, f = x / R; return {X: r * Math.sin(f) * MM, Z: (R - r * Math.cos(f)) * MM, a: f};
  };
  const V = (x, y, up) => { const p = P(x, y); return new THREE.Vector3(p.X, up, p.Z); };
  const lerp = (a, b, t) => a + (b - a) * t;
  const secAt = (x) => {                                             // section dims at x (tapers interpolate)
    const z = plan.zones.find((q) => x >= q.x0 - 1e-6 && x <= q.x1 + 1e-6) || (x < 0 ? plan.zones[0] : plan.zones[plan.zones.length - 1]);
    if (z.kind === 'section') return secs[z.section] || first;
    const a = secs[z.from] || first, b = secs[z.to] || first, t = (x - z.x0) / Math.max(z.x1 - z.x0, 1);
    return Object.fromEntries(Object.keys(a).map((k) => [k, lerp(a[k], b[k], t)]));
  };
  const skewAt = () => 0;                                          // supports square to the girders (no skew)
  const supX = (k, y) => plan.supports[k] - y * Math.tan(skewAt(k) * Math.PI / 180);   // support line at girder offset y
  const G = {}; ['girders', 'studs', 'splices', 'bolts', 'frames', 'diaphragms', 'stiffeners', 'bearings', 'lstop', 'tstop', 'pedestals', 'deck', 'piers', 'labels'].forEach((k) => { G[k] = new THREE.Group(); G[k].name = k; scene.add(G[k]); });
  const deckMat = new THREE.MeshStandardMaterial({color: 0xb9bec4, roughness: 0.9, metalness: 0, transparent: true, opacity: 0.5, depthWrite: false});
  const conc = new THREE.MeshStandardMaterial({color: 0xa9adb2, roughness: 0.95, metalness: 0});
  const pedMat = new THREE.MeshStandardMaterial({color: 0xcfc6b4, roughness: 0.95, metalness: 0});
  mats.deck = deckMat; mats.conc = conc;
  // colour per component (Viraj, v0.13.5): girder zones by section, tapers, and each other component its own colour
  const M = (hex, o = {}) => new THREE.MeshStandardMaterial(Object.assign({color: hex, metalness: 0.35, roughness: 0.55}, o));
  const ZONE_COLS = [0x4f7cac, 0x3fa37a, 0xc0606e, 0x5aa6b8, 0x9b8b4a, 0x6d6f9e];
  const secMat = {}, legend = [];
  [...new Set(plan.zones.filter((z) => z.kind === 'section').map((z) => z.section))].forEach((nm, i) => {
    const hex = ZONE_COLS[i % ZONE_COLS.length]; secMat[nm] = M(hex); mats['sec_' + i] = secMat[nm]; legend.push([`Girder, ${nm} section`, hex]);
  });
  const C = {bolt: 0x2a2d31, taper: 0x9b6fd1, splice: 0xe8632b, frame: 0x2f3a46, diaph: 0x8a5a3c, cs: 0xd9c23a, brg: 0xf2e6a0, vst: 0x8cc63f, long: 0x2bb5c9, bearing: 0x1d1f22, stopper: 0xb23b3b, pier: 0xa9adb2, ped: 0xcfc6b4};
  const cm = {}; Object.entries(C).forEach(([k, hex]) => { cm[k] = k === 'pier' ? conc : M(hex); mats['c_' + k] = cm[k]; });
  if (plan.zones.some((z) => z.kind === 'taper')) legend.push(['Girder, taper', C.taper]);
  legend.push(['Shear studs', 0xa7adb4], ['Splice plates', C.splice], ['Bolts (HSFG)', C.bolt], ['Cross frames', C.frame], ['End diaphragms', C.diaph], ['Connection stiffeners', C.cs], ['Bearing stiffeners', C.brg],
    ['Vertical stiffeners', C.vst], ...(s.long.n > 0 ? [['Longitudinal stiffeners', C.long]] : []), ['Bearings', C.bearing], ['Seismic stoppers (steel)', C.stopper], ['Pedestals (RCC)', C.ped], ['Pier caps', C.pier], ['Deck slab (when ticked)', 0xb9bec4]);
  const boltPts = [];                                               // {p: centre, n: axis unit vector, L: grip} for every bolt
  const boltAt = (p, nrm, L) => boltPts.push({p, n: nrm, L});
  const zoneMat = (x) => { const z = plan.zones.find((q) => x >= q.x0 - 1e-6 && x <= q.x1 + 1e-6) || plan.zones[x < 0 ? 0 : plan.zones.length - 1];
    return z.kind === 'taper' ? cm.taper : (secMat[z.section] || mats.girder); };
  let nPieces = 0;
  // ----- girders: pieces between zone ends, tapers (in steps) and splices
  plan.girders.forEach((gd, i) => {
    const y = gd.y, brk = new Set([gd.x0, gd.x1, ...s.splices.map((q) => q.x)]);
    plan.zones.forEach((z) => { brk.add(z.x0); brk.add(z.x1); if (z.kind === 'taper') for (let k = 1; k < 3; k++) brk.add(lerp(z.x0, z.x1, k / 3)); });
    let xs = [...brk].filter((x) => x >= gd.x0 - 1e-6 && x <= gd.x1 + 1e-6).sort((a, b) => a - b);
    if (curved) { const more = []; for (let k = 0; k < xs.length - 1; k++) { const m = Math.ceil((xs[k + 1] - xs[k]) / 3000); for (let j = 1; j < m; j++) more.push(lerp(xs[k], xs[k + 1], j / m)); } xs = [...xs, ...more].sort((a, b) => a - b); }
    const gap = 5;                                                   // at a splice the pieces stop short
    for (let k = 0; k < xs.length - 1; k++) {
      let a = xs[k], b = xs[k + 1]; if (b - a < 1) continue;
      if (s.splices.some((q) => Math.abs(q.x - a) < 1e-3)) a += gap; if (s.splices.some((q) => Math.abs(q.x - b) < 1e-3)) b -= gap;
      const g = secAt((a + b) / 2), D = (g.tb + g.dw + g.tf) * MM, yb = yTop - D;
      const pc = new THREE.Group();                                  // tapers keep their edge lines (v0.13.2: without them it looked like a gap)
      const A = (up) => V(a, y, up), B = (up) => V(b, y, up);
      const zm = zoneMat((a + b) / 2);
      pc.add(bar(A(yb + g.tb * MM / 2), B(yb + g.tb * MM / 2), g.tb * MM, g.bb * MM, zm));
      pc.add(bar(A(yb + (g.tb + g.dw / 2) * MM), B(yb + (g.tb + g.dw / 2) * MM), g.dw * MM, g.tw * MM, zm));
      pc.add(bar(A(yTop - g.tf * MM / 2), B(yTop - g.tf * MM / 2), g.tf * MM, g.bf * MM, zm));
      if (s.long.n > 0) for (let j = 0; j < s.long.n; j++) {         // longitudinal web stiffeners, one side of the web
        const yl = yTop - (g.tf + g.dw * s.long.pos * (j + 1)) * MM, off = (g.tw / 2 + s.long.b / 2) * MM;
        const h = P((a + b) / 2, y), nz = new THREE.Vector3(-Math.sin(h.a), 0, Math.cos(h.a)).multiplyScalar(off);
        pc.add(bar(A(yl).add(nz), B(yl).add(nz), s.long.t * MM, s.long.b * MM, cm.long));
      }
      G.girders.add(pc); nPieces++;
      // erection: pieces of each span come in from above, start end first
      const t0 = 1.4 + 2.4 * ((a - gd.x0) / Math.max(gd.length, 1)) + 0.25 * (i / Math.max(n - 1, 1));
      anim(parts, pc, new THREE.Vector3(0, 4, 0), t0, t0 + 0.5);
      // deck strip over this piece
      const wL = i === 0 ? s.cantilever : S / 2, wR = i === n - 1 ? s.cantilever : S / 2, yc = y + (wR - wL) / 2;
      const ext = Math.max(0, (s.bearing_to_ej || 0) - (s.bearing_to_end || 0));   // deck runs to the expansion joints, past the girder ends
      const da = k === 0 ? a - ext : a, db = k === xs.length - 2 ? b + ext : b;
      const dk = bar(V(da, yc, yTop + s.slab_t * MM / 2), V(db, yc, yTop + s.slab_t * MM / 2), s.slab_t * MM, (wL + wR) * MM, deckMat, false);
      dk.castShadow = false; G.deck.add(dk); anim(parts, dk, new THREE.Vector3(0, 2, 0), 8.6 + 0.8 * (a / Lg), 9.2 + 0.8 * (a / Lg));
    }
    if (i === 0 || i === n - 1 || (n > 6 && i === Math.floor((n - 1) / 2))) { const lb = label('G' + (i + 1)); lb.position.copy(V(gd.x0 - 1800, y, yTop + 0.4)); G.labels.add(lb); }   // G1, middle and last only (v0.13.2)
  });
  // ----- shear studs on every top flange (Viraj v0.17: shown from the start). End-zone pitch over the outer
  // quarters of each girder (end and Splice I zones), mid pitch between; none under the splice cover plates.
  if (s.studs && s.studs.n > 0) {
    const st = s.studs, D = st.d * MM, H = st.h * MM, nr = Math.max(1, Math.round(st.n)), smat = mats.stud || M(0xa7adb4, {metalness: 0.85, roughness: 0.3});
    const xs = [];
    plan.girders.forEach((gd) => {
      const q = gd.length / 4;
      for (let x = gd.x0 + st.s_end / 2; x < gd.x1; ) {
        const off = x - gd.x0;
        if (!s.splices.some((sp) => Math.abs(sp.x - x) < Math.max(sp.top.L || 0, 300) / 2 + 50)) xs.push([gd.y, x]);
        x += (off < q || gd.x1 - x < q) ? st.s_end : st.s_mid;
      }
    });
    const cnt = xs.length * nr;
    const shank = new THREE.InstancedMesh(new THREE.CylinderGeometry(D / 2, D / 2, H - 0.6 * D, 8), smat, cnt);
    const head = new THREE.InstancedMesh(new THREE.CylinderGeometry(D * 0.8, D * 0.8, 0.6 * D, 10), smat, cnt);
    const m4 = new THREE.Matrix4(), q4 = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), up = new THREE.Vector3(0, 1, 0);
    let k = 0;
    xs.forEach(([y, x]) => {
      const h = P(x, y); q4.setFromAxisAngle(up, -h.a);
      for (let j = 0; j < nr; j++) {
        const yy = y + (j - (nr - 1) / 2) * st.pt;
        const b = V(x, yy, yTop);
        m4.compose(new THREE.Vector3(b.x, yTop + (H - 0.6 * D) / 2, b.z), q4, one); shank.setMatrixAt(k, m4);
        m4.compose(new THREE.Vector3(b.x, yTop + H - 0.3 * D, b.z), q4, one); head.setMatrixAt(k, m4); k++;
      }
    });
    G.studs.add(shank, head); parts.studs = cnt;
    anim(parts, G.studs, new THREE.Vector3(0, 1.5, 0), 4.6, 5.4);
  }
  // ----- splices: outer plate + two inner plates on each flange, a plate each side of the web
  s.splices.forEach((q, si) => {
    plan.girders.forEach((gd) => {
      if (q.x <= gd.x0 || q.x >= gd.x1) return;
      const y = gd.y, g = secAt(q.x), D = (g.tb + g.dw + g.tf) * MM, yb = yTop - D, h = P(q.x, y);
      const nz = new THREE.Vector3(-Math.sin(h.a), 0, Math.cos(h.a));
      const grp = new THREE.Group();
      const plate = (L, up, w, t, off) => { const c = V(q.x, y, up).addScaledVector(nz, off * MM); const d = new THREE.Vector3(Math.cos(h.a), 0, Math.sin(h.a)).multiplyScalar(L * MM / 2);
        grp.add(bar(c.clone().sub(d), c.clone().add(d), t * MM, w * MM, cm.splice)); };
      plate(q.top.L, yTop + q.top.tp * MM / 2, q.top.wo, q.top.tp, 0);
      plate(q.bot.L, yb - q.bot.tp * MM / 2, q.bot.wo, q.bot.tp, 0);
      for (const sg of [-1, 1]) {
        const ci = s.splices[si] && (g.tw / 2 + 10 + q.top.wi / 2);
        plate(q.top.L, yTop - (g.tf + q.top.tp / 2) * MM, q.top.wi, q.top.tp, sg * ci);
        plate(q.bot.L, yb + (g.tb + q.bot.tp / 2) * MM, q.bot.wi, q.bot.tp, sg * (g.tw / 2 + 10 + q.bot.wi / 2));
        const wc = V(q.x, y, yb + (g.tb + g.dw / 2) * MM).addScaledVector(nz, sg * (g.tw / 2 + q.web.tp / 2) * MM), dd = new THREE.Vector3(Math.cos(h.a), 0, Math.sin(h.a)).multiplyScalar(q.web.L * MM / 2);
        const wp = bar(wc.clone().sub(dd), wc.clone().add(dd), Math.min(q.web.h, g.dw - 60) * MM, q.web.tp * MM, cm.splice); grp.add(wp);
      }
      // bolts: flange bolts vertical through outer + flange + inner plates; web bolts through both web plates
      const bt = q.bolts, tx = new THREE.Vector3(Math.cos(h.a), 0, Math.sin(h.a)), up = new THREE.Vector3(0, 1, 0);
      if (bt) {
        for (const [side, fl, yc, tpl, tfl] of [['top', bt.top, yTop - g.tf * MM / 2, q.top.tp, g.tf], ['bot', bt.bot, yb + g.tb * MM / 2, q.bot.tp, g.tb]])
          for (const sx of [-1, 1]) for (let i = 0; i < fl.nl; i++) for (const sz of [-1, 1]) for (let j = 0; j < fl.per_side; j++) {
            const xo = sx * (5 + bt.e + i * bt.pl), zo = sz * (g.tw / 2 + bt.c + bt.e + j * fl.pt);
            boltAt(V(q.x, y, yc).addScaledVector(tx, xo * MM).addScaledVector(nz, zo * MM), up, (tfl + 2 * tpl) * MM);
          }
        const w = bt.web, ym = yb + (g.tb + g.dw / 2) * MM;
        for (const sx of [-1, 1]) for (let i = 0; i < w.nc; i++) for (let j = 0; j < w.nr; j++) {
          const xo = sx * (5 + w.e + i * w.p), yo = ((w.nr - 1) / 2 - j) * w.p;
          if (Math.abs(yo) > g.dw / 2 - 40) continue;
          boltAt(V(q.x, y, ym + yo * MM).addScaledVector(tx, xo * MM), nz, (g.tw + 2 * q.web.tp) * MM);
        }
      }
      G.splices.add(grp); parts.plates += 8;
      anim(parts, grp, new THREE.Vector3(0, 0, 1.2), 4.2 + 1.0 * (si / Math.max(s.splices.length, 1)), 4.7 + 1.0 * (si / Math.max(s.splices.length, 1)));
    });
    const lb = label(`Splice-${q.type}`, Math.max(1, Lg / 40000)); lb.position.copy(V(q.x, ys[n - 1] + 1500, yTop + 0.7)); G.labels.add(lb);   // on the near side, over the splice in elevation
  });
  // ----- an X frame (or K) between two points on adjacent girders, at depth h about the girder mid-depth
  let nFrames = 0;
  const frame = (x1, y1, x2, y2, grp, t0) => {
    const g1 = secAt(x1), g2 = secAt(x2), d1 = Math.min(s.br.h, g1.dw - 300) * MM, d2 = Math.min(s.br.h, g2.dw - 300) * MM;
    const m1 = yTop - (g1.tf + g1.dw / 2) * MM, m2 = yTop - (g2.tf + g2.dw / 2) * MM, sz = s.br.ab * MM;
    const a = P(x1, y1), b = P(x2, y2), u = new THREE.Vector3(b.X - a.X, 0, b.Z - a.Z).normalize(), tw = 0.15;
    const A = (up) => new THREE.Vector3(a.X, up, a.Z).addScaledVector(u, tw), B = (up) => new THREE.Vector3(b.X, up, b.Z).addScaledVector(u, -tw);
    const f = new THREE.Group(), T1 = m1 + d1 / 2, B1 = m1 - d1 / 2, T2 = m2 + d2 / 2, B2 = m2 - d2 / 2;
    f.add(bar(A(T1), B(T2), sz, sz, cm.frame), bar(A(B1), B(B2), sz, sz, cm.frame));
    if (s.br.type === 3) { const M = A(B1).add(B(B2)).multiplyScalar(0.5); f.add(bar(A(T1), M, sz, sz, cm.frame), bar(B(T2), M, sz, sz, cm.frame)); }
    else f.add(bar(A(B1), B(T2), sz, sz, cm.frame), bar(A(T1), B(B2), sz, sz, cm.frame));
    grp.add(f); nFrames++; anim(parts, f, new THREE.Vector3(0, 2.5, 0), t0, t0 + 0.45);
  };
  // connection stiffener pair (full depth) at x on girder y
  const csMat = cm.cs, stiffPairs = [];
  const stiffPair = (x, y, b, t, list) => list.push({x, y, b, t});
  s.bracing_x.forEach((x, k) => {
    for (let i = 0; i < n - 1; i++) frame(x, ys[i], x, ys[i + 1], G.frames, 5.6 + 1.6 * (k / Math.max(s.bracing_x.length, 1)) + 0.1 * (i / n));
    ys.forEach((y) => stiffPair(x, y, s.stiff.cs_b, s.stiff.cs_t, stiffPairs));
  });
  // ----- supports: end diaphragms, bearings, bearing stiffeners, pier caps, stoppers
  const brgStiff = [];
  plan.supports.forEach((_, k) => {
    const isEnd = k === 0 || k === plan.supports.length - 1;
    const xg = ys.map((y) => supX(k, y));
    for (let i = 0; i < n - 1; i++) {
      if (s.end_diaphragm === 'frame' || !isEnd) { frame(xg[i], ys[i], xg[i + 1], ys[i + 1], G.diaphragms, 5.6 + 0.1 * i); continue; }
      const a = P(xg[i], ys[i]), b = P(xg[i + 1], ys[i + 1]), u = new THREE.Vector3(b.X - a.X, 0, b.Z - a.Z).normalize();
      const g = secAt(xg[i]), c = s.cg, bs = s.bearings_under === 'girders' ? s.stiff.brg_b : 0, off = (g.tw / 2 + bs + 10) * MM;   // web stops 10 mm clear of the bearing stiffener
      const Dg = s.bearings_under === 'diaphragm' ? (g.tb + g.dw + g.tf) : c.D, top = yTop, bot = yTop - Dg * MM;
      const A = (up) => new THREE.Vector3(a.X, up, a.Z).addScaledVector(u, off), B = (up) => new THREE.Vector3(b.X, up, b.Z).addScaledVector(u, -off);
      const dg = new THREE.Group();
      dg.add(bar(A(top - c.tt * MM / 2), B(top - c.tt * MM / 2), c.tt * MM, c.bt * MM, cm.diaph));
      dg.add(bar(A((top + bot) / 2), B((top + bot) / 2), (Dg - c.tt - c.tb) * MM, c.tw * MM, cm.diaph));
      dg.add(bar(A(bot + c.tb * MM / 2), B(bot + c.tb * MM / 2), c.tb * MM, c.bb * MM, cm.diaph));
      // bolted splice: a plate each side of the diaphragm web, lapping the bearing stiffener (Viraj, v0.13.7)
      if (bs > 0) {
        const tn = new THREE.Vector3(-u.z, 0, u.x), tp = 12, e = 40, p = 75, nc = 2, hw = (Dg - c.tt - c.tb - 60);
        const nr = Math.max(2, Math.floor((hw - 2 * e) / p) + 1), wpl = 2 * (2 * e + (nc - 1) * p) + 10, hpl = (nr - 1) * p + 2 * e, ym = (top + bot) / 2;
        for (const [base, du] of [[new THREE.Vector3(a.X, 0, a.Z).addScaledVector(u, (g.tw / 2 + bs + 5) * MM), 1], [new THREE.Vector3(b.X, 0, b.Z).addScaledVector(u, -(g.tw / 2 + bs + 5) * MM), -1]]) {
          for (const sd of [-1, 1]) {
            const cpos = base.clone().setY(ym).addScaledVector(tn, sd * (c.tw / 2 + tp / 2) * MM), hu = u.clone().multiplyScalar(wpl / 2 * MM);
            dg.add(bar(cpos.clone().sub(hu), cpos.clone().add(hu), hpl * MM, tp * MM, cm.splice));
          }
          for (const su of [-1, 1]) for (let ci = 0; ci < nc; ci++) for (let rj = 0; rj < nr; rj++) {
            const uo = su * (5 + e + ci * p), yo = ((nr - 1) / 2 - rj) * p;
            boltAt(base.clone().setY(ym + yo * MM).addScaledVector(u, uo * MM), tn, (c.tw + 2 * tp) * MM);
          }
        }
      }
      G.diaphragms.add(dg); anim(parts, dg, new THREE.Vector3(0, 2.5, 0), 5.6 + 0.12 * i, 6.1 + 0.12 * i);
    }
    // bearings
    const pts = [];
    if (s.bearings_under === 'girders') {
      const nb = Math.min(s.n_bearings, n);
      const idx = nb >= n ? ys.map((_, i) => i) : Array.from({length: nb}, (_, j) => Math.round(nb === 1 ? (n - 1) / 2 : j * (n - 1) / (nb - 1)));
      idx.forEach((i) => { const g = secAt(xg[i]); pts.push({x: xg[i], y: ys[i], top: yTop - (g.tb + g.dw + g.tf) * MM}); for (let p = 0; p < s.stiff.pairs; p++) brgStiff.push({x: xg[i] + (p - (s.stiff.pairs - 1) / 2) * 250, y: ys[i], b: s.stiff.brg_b, t: s.stiff.brg_t}); });
    } else {
      const span = ys[n - 1] - ys[0], nb = Math.max(1, s.n_bearings);
      for (let j = 0; j < nb; j++) { const y = nb === 1 ? span / 2 : (j + 0.5) * span / nb; const x = plan.supports[k] - y * Math.tan(skewAt(k) * Math.PI / 180), g = secAt(x); pts.push({x, y, top: yTop - (g.tb + g.dw + g.tf) * MM}); }
    }
    const hb = 0.17, hp = 0.23, wp = 0.9;                              // bearing 170 high on a 900 x 900 x 230 RCC pedestal (scaled off drawing 02 Detail 1, placeholder)
    const capTop = Math.min(...pts.map((q) => q.top)) - hb - hp;
    pts.forEach((q) => { const m = box(0.6, hb, 0.6, cm.bearing); m.position.copy(V(q.x, q.y, q.top - hb / 2)); m.rotation.y = -P(q.x, q.y).a; G.bearings.add(m); anim(parts, m, new THREE.Vector3(0, -1.5, 0), 0.6, 1.3);
      const pd = box(wp, q.top - hb - capTop, wp, pedMat); pd.position.copy(V(q.x, q.y, (q.top - hb + capTop) / 2)); pd.rotation.y = -P(q.x, q.y).a; G.pedestals.add(pd); anim(parts, pd, new THREE.Vector3(0, -3, 0), 0, 0.9); });
    // pier cap along the support line
    const yL = ys[0] - s.cantilever, yR = ys[n - 1] + s.cantilever, capH = 1.2;
    const xL = plan.supports[k] - yL * Math.tan(skewAt(k) * Math.PI / 180), xR = plan.supports[k] - yR * Math.tan(skewAt(k) * Math.PI / 180);
    const cap = bar(V(xL, yL, capTop - capH / 2), V(xR, yR, capTop - capH / 2), capH, isEnd ? 2.0 : 2.4, conc, false); cap.receiveShadow = true;
    G.piers.add(cap); anim(parts, cap, new THREE.Vector3(0, -3, 0), 0, 0.9);
    parts.ground = Math.min(parts.ground ?? 0, capTop - capH - 0.05);
    // seismic stoppers at the two ends, steel plate boxes as drawing 02 (R0) (Viraj, v0.13.8):
    // Detail 1 longitudinal - under the main girder bottom flange, end plate facing the bearing pedestal (25 gap), on the span side;
    // Detail 5 transverse - under the end cross girder bottom flange, end plate facing the girder's bearing pedestal (25 gap)
    if (isEnd) {
      const inward = k === 0 ? 1 : -1, ped = 450;                       // pedestal half width (900 pedestal, placeholder)
      s.stoppers.girders.forEach((gi) => { const i = gi - 1; if (i < 0 || i >= n) return; const y = ys[i], x0 = supX(k, y), g = secAt(x0);
        const sl = s.stoppers.l, yb = yTop - (g.tb + g.dw + g.tf) * MM, xf = x0 + inward * (ped + sl.gap);
        const m = stopperBox({...sl, b: Math.min(sl.b, g.bb)}, cm.stopper); m.position.copy(V(xf, y, yb)); m.rotation.y = -P(xf, y).a + (inward < 0 ? Math.PI : 0);
        G.lstop.add(m); anim(parts, m, new THREE.Vector3(0, -1.2, 0), 7.4, 8.2); });
      // a pair in each bay (drawing 02 end cross girder elevation): one against each girder's pedestal, sloping faces toward each other
      s.stoppers.bays.forEach((bi) => { const i = bi - 1; if (i < 0 || i >= n - 1) return; const st = s.stoppers.t, bottom = yTop - s.cg.D * MM;
        for (const [y, turn] of [[ys[i] + ped + st.gap, -Math.PI / 2], [ys[i + 1] - ped - st.gap, Math.PI / 2]]) {
          const x = supX(k, y), m = stopperBox({...st, b: Math.min(st.b, s.cg.bb)}, cm.stopper); m.position.copy(V(x, y, bottom)); m.rotation.y = -P(x, y).a + turn;
          G.tstop.add(m); anim(parts, m, new THREE.Vector3(0, -1.2, 0), 7.4, 8.2);
        } });
    }
  });
  // ----- intermediate vertical stiffeners at spacing on each span, clear of the cross frames
  const vst = [];
  if (s.stiff.vs > 0) plan.girders.forEach((gd) => plan.supports.slice(0, -1).forEach((_, k) => {
    const a = supX(k, gd.y), b = supX(k + 1, gd.y), m = Math.ceil((b - a) / s.stiff.vs - 1e-9);
    for (let j = 1; j < m; j++) { const x = a + j * (b - a) / m; if (!s.bracing_x.some((q) => Math.abs(q - x) < 400)) stiffPair(x, gd.y, s.stiff.b, s.stiff.t, vst); }
  }));
  // instanced stiffener plates: one instance per plate (both sides of the web)
  const stiffMesh = (list, mat) => {
    if (!list.length) return null;
    const im = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), mat, list.length * 2); im.castShadow = true;
    let j = 0;
    list.forEach((q) => { const g = secAt(q.x), h = P(q.x, q.y), nz = new THREE.Vector3(-Math.sin(h.a), 0, Math.cos(h.a));
      for (const sg of [-1, 1]) { const c = V(q.x, q.y, yTop - (g.tf + g.dw / 2) * MM).addScaledVector(nz, sg * (g.tw / 2 + q.b / 2) * MM);
        _q.setFromAxisAngle(_up, -h.a); _s.set(q.t * MM, g.dw * MM, q.b * MM); im.setMatrixAt(j++, _m.compose(c, _q, _s)); } });
    im.count = j; return im;
  };
  [[stiffPairs, csMat], [brgStiff, cm.brg], [vst, cm.vst]].forEach(([l, mt]) => { const im = stiffMesh(l, mt); if (im) G.stiffeners.add(im); });
  anim(parts, G.stiffeners, new THREE.Vector3(0, 3, 0), 7.4, 8.2);
  if (boltPts.length) {          // one instanced head + one nut per bolt
    const D = (s.bolt_d || 24) * MM, hg = new THREE.CylinderGeometry(D * 0.95, D * 0.95, D * 0.62, 6);
    const im = new THREE.InstancedMesh(hg, cm.bolt, boltPts.length * 2); let j = 0;
    boltPts.forEach((b) => { _q.setFromUnitVectors(_up, b.n); _s.set(1, 1, 1);
      for (const sg of [-1, 1]) { const c = b.p.clone().addScaledVector(b.n, sg * (b.L / 2 + D * 0.31)); im.setMatrixAt(j++, _m.compose(c, _q, _s)); } });
    im.count = j; G.bolts.add(im); anim(parts, G.bolts, new THREE.Vector3(0, 0, 1.2), 5.0, 5.6);
  }
  parts.nbolts = boltPts.length;
  // centre and size
  const bb = new THREE.Box3(); ['girders', 'piers', 'deck'].forEach((k) => bb.expandByObject(G[k]));
  const c = bb.getCenter(new THREE.Vector3()), sz = bb.getSize(new THREE.Vector3());
  Object.assign(parts, {steps: STEPS_BRIDGE, L: Math.max(sz.x, sz.z), H: sz.y, W: Math.min(sz.x, sz.z), L0: sz.x, W0: sz.z, yb: yTop - Dmax * MM, yt: yTop, zb: (P(0, ys[Math.floor((n - 1) / 2)] + S / 2).Z) - c.z, center: new THREE.Vector3(c.x, 0, c.z), groups: G,
    pieces: nPieces, frames: nFrames, stiff: vst.length, count: boltPts.length, legend});
  return parts;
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
    plate2: new THREE.MeshStandardMaterial({color: 0xb7793a, metalness: 0.5, roughness: 0.45}),
    angle: new THREE.MeshStandardMaterial({color: 0x46505c, metalness: 0.5, roughness: 0.5}),
    stud: new THREE.MeshStandardMaterial({color: 0xa7adb4, metalness: 0.85, roughness: 0.3}),
    bearing: new THREE.MeshStandardMaterial({color: 0x2c2f33, metalness: 0.1, roughness: 0.9}),
  };
  const kind = spec.kind || 'splice';
  const parts = (kind === 'bridge' ? buildBridge : kind === 'girder' ? buildGirder : kind === 'frame' ? buildFrame : buildSplice)(scene, spec, mats);
  scene.position.copy(parts.center).multiplyScalar(-1);          // the model centred on the origin
  const state0 = {};
  const R = Math.max(parts.H, parts.L) + 1;
  Object.assign(sun.shadow.camera, {left: -R, right: R, top: R, bottom: -R, near: 0.5, far: 6 * R}); sun.position.set(R * 0.8, R * 1.6, R);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(Math.max(40, 4 * R), Math.max(40, 4 * R)), new THREE.ShadowMaterial({opacity: dark ? 0.35 : 0.18}));
  ground.rotation.x = -Math.PI / 2; ground.position.y = parts.ground; ground.receiveShadow = true; scene.add(ground);

  const cam = new THREE.PerspectiveCamera(36, W / H, 0.01, Math.max(200, R * 8));
  const cy = parts.H / 2;
  state0.k = kind === 'bridge' ? parts.L * 0.62 : Math.max(parts.H * 1.15 + 0.8, parts.L * (kind === 'girder' ? 0.75 : 1.3), kind === 'frame' ? parts.W * 1.1 : 0); state0.kind = kind;
  cam.position.copy(viewPos(kind === 'frame' ? 'frame' : 'iso', cy, state0.k));
  const ctl = new OrbitControls(cam, renderer.domElement);
  ctl.addEventListener('change', () => { if (cur) cur.needs = 2; }); ctl.target.set(0, cy, 0); ctl.enableDamping = true; ctl.dampingFactor = 0.08; ctl.minDistance = 0.3; ctl.maxDistance = Math.max(40, state0.k * 4); ctl.update();

  const state = Object.assign(state0, {needs: 3, renderer, scene, cam, ctl, parts, el, t: opts.assembled ? 99 : 0, playing: !opts.assembled, speed: 1, last: performance.now(), raf: 0, pm, cap, mats});
  cur = state;
  pose(parts, state.t);
  if (kind === 'bridge') setView('iso');
  const ro = new ResizeObserver(() => { const w = el.clientWidth, h = el.clientHeight; if (w && h) { renderer.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); state.needs = 2; } });
  ro.observe(el); state.ro = ro;
  const loop = (now) => {
    if (!el.isConnected) { dispose(); return; }
    const dt = Math.min((now - state.last) / 1000, 0.1); state.last = now;
    const ST = parts.steps, last = ST[ST.length - 1];
    if (state.playing) { state.t += dt * state.speed; pose(parts, state.t); if (state.t > last[0] + 0.2) state.playing = false; }
    const st = ST.find(([a, b]) => state.t >= a && state.t < b) || last;
    if (cap.dataset.s !== st[2]) { cap.dataset.s = st[2]; cap.textContent = st[2]; }
    const moved = ctl.update();
    if (state.playing || moved || state.needs) { renderer.render(scene, cam); state.needs = Math.max(0, (state.needs | 0) - 1); }   // render on demand
    state.raf = requestAnimationFrame(loop);
  };
  state.raf = requestAnimationFrame(loop);
  return {bolts: parts.count, plates: parts.plates, studs: parts.studs, stiff: parts.stiff, brg: parts.brg, members: parts.members, pieces: parts.pieces, frames: parts.frames, legend: parts.legend};
}

export function play() { if (!cur) return; cur.needs = 3; cur.t = 0; cur.playing = true; pose(cur.parts, 0); }
export function assembled() { if (!cur) return; cur.needs = 3; cur.t = 99; cur.playing = false; pose(cur.parts, cur.t); }
function viewPos(v, cy, k) {
  if (v === 'frame') return new THREE.Vector3(k * 1.25, cy + k * 0.25, k * 0.55);
  if (v === 'side') return new THREE.Vector3(0, cy, k * 1.75);
  if (v === 'top') return new THREE.Vector3(0.001, cy + k * 1.6, 0.35 * k);
  if (v === 'under') return new THREE.Vector3(k * 0.7, -k * 0.75, k * 1.0);
  return new THREE.Vector3(k * 0.95, cy + k * 0.42, k * 1.3);
}
export function setView(v) {
  if (!cur) return; const cy = cur.parts.H / 2;
  if (v === 'close' && cur.kind !== 'bridge') {             // close-up: splice bottom flange / girder bearing / frame bottom corner
    if (cur.kind === 'girder') { const x = 0.3 - cur.parts.L / 2; cur.cam.position.set(x - 1.9, 1.0, 2.2); cur.ctl.target.set(x + 0.4, 0.5, 0); }
    else if (cur.kind === 'frame') { const z = -cur.parts.W / 2; cur.cam.position.set(0.9, 0.55, z + 0.9); cur.ctl.target.set(0, 0.25, z + 0.25); }
    else { cur.cam.position.set(0.55, 0.45, 0.95); cur.ctl.target.set(0, 0.12, 0); }
    cur.ctl.update(); return;
  }
  if (cur.kind === 'bridge') {
    const k = cur.k, L = cur.parts.L;
    const pos = {iso: [k * 0.75, cy + k * 0.8, k * 1.55], side: [0, cy, k * 2.0], top: [0.001, cy + k * 2.6, 0.05], under: [k * 0.7, -k * 0.75, k * 1.35], close: [-cur.parts.L0 / 2 - 5, cur.parts.yb + 1.4, -cur.parts.W0 / 2 - 4],
      stop: [-cur.parts.L0 / 2 + 7.5, cur.parts.yb - 0.9, -cur.parts.W0 / 2 + 5.2],
      studs: [-cur.parts.L0 / 2 + 1, cur.parts.yt + 1.6, -cur.parts.W0 / 2 + 6.5]}[v] || [k, k, k];   // stoppers: below, looking back at the start support
    cur.cam.position.set(...pos);
    const lg = cur.parts.groups && cur.parts.groups.labels; if (lg) { lg.visible = v !== 'close' && v !== 'stop' && v !== 'studs' && !lg.userData.hidden; cur.needs = 3; }   // labels float in a close-up
    if (v === 'close') cur.ctl.target.set(-cur.parts.L0 / 2 + 3, cur.parts.yb + 0.6, -cur.parts.W0 / 2 + 5);
    else if (v === 'studs') cur.ctl.target.set(-cur.parts.L0 / 2 + 6, cur.parts.yt, -cur.parts.W0 / 2 + 3.5);   // top flanges and studs near the start (v0.17)
    else if (v === 'stop') cur.ctl.target.set(-cur.parts.L0 / 2 + 0.5, cur.parts.yb - 0.1, -cur.parts.W0 / 2 + 4.6); else cur.ctl.target.set(0, cy, 0);
    cur.ctl.update(); return;
  }
  if (v === 'iso' && cur.kind === 'frame') v = 'frame';
  if (v === 'side' && cur.kind === 'frame') { cur.cam.position.set(cur.k * 1.9, cy, 0); cur.ctl.target.set(0, cy, 0); cur.ctl.update(); return; }   // look along the span, at the frame
  cur.cam.position.copy(viewPos(v, cy, cur.k)); cur.ctl.target.set(0, cy, 0); cur.ctl.update();
}
export function layer(name, on) { const g = cur && cur.parts.groups && cur.parts.groups[name]; if (!g) return; g.userData.hidden = !on; cur.needs = 3; g.visible = on && (!g.userData.final || cur.t >= g.userData.a - 0.02); }
export function seek(t) { if (!cur) return; cur.needs = 3; cur.t = t; cur.playing = false; pose(cur.parts, t); }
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

window.SCD3D = {mount, play, seek, assembled, resetView, setView, dispose, layer, ready: true};
window.dispatchEvent(new Event('scd3d-ready'));
