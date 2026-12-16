"""Modules 4 and 5: ULS flexure and ULS shear of the composite I-girder (IRC:22-2015, IRC:24-2010)."""
from __future__ import annotations

import dataclasses
import math

from scd.core.records import CalcRecord, Step, Verdict
from scd.core.references import cite
from scd.materials.is2062 import epsilon
from scd.modules.section_properties.classification import OUTSTAND_LIMITS, SectionClass, classify_section
from scd.modules.section_properties.effective_web import effective_web_hole
from scd.modules.section_properties.geometry import Plate
from scd.modules.section_properties.stages import steel_props, steel_rects

from . import formulas as F
from .common import chk, governing, info, n
from .context import Ctx, steel_rects_revised


# ------------------------------------------------------------------ shear strength
def shear_strength(ctx: Ctx, Nf_top: float = 0.0, Nf_bot: float = 0.0) -> dict:
    i = ctx.inp
    d, tw, fyw, c = ctx.d_shear, ctx.g.web_t, ctx.fy_web, i.stiffener_spacing
    out = {"d": d, "tw": tw, "fyw": fyw, "c": c}
    out["Vp"] = F.shear_plastic(d, tw, fyw)
    out["Vd_p"] = out["Vp"] / i.gamma_m0
    pc = F.shear_post_critical(d, tw, fyw, c, ctx.Es, ctx.nu)
    out.update(pc)
    out["Vd_cr"] = pc["Vcr"] / i.gamma_m0
    out["tf_ok"] = c > 0 and 1.0 <= c / d <= 3.0
    if out["tf_ok"]:
        top, bot = ctx.g.top[0], ctx.g.bottom[0]
        mc = F.flange_mfr(top.b, ctx.g.t_top, ctx.fy_top, abs(Nf_top), i.gamma_m0)
        mt = F.flange_mfr(bot.b, ctx.g.t_bottom, ctx.fy_bot, abs(Nf_bot), i.gamma_m0)
        tf = F.tension_field(d, tw, fyw, c, pc["tau_b"], mc, mt)
        out.update({"Mfr_c": mc, "Mfr_t": mt, **{"tf_" + k: v for k, v in tf.items()}})
        out["Vd_tf"] = tf["Vtf"] / i.gamma_m0
    # Vtf >= Vcr always, so the design value does not rely on tension field action (no cl. 509.5 anchorage needed)
    out["Vd"] = min(out["Vd_p"], out["Vd_cr"])
    return out


def _flange_forces(ctx: Ctx, ctype: str, row) -> tuple[float, float]:
    s = ctx.stresses(ctype, row)
    a_top = sum(p.b * p.t for p in ctx.g.top)
    a_bot = sum(p.b * p.t for p in ctx.g.bottom)
    return s["girder_top"] * a_top, s["girder_bot"] * a_bot



def unused_forces(ctx: Ctx) -> list[CalcRecord]:
    """N, Mx, Vy, Mz are read in but not used by modules 4 and 5: say so instead of ignoring them (QA v0.13.10)."""
    used = {}
    for ctype in ("ULS", "Seismic", "Construction"):
        for r in ctx.rows(ctype):
            for c in ("N", "Mx", "Vy", "Mz"):
                if abs(getattr(r, c)) > 1e-9:
                    used[c] = max(used.get(c, 0.0), abs(getattr(r, c)))
    if not used:
        return []
    comps = ", ".join(used)
    return [CalcRecord(key="unused_forces", title=f"Forces entered but not used ({comps})", clause=cite("axial_bending"),
                       formula="", values={c: (v, "kNm" if c.startswith("M") else "kN") for c, v in used.items()},
                       result=0.0, unit="", verdict=Verdict.WARN,
                       note=f"{comps} are entered at this location but the flexure and shear checks use My and Vz only. "
                            "Check them separately or set them to 0.",
                       basis="Axial force with bending is covered by IRC:24 cl. 510.3; torsion (Mx), lateral shear (Vy) and "
                             "lateral bending (Mz) are not part of the girder checks in this version.")]

