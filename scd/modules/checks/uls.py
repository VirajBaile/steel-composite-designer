"""Modules 4 and 5: ULS flexure and ULS shear of the composite I-girder (IRC:22-2015, IRC:24-2010)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict
from scd.modules.section_properties.classification import SectionClass, classify_section

from . import formulas as F
from .common import chk, governing, info
from .context import Ctx, steel_rects_revised


# ------------------------------------------------------------------ shear strength
def shear_strength(ctx: Ctx, Nf_top: float = 0.0, Nf_bot: float = 0.0) -> dict:
    i = ctx.inp
    d, tw, fyw, c = ctx.d_eff, ctx.g.web_t, ctx.fy_web, i.stiffener_spacing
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
    candidates = [out["Vd_p"], out["Vd_cr"]] + ([out["Vd_tf"]] if out["tf_ok"] else [])
    out["Vd"] = min(candidates)
    return out


def _flange_forces(ctx: Ctx, ctype: str, row) -> tuple[float, float]:
    s = ctx.stresses(ctype, row)
    a_top = sum(p.b * p.t for p in ctx.g.top)
    a_bot = sum(p.b * p.t for p in ctx.g.bottom)
    return s["girder_top"] * a_top, s["girder_bot"] * a_bot


def run_shear(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    rows = [("ULS", r) for r in ctx.rows("ULS")] + [("Seismic", r) for r in ctx.rows("Seismic")]
    gov_m = max(rows, key=lambda t: abs(t[1].My), default=None)
    Nf = _flange_forces(ctx, *gov_m) if gov_m else (0.0, 0.0)
    s = shear_strength(ctx, *Nf)
    recs.append(info("shear_plastic", "Plastic shear resistance", ("vertical_shear", "shear_steel"),
                     "Vd = Av fyw / (√3 γm0), Av = d tw",
                     {"d": (s["d"], "mm"), "tw": (s["tw"], "mm"), "fyw": (s["fyw"], "MPa"), "γm0": (i.gamma_m0, "")},
                     s["Vd_p"] / 1e3, "kN",
                     note="d is the web depth with the ineffective strip removed." if ctx.hole else ""))
    recs.append(info("shear_buckling", "Shear buckling, simple post-critical method", ("vertical_shear", "shear_steel"),
                     "Kv; τcr,e = Kv π² E / [12(1-μ²)(d/tw)²]; λw = √(fyw/(√3 τcr,e)); Vd = d tw τb / γm0",
                     {"c": (s["c"], "mm"), "Kv": (s["Kv"], ""), "τcr,e": (s["tau_cre"], "MPa"),
                      "λw": (s["lam_w"], ""), "τb": (s["tau_b"], "MPa")},
                     s["Vd_cr"] / 1e3, "kN",
                     note="No intermediate stiffeners: Kv = 5.35." if s["c"] <= 0 else ""))
    if s["tf_ok"]:
        recs.append(info("shear_tension_field", "Shear buckling, tension field method", ("vertical_shear", "shear_steel"),
                         "φ = tan⁻¹(d/c)/1.5; fv = √(fyw² − 3τb² + ψ²) − ψ; Vtf = Av τb + 0.9 wtf tw fv sinφ ≤ Vp",
                         {"φ": (s["tf_phi_deg"], "°"), "Mfr,c": (s["Mfr_c"] / 1e6, "kNm"), "Mfr,t": (s["Mfr_t"] / 1e6, "kNm"),
                          "sc": (s["tf_sc"], "mm"), "st": (s["tf_st"], "mm"), "wtf": (s["tf_wtf"], "mm"),
                          "fv": (s["tf_fv"], "MPa")},
                         s["Vd_tf"] / 1e3, "kN", note="Flange forces Nf from the governing ULS moment."))
    elif s["c"] > 0:
        recs.append(info("shear_tension_field", "Tension field method not used", ("vertical_shear",), "1.0 ≤ c/d ≤ 3.0",
                         {"c/d": (s["c"] / s["d"], "")}, s["c"] / s["d"], "",
                         note="IRC:SP:120 C.3.3.3.2: use only when 1.0 ≤ c/d ≤ 3.0."))
    recs.append(info("shear_vd", "Design shear strength Vd (least of the methods)", ("vertical_shear",),
                     "Vd = min(Vd plastic, Vd post-critical, Vd tension field)", {}, s["Vd"] / 1e3, "kN"))
    for ctype in ("ULS", "Seismic", "Construction"):
        r = governing(ctx.rows(ctype), "Vz")
        if r is None:
            continue
        recs.append(chk(f"shear_{ctype.lower()}", f"Vertical shear, {ctype} ({r.name})", ("vertical_shear",),
                        "V ≤ Vd", {"V": (abs(r.Vz), "kN"), "Vd": (s["Vd"] / 1e3, "kN")},
                        abs(r.Vz), "kN", s["Vd"] / 1e3))
    ctx_cache = getattr(ctx, "_cache", {})
    ctx_cache["shear"] = s
    ctx._cache = ctx_cache
    return recs


# ------------------------------------------------------------------ flexure
def steel_bending(ctx: Ctx) -> dict:
    i = ctx.inp
    rects = steel_rects_revised(ctx)
    Zp = F.plastic_modulus(rects)
    Ze = min(ctx.steel.Ztop_girder, ctx.steel.Zbot)
    cls, _ = classify_section(ctx.g, composite=False)
    semi = cls in (SectionClass.SEMI_COMPACT, SectionClass.SLENDER)
    beta = Ze / Zp if semi else 1.0
    fy = ctx.fy_min
    Md = min(beta * Zp * fy / i.gamma_m0, 1.2 * Ze * fy / i.gamma_m0)
    top, bot = ctx.g.top[0], ctx.g.bottom[0]
    p = F.i_girder_ltb_props(top.b, ctx.g.t_top, bot.b, ctx.g.t_bottom, ctx.g.web_d,
                             ctx.g.web_t, ctx.steel.ytop_girder)
    Mcr = F.mcr_general(ctx.Es, ctx.G, p["Iy"], p["Iw"], p["It"], i.L_LT, i.K_LT, i.Kw_LT, i.c1, i.c2, i.c3,
                        p["yg"], p["yj"])
    lt = F.ltb_strength(beta, Zp, fy, Mcr, ctx.g.flange_type == "welded", i.gamma_m0)
    out = {k: v for k, v in lt.items() if k != "Md"}
    out.update({"Zp": Zp, "Ze": Ze, "cls": cls, "beta": beta, "fy": fy, "Md": Md, "ltb": p, "Mcr": Mcr,
                "Md_LT": min(lt["Md"], Md)})
    return out


def composite_strength(ctx: Ctx) -> dict:
    i, g, dk = ctx.inp, ctx.g, ctx.deck
    As = ctx.steel.A
    Af = sum(p.b * p.t for p in g.top)
    dc = ctx.steel.ytop_girder + dk.haunch + dk.t / 2
    r = F.composite_mp(As=As, Af=Af, beff=dk.b_eff, ds=dk.t, bf=g.top[0].b, tf=g.t_top, tw=g.web_t, dc=dc,
                       fy=ctx.fy_min, fck=ctx.fck, gamma_m=i.gamma_m0, gamma_c=i.gamma_c, alpha_cc=i.alpha_cc)
    r.update({"As": As, "Af": Af, "dc": dc})
    # Mfd: plastic moment without the shear area (web), for the high-shear reduction
    rf = F.composite_mp(As=As - ctx.d_eff * g.web_t, Af=Af, beff=dk.b_eff, ds=dk.t, bf=g.top[0].b, tf=g.t_top,
                        tw=1e-6, dc=dc, fy=ctx.fy_min, fck=ctx.fck, gamma_m=i.gamma_m0, gamma_c=i.gamma_c,
                        alpha_cc=i.alpha_cc)
    r["Mfd"] = min(rf["Mp"], r["Mp"]) if rf["case"] in (1, 2) else 0.0
    return r


def run_flexure(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    sb = steel_bending(ctx)
    shear = getattr(ctx, "_cache", {}).get("shear") or shear_strength(ctx)
    Vd = shear["Vd"] / 1e3
    recs.append(info("steel_md", "Design bending strength, steel section (construction)", ("bending_steel",),
                     "Md = βb Zp fy / γm0 ≤ 1.2 Ze fy / γm0; βb = Ze/Zp for Semi-Compact",
                     {"Zp": (sb["Zp"], "mm3"), "Ze": (sb["Ze"], "mm3"), "βb": (sb["beta"], ""), "fy": (sb["fy"], "MPa")},
                     sb["Md"] / 1e6, "kNm",
                     note=f"Steel-stage class {sb['cls'].label}; revised section (ineffective web removed)."
                     if ctx.hole else f"Steel-stage class {sb['cls'].label}."))
    p = sb["ltb"]
    recs.append(info("ltb_mcr", "Elastic critical moment Mcr", ("ltb_mcr",),
                     "Mcr = c1 π²EIy/(KL)² {[(K/Kw)² Iw/Iy + G It (KL)²/(π²EIy) + (c2yg − c3yj)²]^0.5 − (c2yg − c3yj)}",
                     {"LLT": (i.L_LT, "mm"), "K": (i.K_LT, ""), "c1": (i.c1, ""), "c2": (i.c2, ""), "c3": (i.c3, ""),
                      "Iy": (p["Iy"], "mm4"), "Iw": (p["Iw"], "mm6"), "It": (p["It"], "mm4"),
                      "yg": (p["yg"], "mm"), "yj": (p["yj"], "mm"), "βf": (p["beta_f"], "")},
                     sb["Mcr"] / 1e6, "kNm"))
    recs.append(info("ltb_md", "Bending strength with lateral torsional buckling", ("ltb_strength", "lateral_buckling"),
                     "λLT = √(βb Zp fy / Mcr); φLT = 0.5[1 + αLT(λLT − 0.2) + λLT²]; χLT = 1/[φLT + √(φLT² − λLT²)] ≤ 1; "
                     "Md = βb Zp χLT fy / γm0",
                     {"λLT": (sb["lam_LT"], ""), "αLT": (sb["alpha_LT"], ""), "φLT": (sb["phi_LT"], ""),
                      "χLT": (sb["chi_LT"], ""), "fbd": (sb["fbd"], "MPa")},
                     sb["Md_LT"] / 1e6, "kNm"))
    rows = ctx.rows("Construction")
    if rows:
        r = governing(rows, "My")
        M = r.My
        src = f"Construction ({r.name})"
    else:
        uls = ctx.rows("ULS")
        M = max((ctx.split("ULS", r)["steel"] for r in uls), default=0.0, key=abs)
        src = "steel stage of the ULS combinations"
    if M:
        recs.append(chk("flex_construction", f"Construction stage moment, {src}", ("bending_steel", "ltb_strength"),
                        "M ≤ Md,LT", {"M": (abs(M), "kNm"), "Md,LT": (sb["Md_LT"] / 1e6, "kNm")},
                        abs(M), "kNm", sb["Md_LT"] / 1e6,
                        note="" if rows else "No Construction combination entered: γ x (steel girder + wet concrete) is used."))
    cs = composite_strength(ctx)
    cname = {1: "within the slab", 2: "within the top flange", 3: "within the web"}[cs["case"]]
    recs.append(info("plastic_mp", "Plastic moment of resistance, composite section", ("plastic_moment", "semi_compact_mp", "partial_factors"),
                     ["Mp = As fy (dc + 0.5ds − λxu/2)/γm",
                      "Mp = fy[As{dc + 0.5ds(1 − λ)} − bf(xu − ds){xu + (1 − λ)ds}]/γm",
                      "Mp = fy[As{dc + 0.5ds(1 − λ)} − 2Af{0.5tf + (1 − λ/2)ds} − tw(xu − ds − tf){xu + (1 − λ)ds + tf}]/γm"][cs["case"] - 1],
                     {"As": (cs["As"], "mm2"), "Af": (cs["Af"], "mm2"), "beff": (ctx.deck.b_eff, "mm"), "ds": (ctx.deck.t, "mm"),
                      "dc": (cs["dc"], "mm"), "fy": (ctx.fy_min, "MPa"), "fck": (ctx.fck, "MPa"), "a": (cs["a"], ""),
                      "xu": (cs["xu"], "mm")},
                     cs["Mp"] / 1e6, "kNm",
                     note=f"Plastic neutral axis {cname} (Table I.1 case {cs['case']}). "
                          + ("Semi-Compact steel section: As is the revised area with the ineffective web removed (Annex I.2)." if ctx.hole else "")))
    for ctype in ("ULS", "Seismic"):
        rws = ctx.rows(ctype)
        r = governing(rws, "My")
        if r is None:
            continue
        if r.My < 0:
            recs.append(CalcRecord(key=f"flex_{ctype.lower()}", title=f"Hogging moment, {ctype} ({r.name})", clause="",
                                   formula="", values={"M": (r.My, "kNm")}, result=r.My, unit="kNm", verdict=Verdict.WARN,
                                   note="The governing moment is hogging. This version checks sagging of simply supported girders only; check the sign of My."))
            continue
        Md = cs["Mp"] / 1e6
        V = abs(r.Vz)
        note = ""
        if V > 0.6 * Vd:
            beta = (2 * V / Vd - 1) ** 2
            Md = Md - beta * (Md - cs["Mfd"] / 1e6)
            note = f"High shear V = {V:.0f} kN > 0.6 Vd: Mdv = Md − β(Md − Mfd), β = {beta:.3f}."
        recs.append(chk(f"flex_{ctype.lower()}", f"Sagging moment, {ctype} ({r.name})", ("plastic_moment", "shear_bending"),
                        "M ≤ Md" + (" (reduced for shear)" if note else ""), {"M": (r.My, "kNm"), "Md": (Md, "kNm"), "V": (V, "kN")},
                        r.My, "kNm", Md, note=note or "V ≤ 0.6 Vd: no reduction for shear."))
    return recs