def run_shear(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    rows = [("ULS", r) for r in ctx.rows("ULS")] + [("Seismic", r) for r in ctx.rows("Seismic")]
    gov_m = max(rows, key=lambda t: abs(t[1].My), default=None)
    Nf = _flange_forces(ctx, *gov_m) if gov_m else (0.0, 0.0)
    s = shear_strength(ctx, *Nf)
    recs.append(info("shear_plastic", "Plastic shear resistance", ("vertical_shear", "shear_steel", "shear_area"),
                     "Vd = Av fyw / (√3 γm0), Av = d tw",
                     {"d": (s["d"], "mm"), "tw": (s["tw"], "mm"), "fyw": (s["fyw"], "MPa"), "γm0": (i.gamma_m0, "")},
                     s["Vd_p"] / 1e3, "kN",
                     note=("d is the revised web depth (ineffective strip removed), as the design note."
                           if ctx.hole and i.shear_revised_web else
                           "d is the full web depth." if ctx.hole else ""),
                     basis="IRC:22 cl. 603.3.3.2 takes Vn as the plastic shear resistance or the shear buckling resistance, "
                           "Vd = Vn/γm0, with Av = d tw for a welded I-section (IRC:24 cl. 509.4.1.1). By default d is the "
                           "full web depth, as the IRC:SP:120 worked example 7.2(B) and EN 1993-1-5 cl. 5: the effective web "
                           "of cl. 603.1.3(4) is for bending only, and a shallower web would overstate the shear buckling "
                           "strength. Set 'Shear area on the revised web' to 1 in Check Inputs for the Excel design note."))
    recs.append(info("shear_buckling", "Shear buckling, simple post-critical method", ("vertical_shear", "shear_steel"),
                     "Kv = 5.35 + 4/(c/d)² for c/d ≥ 1, 4 + 5.35/(c/d)² for c/d < 1 (5.35 without transverse stiffeners); τcr,e = Kv π² E / [12(1 − μ²)(d/tw)²]; λw = √(fyw/(√3 τcr,e)); Vd = d tw τb / γm0",
                     {"c": (s["c"], "mm"), "Kv": (s["Kv"], ""), "τcr,e": (s["tau_cre"], "MPa"),
                      "λw": (s["lam_w"], ""), "τb": (s["tau_b"], "MPa")},
                     s["Vd_cr"] / 1e3, "kN",
                     note=(("No intermediate stiffeners: Kv = 5.35. " if s["c"] <= 0 else "")
                           + f"d/tw = {s['d'] / s['tw']:.1f} {'>' if s['d'] / s['tw'] > 67 * epsilon(s['fyw']) else '≤'} "
                           f"67ε = {67 * epsilon(s['fyw']):.1f}: "
                           + ("shear buckling must be checked (IRC:22 Table 2 note c)."
                              if s["d"] / s["tw"] > 67 * epsilon(s["fyw"]) else
                              "shear buckling need not govern (IRC:22 Table 2 note c); shown for completeness.")),
                     basis="Simple post-critical method of IRC:24 cl. 509.4.2.2(a), allowed for webs with or without "
                           "intermediate stiffeners provided there are stiffeners at the supports (IRC:SP:120 C.3.3.3.2). "
                           "Kv = 4 + 5.35/(c/d)² for c/d < 1 and 5.35 + 4/(c/d)² for c/d ≥ 1; E = 200 000 MPa, μ = 0.3."))
    recs[-1].result_sym = "Vd"
    if s["tf_ok"]:
        recs.append(info("shear_tension_field", "Shear buckling, tension field method", ("vertical_shear", "shear_steel"),
                         "φ = tan⁻¹(d/c)/1.5; fv = √(fyw² − 3 τb² + ψ²) − ψ; Vtf = Av τb + 0.9 wtf tw fv sinφ ≤ Vp; Vd,tf = Vtf / γm0",
                         {"φ": (s["tf_phi_deg"], "°"), "Mfr,c": (s["Mfr_c"] / 1e6, "kNm"), "Mfr,t": (s["Mfr_t"] / 1e6, "kNm"),
                          "sc": (s["tf_sc"], "mm"), "st": (s["tf_st"], "mm"), "wtf": (s["tf_wtf"], "mm"),
                          "fv": (s["tf_fv"], "MPa")},
                         s["Vd_tf"] / 1e3, "kN", note="Flange forces Nf from the governing ULS moment. Shown for information.",
                         basis="IRC:24 cl. 509.4.2.2(b), usable only when 1.0 ≤ c/d ≤ 3.0 (IRC:SP:120 C.3.3.3.2). Vtf is "
                               "never less than Vcr, so the design value Vd = min(Vp, Vcr)/γm0 below does not rely on "
                               "tension field action and the end panel anchorage of IRC:24 cl. 509.5 is not needed."))
        recs[-1].result_sym = "Vd,tf"
    elif s["c"] > 0:
        recs.append(info("shear_tension_field", "Tension field method not used", ("vertical_shear",), "1.0 ≤ c/d ≤ 3.0",
                         {"c/d": (s["c"] / s["d"], "")}, s["c"] / s["d"], "",
                         note="IRC:SP:120 C.3.3.3.2: use only when 1.0 ≤ c/d ≤ 3.0.",
                         basis="Tension field action is not recommended outside 1.0 ≤ c/d ≤ 3.0 (IRC:SP:120 C.3.3.3.2)."))
    recs.append(info("shear_vd", "Design shear strength Vd", ("vertical_shear",),
                     "Vd = min(Vp, Vcr) / γm0", {"Vp/γm0": (s["Vd_p"] / 1e3, "kN"), "Vcr/γm0": (s["Vd_cr"] / 1e3, "kN")},
                     s["Vd"] / 1e3, "kN",
                     basis="Vn is governed by the smaller of web yielding and web buckling (IRC:22 cl. 603.3.3.2). "
                           "Tension field strength is not relied on, so no end-post anchorage is required (IRC:24 cl. 509.5)."))
    if s["c"] > 0:
        recs.append(info("shear_end_panel", "End panel anchorage", ("end_panel",),
                         "Required only if a panel relies on tension field action", {}, 0.0, "",
                         note="Not required: the shear design uses the simple post-critical method.",
                         basis="IRC:24 cl. 509.5.1 and 509.5.2 apply to girders whose panels are designed using tension "
                               "field action. Vd here is min(Vp, Vcr)/γm0, so no anchor forces Rtf, Mtf arise."))
    for ctype in ("ULS", "Seismic", "Construction"):
        r = governing(ctx.rows(ctype), "Vz")
        if r is None:
            continue
        if ctype == "Construction" and ctx.propped:
            recs.append(CalcRecord(key="shear_construction", title="Vertical shear, Construction", clause=cite("construction_method"),
                                   formula="", values={"V": (abs(r.Vz), "kN")}, result=abs(r.Vz), unit="kN", verdict=Verdict.INFO,
                                   note="Not required: propped construction (IRC:22 cl. 604.1.1)."))
            continue
        recs.append(chk(f"shear_{ctype.lower()}", f"Vertical shear, {ctype} ({r.name})", ("vertical_shear",),
                        "V ≤ Vd", {"V": (abs(r.Vz), "kN"), "Vd": (s["Vd"] / 1e3, "kN")},
                        abs(r.Vz), "kN", s["Vd"] / 1e3,
                        basis={"ULS": "Basic ULS combination (IRC:6 Table B.3) taken from the analysis; V ≤ Vd per "
                                      "IRC:22 cl. 603.3.3.2.",
                               "Seismic": "Seismic ULS combination (IRC:6 Table B.3) checked like the basic combination.",
                               "Construction": "The steel girder alone carries the construction loads; the web is the "
                                               "same, so the same Vd applies (IRC:22 cl. 603.3.3.1)."}[ctype]))
    ctx_cache = getattr(ctx, "_cache", {})
    ctx_cache["shear"] = s
    ctx._cache = ctx_cache
    return recs + unused_forces(ctx)


# ------------------------------------------------------------------ flexure
def steel_effective(ctx: Ctx) -> tuple:
    """Steel section for the construction stage. IRC:22 cl. 603.1.1 (Amendment 1, 2017): a slender (Class 4) top
    flange outstand is cut back to the semi-compact limit and the section designed as Semi-Compact.
    Returns (girder, section props, rects, trim or None)."""
    g = ctx.g
    k3 = OUTSTAND_LIMITS[g.flange_type][2]
    eps = epsilon(ctx.fy_top)
    lim = k3 * eps * g.t_top
    if (g.top[0].b - g.web_t) / 2 <= lim + 1e-9:
        return g, ctx.steel, steel_rects_revised(ctx), None
    b_eff = g.web_t + 2 * lim
    g2 = dataclasses.replace(g, top=[Plate(min(p.b, b_eff), p.t) for p in g.top])
    hole = effective_web_hole(g2, steel_props(g2).ytop_girder, ctx.web_method, ctx.web_r1)
    trim = {"b": g.top[0].b, "b_eff": b_eff, "outstand": (g.top[0].b - g.web_t) / 2, "limit": lim, "k": k3, "eps": eps,
            "tf": g.t_top}
    return g2, steel_props(g2, hole), steel_rects(g2, hole), trim


def steel_bending(ctx: Ctx) -> dict:
    i = ctx.inp
    g, sp, rects, trim = steel_effective(ctx)
    Zp = F.plastic_modulus(rects)
    Ze = min(sp.Ztop_girder, sp.Zbot)
    cls, _ = classify_section(g, composite=False, r1_mode=ctx.web_r1)
    semi = cls in (SectionClass.SEMI_COMPACT, SectionClass.SLENDER) or trim is not None
    if trim is not None and cls < SectionClass.SEMI_COMPACT:
        cls = SectionClass.SEMI_COMPACT
    beta = Ze / Zp if semi else 1.0
    fy = ctx.fy_min
    Md = min(beta * Zp * fy / i.gamma_m0, 1.2 * Ze * fy / i.gamma_m0)
    top, bot = g.top[0], g.bottom[0]
    p = F.i_girder_ltb_props(top.b, g.t_top, bot.b, g.t_bottom, g.web_d,
                             g.web_t, sp.ytop_girder)
    if getattr(i, "ltb_load_top", 1):                 # wet concrete on the top flange: load point to shear centre
        p["yg_centroid"], p["yg"] = p["yg"], p["alpha"] * p["dprime"] + g.t_top / 2
    Mcr = F.mcr_general(ctx.Es, ctx.G, p["Iy"], p["Iw"], p["It"], i.L_LT, i.K_LT, i.Kw_LT, i.c1, i.c2, i.c3,
                        p["yg"], p["yj"])
    lt = F.ltb_strength(beta, Zp, fy, Mcr, g.flange_type == "welded", i.gamma_m0)
    out = {k: v for k, v in lt.items() if k != "Md"}
    out.update({"Zp": Zp, "Ze": Ze, "cls": cls, "beta": beta, "fy": fy, "Md": Md, "ltb": p, "Mcr": Mcr,
                "Md_LT": min(lt["Md"], Md), "flange_trim": trim, "rects": rects})
    return out


def composite_strength(ctx: Ctx) -> dict:
    i, g, dk = ctx.inp, ctx.g, ctx.deck
    As = ctx.steel.A
    Af = sum(p.b * p.t for p in g.top)
    dc = ctx.steel.ytop_girder + dk.haunch + dk.t / 2
    r = F.composite_mp(As=As, Af=Af, beff=dk.b_eff, ds=dk.t, bf=g.top[0].b, tf=g.t_top, tw=g.web_t, dc=dc,
                       fy=ctx.fy_min, fck=ctx.fck, gamma_m=i.gamma_m0, gamma_c=i.gamma_c, alpha_cc=i.alpha_cc)
    r.update({"As": As, "Af": Af, "dc": dc})
    # IRC:22 cl. 603.1.3(3), Fig. 4a (Viraj, 2026-12-16): plastic NA in a web that is not Plastic/Compact - the web in
    # compression counts only 20 e tw next to the top flange and 20 e tw next to the plastic NA (effective Class 2),
    # worked on the gross steel section.
    cw = classify_section(g, composite=True, r1_mode=ctx.web_r1)[0]
    if r["case"] == 3 and cw in (SectionClass.SEMI_COMPACT, SectionClass.SLENDER):
        from scd.materials.is2062 import epsilon, fy as fy_of
        from scd.modules.section_properties.stages import steel_rects
        w = 20 * epsilon(fy_of(g.grade, g.web_t)) * g.web_t
        f4 = F.composite_mp_rects(steel_rects(g), g.depth, beff=dk.b_eff, ds=dk.t, haunch=dk.haunch, fy=ctx.fy_min,
                                  fck=ctx.fck, gamma_m=i.gamma_m0, gamma_c=i.gamma_c, alpha_cc=i.alpha_cc,
                                  fig4a=(w, g.t_bottom, g.web_d))
        if f4["removed"] > 0:
            r["fig4a"] = {"w": w, "removed": f4["removed"], "xu": f4["xu"], "Mp": f4["Mp"], "Mp_closed": r["Mp"]}
            r["Mp"] = min(r["Mp"], f4["Mp"])
    # Mfd: plastic moment without the shear area (web), for the high-shear reduction
    rf = F.composite_mp(As=As - ctx.d_eff * g.web_t, Af=Af, beff=dk.b_eff, ds=dk.t, bf=g.top[0].b, tf=g.t_top,
                        tw=1e-6, dc=dc, fy=ctx.fy_min, fck=ctx.fck, gamma_m=i.gamma_m0, gamma_c=i.gamma_c,
                        alpha_cc=i.alpha_cc)
    r["Mfd"] = min(rf["Mp"], r["Mp"]) if rf["case"] in (1, 2) else 0.0
    return r


def composite_class(ctx: Ctx) -> SectionClass:
    """Class of the composite section in sagging: flange restrained by the deck (Plastic); web as classified.

    A slender web is revised by removing its ineffective part and the section is then Semi-Compact
    (IRC:22 cl. 603.1.3(4)); IRC:SP:120 worked example 7.1 does the same.
    """
    cls, _ = classify_section(ctx.g, composite=True, r1_mode=ctx.web_r1)
    return SectionClass.SEMI_COMPACT if cls is SectionClass.SLENDER else cls


def high_shear(Md: float, Mfd: float, V: float, Vd: float, Ze_fy_g: float, semi: bool) -> dict:
    """Moment capacity under high shear, IRC:22 cl. 603.3.3.3 / IRC:24 cl. 510.2 (kNm, kN)."""
    if V <= 0.6 * Vd:
        return {"high": False, "beta": 0.0, "Mdv": Md}
    if semi:
        return {"high": True, "beta": None, "Mdv": Ze_fy_g}
    beta = (2 * V / Vd - 1) ** 2
    return {"high": True, "beta": beta, "Mdv": min(Md - beta * (Md - Mfd), 1.2 * Ze_fy_g)}


MP_FORMULA = {
    1: ("xu = a As / beff", "Mp = As fy (dc + 0.5 ds − λ xu/2) / γm"),
    2: ("xu = ds + (a As − beff ds) / (2 bf a)", "Mp = fy [As {dc + 0.5 ds (1 − λ)} − bf (xu − ds) {xu + (1 − λ) ds}] / γm"),
    3: ("xu = ds + tf + {a (As − 2 Af) − beff ds} / (2 a tw)",
        "Mp = fy [As {dc + 0.5 ds (1 − λ)} − 2 Af {0.5 tf + (1 − λ/2) ds} − tw (xu − ds − tf) {xu + (1 − λ) ds + tf}] / γm"),
}


def plastic_mp_record(ctx: Ctx, cs: dict, ccls) -> CalcRecord:
    """Plastic moment of the composite section, written out as IRC:SP:120 worked example 7.2(C)."""
    i, g, dk = ctx.inp, ctx.g, ctx.deck
    As, Af, beff, ds, bf, tf, tw, dc = cs["As"], cs["Af"], dk.b_eff, dk.t, g.top[0].b, g.t_top, g.web_t, cs["dc"]
    fy, fck, gm, gc, acc, eta, lam, a, xu = ctx.fy_min, ctx.fck, i.gamma_m0, i.gamma_c, i.alpha_cc, cs["eta"], cs["lam"], cs["a"], cs["xu"]
    yt = ctx.steel.ytop_girder
    bds, aAs, aAf = beff * ds, a * As, a * Af
    lim2 = bds + 2 * aAf
    case = cs["case"]
    steps = [
        Step("dc", "dc = yt + h + ds/2", f"{n(yt)} + {n(dk.haunch)} + {n(ds)}/2", dc, "mm",
             desc="yt = centroid of steel beam from top of girder, h = haunch"),
        Step("a", "a = (fy/γm) / {(αcc/γc) η λ fck}", f"({n(fy)}/{n(gm, 2)}) / {{({n(acc, 2)}/{n(gc, 2)}) × {n(eta, 2)} × {n(lam, 2)} × {n(fck)}}}", a, ""),
        Step("beff ds", "beff × ds", f"{n(beff)} × {n(ds)}", bds, "mm2"),
        Step("a As", "a × As", f"{n(a)} × {n(As)}", aAs, "mm2"),
        Step("a Af", "a × Af", f"{n(a)} × {n(Af)}", aAf, "mm2"),
        Step("beff ds + 2a Af", "beff ds + 2 a Af", f"{n(bds)} + 2 × {n(aAf)}", lim2, "mm2"),
    ]
    cond = {1: f"beff ds = {n(bds)} > a As = {n(aAs)}",
            2: f"beff ds = {n(bds)} < a As = {n(aAs)} < beff ds + 2a Af = {n(lim2)}",
            3: f"beff ds + 2a Af = {n(lim2)} < a As = {n(aAs)}"}[case]
    where = {1: "within the concrete slab (Case 1)", 2: "within the top flange of the steel beam (Case 2)",
             3: "within the web of the steel beam (Case 3)"}[case]
    steps.append(Step("", text=f"Since {cond}, hence the plastic neutral axis lies {where}."))
    xf, mf = MP_FORMULA[case]
    xs = {1: f"{n(a)} × {n(As)} / {n(beff)}",
          2: f"{n(ds)} + ({n(aAs)} − {n(bds)}) / (2 × {n(bf)} × {n(a)})",
          3: f"{n(ds)} + {n(tf)} + {{{n(a)} × ({n(As)} − 2 × {n(Af)}) − {n(bds)}}} / (2 × {n(a)} × {n(tw)})"}[case]
    ms = {1: f"{n(As)} × {n(fy)} × ({n(dc)} + 0.5 × {n(ds)} − {n(lam, 2)} × {n(xu)}/2) / {n(gm, 2)}",
          2: f"{n(fy)} × [{n(As)} × {{{n(dc)} + 0.5 × {n(ds)} × (1 − {n(lam, 2)})}} − {n(bf)} × ({n(xu)} − {n(ds)}) × {{{n(xu)} + (1 − {n(lam, 2)}) × {n(ds)}}}] / {n(gm, 2)}",
          3: f"{n(fy)} × [{n(As)} × {{{n(dc)} + 0.5 × {n(ds)} × (1 − {n(lam, 2)})}} − 2 × {n(Af)} × {{0.5 × {n(tf)} + (1 − {n(lam, 2)}/2) × {n(ds)}}} − {n(tw)} × ({n(xu)} − {n(ds)} − {n(tf)}) × {{{n(xu)} + (1 − {n(lam, 2)}) × {n(ds)} + {n(tf)}}}] / {n(gm, 2)}"}[case]
    f4 = cs.get("fig4a")
    steps += [Step("xu", xf, xs, xu, "mm", desc="from the top of the slab"),
              Step("Mp" if not f4 else "Mp,I.1", mf, ms + " × 10⁻⁶", (f4["Mp_closed"] if f4 else cs["Mp"]) / 1e6, "kNm")]
    if f4:
        steps += [Step("", text=("The plastic neutral axis lies in a web that is not Plastic or Compact, so per IRC:22 cl. "
                                 "603.1.3(3) and Fig. 4a the web in compression is taken as 20 ε tw next to the top flange "
                                 "and 20 ε tw next to the plastic neutral axis (effective Class 2 section), on the gross steel section.")),
                  Step("20 ε tw", "20 ε tw", f"20 × {n(f4['w'] / 20 / tw, 3)} × {n(tw)}", f4["w"], "mm"),
                  Step("xu,4a", "plastic NA of the effective section (force balance)", "", f4["xu"], "mm", desc="from the top of the slab"),
                  Step("", text=f"Web in compression left out: {n(f4['removed'])} mm."),
                  Step("Mp", "Mp = Σ F × lever about the plastic NA (Fig. 4a section)", "", cs["Mp"] / 1e6, "kNm")]
    ok = lambda c: "Applicable" if c == case else "Not applicable"
    table = [["Case", "Position of neutral axis", "Condition", "Values", "Status"],
             ["1", "Within slab", "beff ds > a As", f"{n(bds)} {'>' if bds > aAs else '<'} {n(aAs)}", ok(1)],
             ["2", "Within top flange of steel", "beff ds < a As < beff ds + 2a Af",
              f"{n(bds)} < {n(aAs)} {'<' if aAs < lim2 else '>'} {n(lim2)}", ok(2)],
             ["3", "Within web of steel", "beff ds + 2a Af < a As", f"{n(lim2)} {'<' if lim2 < aAs else '>'} {n(aAs)}", ok(3)]]
    vals = {"As": (As, "mm2"), "Af": (Af, "mm2"), "beff": (beff, "mm"), "bf": (bf, "mm"), "ds": (ds, "mm"),
            "tf": (tf, "mm"), "tw": (tw, "mm"), "αcc": (acc, ""), "γc": (gc, ""), "γm": (gm, ""), "fck": (fck, "MPa"),
            "η": (eta, ""), "λ": (lam, ""), "fy": (fy, "MPa")}
    return CalcRecord(
        key="plastic_mp", title="Plastic moment of resistance, composite section",
        clause=cite("plastic_moment", "semi_compact_mp", *(("web_fig4a",) if f4 else ()), "partial_factors"),
        formula=mf, values=vals, result=cs["Mp"] / 1e6, unit="kNm", verdict=Verdict.INFO, result_sym="Mp",
        note=f"Plastic neutral axis {where}, xu = {n(xu)} mm from the top of the slab. Composite class {ccls.label}. "
             + (f"Web limited per IRC:22 Fig. 4a: Mp = {n(cs['Mp'] / 1e6)} kNm on the effective Class 2 section. " if f4 else "")
             + ("As is the revised area with the ineffective web removed (IRC:22 Annex I.2)." if ctx.hole and not f4 else ""),
        basis="Sagging strength with full shear connection, IRC:22 Annex I.1.1 Table I.1 (IRC:SP:120 worked "
              "example 7.2(C)). The top flange is restrained by the deck through connectors spaced to cl. 606.9, "
              "so it is Class 1 (cl. 603.1.3(1)). For a Semi-Compact steel section, Annex I.2 uses the same "
              "plastic method on the effective (revised) section. Concrete: 0.36 fck design block via "
              "αcc/γc, λ = 0.8, η = 1.0 (fck < 60 MPa); steel fy/γm0.",
        steps=steps, table=table,
        sketch={"type": "pna", "beff": beff, "ds": ds, "haunch": dk.haunch, "bf": bf, "tf": tf, "tw": tw,
                "dw": g.web_d, "bb": g.bottom[0].b, "tb": g.t_bottom, "xu": xu, "case": case})


def run_flexure(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    sb = steel_bending(ctx)
    shear = getattr(ctx, "_cache", {}).get("shear") or shear_strength(ctx)
    Vd = shear["Vd"] / 1e3
    semi_steel = sb["cls"] in (SectionClass.SEMI_COMPACT, SectionClass.SLENDER)
    trim = sb["flange_trim"]
    recs.append(info("steel_md", "Design bending strength, steel section (construction)",
                     ("bending_steel", "slender_amd1") if trim else ("bending_steel",),
                     "Md = βb Zp fy / γm0 ≤ 1.2 Ze fy / γm0; βb = 1 (Plastic, Compact), Ze/Zp (Semi-Compact)",
                     {"Zp": (sb["Zp"], "mm3"), "Ze": (sb["Ze"], "mm3"), "βb": (sb["beta"], ""), "fy": (sb["fy"], "MPa"),
                      "γm0": (i.gamma_m0, "")},
                     sb["Md"] / 1e6, "kNm",
                     note=(f"Steel-stage class {sb['cls'].label}; revised section (ineffective web removed)."
                           if ctx.hole else f"Steel-stage class {sb['cls'].label}.")
                     + (f" Slender top flange: outstand {trim['outstand']:.0f} mm > {trim['k']}ε tf = {trim['limit']:.0f} mm, "
                        f"so the excess is deducted (IRC:22 cl. 603.1.1, Amendment 1): effective width "
                        f"{trim['b_eff']:.0f} mm of {trim['b']:.0f} mm, designed as Semi-Compact." if trim else ""),
                     basis="Before the deck hardens the steel girder alone resists the wet concrete and its own weight "
                           "(IRC:22 cl. 603.3.3.1, IRC:SP:120 C.3.3.3.1). Its strength follows IRC:24 cl. 509.2.1.2; the "
                           "1.2 Ze fy/γm0 cap avoids irreversible deformation of a simply supported girder. A slender web is "
                           "first revised by removing its ineffective part, and the revised section is treated as "
                           "Semi-Compact (IRC:22 cl. 603.1.3(4)). fy is the least of the plates (IS 2062 Table 2, by thickness)."))
    r0 = recs[-1]
    r0.result_sym = "Md"
    Md1, Md2 = sb["beta"] * sb["Zp"] * sb["fy"] / i.gamma_m0 / 1e6, 1.2 * sb["Ze"] * sb["fy"] / i.gamma_m0 / 1e6
    r0.steps = [Step("βb", "βb = 1.0 (Plastic, Compact); Ze/Zp (Semi-Compact)",
                     "1.0" if sb["beta"] == 1 else f"{n(sb['Ze'])} / {n(sb['Zp'])}", sb["beta"], ""),
                Step("βb Zp fy/γm0", "βb × Zp × fy / γm0", f"{n(sb['beta'])} × {n(sb['Zp'])} × {n(sb['fy'])} / {n(i.gamma_m0, 2)} × 10⁻⁶", Md1, "kNm"),
                Step("1.2 Ze fy/γm0", "1.2 × Ze × fy / γm0", f"1.2 × {n(sb['Ze'])} × {n(sb['fy'])} / {n(i.gamma_m0, 2)} × 10⁻⁶", Md2, "kNm"),
                Step("Md", "Md = min(βb Zp fy/γm0, 1.2 Ze fy/γm0)", f"min({n(Md1)}, {n(Md2)})", sb["Md"] / 1e6, "kNm")]
    p = sb["ltb"]
    recs.append(info("ltb_mcr", "Elastic critical moment Mcr", ("ltb_mcr", "ltb_length"),
                     "Mcr = c1 π² E Iy / (K LLT)² {√[(K/Kw)² Iw/Iy + G It (K LLT)² / (π² E Iy) + (c2 yg − c3 yj)²] − (c2 yg − c3 yj)}",
                     {"LLT": (i.L_LT, "mm"), "K": (i.K_LT, ""), "c1": (i.c1, ""), "c2": (i.c2, ""), "c3": (i.c3, ""),
                      "Iy": (p["Iy"], "mm4"), "Iw": (p["Iw"], "mm6"), "It": (p["It"], "mm4"),
                      "yg": (p["yg"], "mm"), "yj": (p["yj"], "mm"), "βf": (p["beta_f"], "")},
                     sb["Mcr"] / 1e6, "kNm",
                     basis="General expression for a mono-symmetric I-section, IRC:24 Annex C cl. C1.2. c1, c2, c3 from "
                           "Table C.1 for the loading and K (defaults: UDL, K = 1.0: 1.132, 0.459, 0.525). LLT is the "
                           "distance between the cross frames that restrain the compression flange (IRC:24 cl. 509.3.1). "
                           "yg is the distance from the load point to the shear centre: wet concrete on the top flange (IRC:24 Annex C, "
                           "default) or at the centroid (IRC:SP:120, ltb_load_top = 0); yj as IRC:24 Annex C."))
    recs.append(info("ltb_md", "Bending strength with lateral torsional buckling", ("ltb_strength", "lateral_buckling"),
                     "λLT = √(βb Zp fy / Mcr); φLT = 0.5[1 + αLT(λLT − 0.2) + λLT²]; χLT = 1/[φLT + √(φLT² − λLT²)] ≤ 1; "
                     "Md = βb Zp χLT fy / γm0",
                     {"λLT": (sb["lam_LT"], ""), "αLT": (sb["alpha_LT"], ""), "φLT": (sb["phi_LT"], ""),
                      "χLT": (sb["chi_LT"], ""), "fbd": (sb["fbd"], "MPa")},
                     sb["Md_LT"] / 1e6, "kNm",
                     note="λLT < 0.4: lateral torsional buckling need not be checked (IRC:24 cl. 509.2.2(c))."
                     if sb["lam_LT"] < 0.4 else "",
                     basis="IRC:24 cl. 509.2.2: αLT = 0.49 for welded sections (0.21 rolled). The top flange is laterally "
                           "unsupported until the concrete hardens (IRC:SP:120 C.3.3.3.1), so the construction moment is "
                           "checked against the smaller of Md and the LTB strength."))
    r1 = recs[-1]
    r1.result_sym = "Md,LT"
    lt = sb
    bz = sb["beta"] * sb["Zp"] * sb["fy"]
    r1.steps = [Step("λLT", "λLT = √(βb Zp fy / Mcr)", f"√({n(sb['beta'])} × {n(sb['Zp'])} × {n(sb['fy'])} / {n(sb['Mcr'])})", lt["lam_LT"], ""),
                Step("αLT", "αLT = 0.49 (welded), 0.21 (rolled)", "", lt["alpha_LT"], ""),
                Step("φLT", "φLT = 0.5 [1 + αLT (λLT − 0.2) + λLT²]", f"0.5 × [1 + {n(lt['alpha_LT'], 2)} × ({n(lt['lam_LT'])} − 0.2) + {n(lt['lam_LT'])}²]", lt["phi_LT"], ""),
                Step("χLT", "χLT = 1 / [φLT + √(φLT² − λLT²)] ≤ 1.0", f"1 / [{n(lt['phi_LT'])} + √({n(lt['phi_LT'])}² − {n(lt['lam_LT'])}²)]" if lt["lam_LT"] >= 0.4 else "1.0 (λLT < 0.4)", lt["chi_LT"], ""),
                Step("fbd", "fbd = χLT fy / γm0", f"{n(lt['chi_LT'])} × {n(sb['fy'])} / {n(i.gamma_m0, 2)}", lt["fbd"], "MPa"),
                Step("Md,LT", "Md,LT = min(βb Zp fbd, Md)", f"min({n(sb['beta'])} × {n(sb['Zp'])} × {n(lt['fbd'])} × 10⁻⁶, {n(sb['Md'] / 1e6)})", sb["Md_LT"] / 1e6, "kNm")]
    recs[-2].result_sym = "Mcr"
    rows = ctx.rows("Construction")
    Ze_fy = sb["Ze"] * sb["fy"] / i.gamma_m0 / 1e6
    # Mfd of the steel section: flanges only (shear area d tw removed)
    rects = [x for x in sb["rects"] if x.b > ctx.g.web_t + 1e-6]
    Mfd = F.plastic_modulus(rects) * sb["fy"] / i.gamma_m0 / 1e6 if rects else 0.0
    cap = lambda V: min(high_shear(sb["Md_LT"] / 1e6, Mfd, V, Vd, Ze_fy, semi_steel)["Mdv"], sb["Md_LT"] / 1e6)
    rows = [x for x in rows if x.My]
    if rows:
        r = max(rows, key=lambda x: abs(x.My) / max(cap(abs(x.Vz)), 1e-9))     # every row: moment with its own shear
        M, Vc = r.My, abs(r.Vz)
        src = f"Construction ({r.name})"
    else:
        uls = ctx.rows("ULS")
        r = max(uls, key=lambda x: abs(ctx.split("ULS", x)["steel"]), default=None)
        M = ctx.split("ULS", r)["steel"] if r else 0.0
        g1 = ctx.forces.factors.get("ULS", [1.0, 1.0])[0]
        Vc = abs(g1 * ctx.loc.design_row(ctx.loc.perm_steel).Vz)
        src = "steel stage of the ULS combinations"
    if M and ctx.propped:
        recs.append(CalcRecord(key="flex_construction", title="Construction stage moment", clause=cite("construction_method"),
                               formula="", values={"M": (abs(M), "kNm")}, result=abs(M), unit="kNm", verdict=Verdict.INFO,
                               note="Not required: propped construction, the props carry the steel girder and the wet concrete "
                                    "(IRC:22 cl. 604.1.1). The construction moment entered is not used.",
                               basis="IRC:22 cl. 601.1 and 604.1.1: in propped construction the main girder is basically "
                                     "unstressed until the props are removed; all loads then act on the composite section."))
    elif M:
        hs = high_shear(sb["Md_LT"] / 1e6, Mfd, Vc, Vd, Ze_fy, semi_steel)
        if hs["high"]:
            nt = (f"High shear V = {Vc:.0f} kN > 0.6 Vd: " + ("Semi-Compact, Mdv = Ze fy/γm0." if semi_steel else
                  f"Mdv = Md − β(Md − Mfd) ≤ 1.2 Ze fy/γm0, β = {hs['beta']:.3f}."))
        else:
            nt = "V ≤ 0.6 Vd: no reduction for shear (IRC:24 cl. 509.2.1.2)."
        if not rows:
            nt += " No Construction combination entered: γ × (steel girder + wet concrete) is used."
        recs.append(chk("flex_construction", f"Construction stage moment, {src}",
                        ("bending_steel", "ltb_strength", "high_shear_steel"),
                        "M ≤ Md,LT (reduced to Mdv if V > 0.6 Vd)",
                        {"M": (abs(M), "kNm"), "V": (Vc, "kN"), "0.6 Vd": (0.6 * Vd, "kN"), "Md,LT": (sb["Md_LT"] / 1e6, "kNm")},
                        abs(M), "kNm", min(hs["Mdv"], sb["Md_LT"] / 1e6), note=nt,
                        basis="Construction combination of IRC:6 Table B.3 on the steel section alone. Where V > 0.6 Vd "
                              "the moment capacity is reduced as IRC:24 cl. 509.2.1.3 and 510.2."))
        recs[-1].result_sym, recs[-1].limit_sym = "M", ("Mdv" if hs["high"] else "Md,LT")
    cs = composite_strength(ctx)
    ccls = composite_class(ctx)
    semi = ccls is SectionClass.SEMI_COMPACT
    cname = {1: "within the slab", 2: "within the top flange", 3: "within the web"}[cs["case"]]
    recs.append(plastic_mp_record(ctx, cs, ccls))
    hyb = max(ctx.fy_top, ctx.fy_bot) > ctx.fy_web + 1e-6
    recs.append(info("hybrid_rh", "Hybrid section factor Rh", ("hybrid",), "fn = Rh fy / γm; Rh = 1.0 for a homogeneous section",
                     {"fy top": (ctx.fy_top, "MPa"), "fy web": (ctx.fy_web, "MPa"), "fy bottom": (ctx.fy_bot, "MPa")}, 1.0, "",
                     note=("Flanges and web are the same steel grade; fy differs only with plate thickness, so the "
                           "section is homogeneous: Rh = 1.0." if hyb else "Homogeneous section: Rh = 1.0.")
                          + " The plastic moment uses the least fy of the plates.",
                     basis="IRC:22 cl. 603.4 and Annex I.4: Rh applies to hybrid sections with higher-grade flanges that "
                           "cannot reach the plastic moment; for homogeneous sections Rh = 1.0 and it is not applied to "
                           "Plastic or Compact sections."))
    recs[-1].result_sym = "Rh"
    recs.append(info("shear_connection", "Degree of shear connection", ("partial_shear", "connector_full"),
                     "Full shear connection (Table I.1)", {}, 1.0, "",
                     note="Mp above assumes full shear connection; Module 8 checks the studs for it (cl. 606.4.1.1). "
                          "Partial shear connection (Annex I.1.2) is not used.",
                     basis="IRC:22 Annex I.1.1: Table I.1 moments are for full shear connection; a design with fewer "
                           "connectors needs the partial shear interaction of Annex I.1.2."))
    Ze_c = min(ctx.short.Zbot, ctx.short.Ztop_girder)
    Ze_fy_c = Ze_c * ctx.fy_min / i.gamma_m0 / 1e6
    for ctype in ("ULS", "Seismic"):
        rws = ctx.rows(ctype)
        r = governing(rws, "My")
        if r is None:
            continue
        sag = [x for x in rws if x.My > 0]
        if sag and r.My > 0:      # every sagging row with its own concurrent shear (QA v0.13.10): the highest M / Mdv governs
            r = max(sag, key=lambda x: x.My / max(high_shear(cs["Mp"] / 1e6, cs["Mfd"] / 1e6, abs(x.Vz), Vd, Ze_fy_c, semi)["Mdv"], 1e-9))
        if r.My < 0:
            recs.append(CalcRecord(key=f"flex_{ctype.lower()}", title=f"Hogging moment, {ctype} ({r.name})", clause=cite("hogging"),
                                   formula="", values={"M": (r.My, "kNm")}, result=r.My, unit="kNm", verdict=Verdict.WARN,
                                   note="The governing moment is hogging. This version checks sagging of simply supported girders only; check the sign of My.",
                                   basis="Hogging strength (IRC:22 Annex I.3) needs the deck reinforcement and is planned with "
                                         "continuous girders. A simply supported girder has no hogging, so the sign is flagged."))
            continue
        Md = cs["Mp"] / 1e6
        V = abs(r.Vz)
        hs = high_shear(Md, cs["Mfd"] / 1e6, V, Vd, Ze_fy_c, semi)
        if not hs["high"]:
            note = "V ≤ 0.6 Vd: no reduction for shear."
        elif semi:
            note = f"High shear V = {V:.0f} kN > 0.6 Vd and the section is Semi-Compact: Mdv = Ze fy/γm0."
        else:
            note = f"High shear V = {V:.0f} kN > 0.6 Vd: Mdv = Md − β(Md − Mfd) ≤ 1.2 Ze fy/γm0, β = {hs['beta']:.3f}."
        vals = {"M": (r.My, "kNm"), "Md": (Md, "kNm"), "V": (V, "kN"), "0.6 Vd": (0.6 * Vd, "kN")}
        if hs["high"]:
            vals.update({"Mfd": (cs["Mfd"] / 1e6, "kNm"), "Ze": (Ze_c, "mm3"), "Mdv": (hs["Mdv"], "kNm")})
        recs.append(chk(f"flex_{ctype.lower()}", f"Sagging moment, {ctype} ({r.name})", ("plastic_moment", "shear_bending"),
                        "M ≤ Md" + (" (Mdv under high shear)" if hs["high"] else ""), vals,
                        r.My, "kNm", hs["Mdv"], note=note,
                        basis="IRC:22 cl. 603.3.3.3 (IRC:SP:120 C.3.3.3.3): no reduction while V ≤ 0.6 Vd. Above it, "
                              "Plastic/Compact: Mdv = Md − β(Md − Mfd) ≤ 1.2 Ze fy/γm0 with β = (2V/Vd − 1)² and Mfd the "
                              "plastic strength without the shear area (web); Semi-Compact: Mdv = Ze fy/γm0, with Ze the "
                              "elastic modulus of the whole (short-term composite) section at the steel fibre."))
        rc = recs[-1]
        rc.result_sym, rc.limit_sym = "M", ("Mdv" if hs["high"] else "Md")
        rc.steps = [Step("Md", "Md = Mp (plastic moment of resistance above)", "", Md, "kNm"),
                    Step("0.6 Vd", "0.6 × Vd", f"0.6 × {n(Vd)}", 0.6 * Vd, "kN"),
                    Step("", text=(f"V = {n(V)} kN ≤ 0.6 Vd = {n(0.6 * Vd)} kN, hence no reduction of moment capacity for shear."
                                   if not hs["high"] else f"V = {n(V)} kN > 0.6 Vd = {n(0.6 * Vd)} kN, hence high shear."))]
        if hs["high"] and not semi:
            rc.steps += [Step("β", "β = (2V/Vd − 1)²", f"(2 × {n(V)} / {n(Vd)} − 1)²", hs["beta"], ""),
                         Step("Mdv", "Mdv = Md − β (Md − Mfd) ≤ 1.2 Ze fy/γm0", f"{n(Md)} − {n(hs['beta'])} × ({n(Md)} − {n(cs['Mfd'] / 1e6)})", hs["Mdv"], "kNm")]
        elif hs["high"]:
            rc.steps += [Step("Mdv", "Mdv = Ze fy / γm0 (Semi-Compact)", f"{n(Ze_c)} × {n(ctx.fy_min)} / {n(i.gamma_m0, 2)} × 10⁻⁶", hs["Mdv"], "kNm")]
    return recs + unused_forces(ctx)
