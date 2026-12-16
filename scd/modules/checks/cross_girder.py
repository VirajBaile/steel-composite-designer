"""Module 13: end cross girder, in service and at jacking, with its jacking stiffeners (IRC:24-2010 cl. 509)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord
from scd.materials.is2062 import flange_fy, fy as fy_of
from scd.modules.section_properties.classification import SectionClass, classify_section
from scd.modules.section_properties.geometry import IGirder, Plate
from scd.modules.section_properties.stages import steel_props, steel_rects

from . import formulas as F
from .common import chk, info
from .stiffeners import _outstand, _strut

NAME = "End cross girder"


def cross_girder(inp, grade: str) -> IGirder:
    return IGirder([Plate(inp.cg_bt, inp.cg_tt)], inp.cg_D - inp.cg_tt - inp.cg_tb, inp.cg_tw,
                   [Plate(inp.cg_bb, inp.cg_tb)], grade=grade)


def cases(inp) -> list[tuple[str, float, float, str]]:
    """(name, M kNm, V kN, combination) for the two ULS cases of the design note."""
    gg, gq = inp.gamma_g, inp.gamma_q
    return [
        ("In service", gg * (inp.cg_M_dl + inp.cg_M_sidl) + gq * inp.cg_M_ll, gg * (inp.cg_V_dl + inp.cg_V_sidl) + gq * inp.cg_V_ll,
         "γg (self weight + deck + SIDL + WC) + γq LL"),
        ("Jacking", gg * (inp.cg_Mj_dl + inp.cg_Mj_sidl) + gq * inp.cg_Mj_cl,
         gg * (inp.cg_Vj_dl + inp.cg_Vj_sidl) + gq * inp.cg_Vj_cl, "γg (self weight + deck + SIDL + WC) + γq construction load"),
    ]


def _effective_flanges(g: IGirder, grade: str) -> tuple[IGirder, list[str]]:
    """Slender flange outstands cut back to the Semi-Compact limit 13.6 ε tf (welded, IRC:24 Table 2)."""
    notes = []
    for side, plates in (("Top", g.top), ("Bottom", g.bottom)):
        p = plates[0]
        eps = math.sqrt(250 / fy_of(grade, p.t))
        b_lim = 2 * 13.6 * eps * p.t + g.web_t
        if p.b > b_lim:
            notes.append(f"{side} flange outstand is slender: width {p.b:.0f} mm taken as {b_lim:.0f} mm in the strength "
                         "checks.")
            plates[0] = Plate(b_lim, p.t)
    return g, notes


def run_cross_girder(inp, design, grade: str) -> list[CalcRecord]:
    g = cross_girder(inp, grade)
    errs = g.validate()
    if errs:
        raise ValueError("End cross girder: " + " ".join(errs))
    recs: list[CalcRecord] = []
    b_top, b_bot = g.top[0].b, g.bottom[0].b
    g, notes = _effective_flanges(g, grade)
    if notes:
        recs.append(info("cg_eff_flange", "Effective flange width (slender outstand)", ("class_steel", "slender_web"),
                         "b ≤ 2 x 13.6 ε tf + tw (Semi-Compact limit, welded outstand)",
                         {"top flange": (b_top, "mm"), "top used": (g.top[0].b, "mm"), "bottom flange": (b_bot, "mm"),
                          "bottom used": (g.bottom[0].b, "mm")}, g.top[0].b, "mm", note=" ".join(notes),
                         basis="A slender compression outstand is reduced to the width that meets the Semi-Compact limit of "
                               "IRC:24 Table 2, the same treatment as the slender web of the main girder (IRC:22 cl. "
                               "603.1.3(4)); the design note restricts the top flange width in the same way."))
    E, G, nu, gm0 = design.Es, design.G, design.nu, inp.gamma_m0
    fyw = fy_of(grade, g.web_t)
    fy = min(flange_fy(grade, g.top), fyw, flange_fy(grade, g.bottom))
    d, tw = g.web_d, g.web_t
    cls, _ = classify_section(g, composite=False)
    sp = steel_props(g)
    Zp = F.plastic_modulus(steel_rects(g))
    Ze = min(sp.Ztop_girder, sp.Zbot)
    semi = cls in (SectionClass.SEMI_COMPACT, SectionClass.SLENDER)
    recs.append(info("cg_section", "End cross girder section", ("class_steel",),
                     "Welded plate girder; class by IRC:24 Table 2",
                     {"top flange": (g.top[0].b, "mm"), "tt": (g.t_top, "mm"), "D": (g.depth, "mm"), "tw": (tw, "mm"),
                      "bottom flange": (g.bottom[0].b, "mm"), "tb": (g.t_bottom, "mm"), "A": (sp.A, "mm2"), "I": (sp.I, "mm4"),
                      "Ze": (Ze, "mm3"), "Zp": (Zp, "mm3"), "fy": (fy, "MPa")}, float(cls.value), "",
                     note=f"Section class: {cls.label}.",
                     basis="The end cross girder is a steel plate girder: classified by IRC:24 cl. 503.7, Table 2 with ε = "
                           "√(250/fy). A slender section is designed as Semi-Compact on its effective section."))
    # Shear (IRC:24 cl. 509.4): plastic and simple post-critical
    Vp = F.shear_plastic(d, tw, fyw) / gm0 / 1e3
    pc = F.shear_post_critical(d, tw, fyw, inp.cg_c, E, nu)
    Vcr = pc["Vcr"] / gm0 / 1e3
    Vd = min(Vp, Vcr)
    recs.append(info("cg_vd", "Design shear strength of the end cross girder", ("shear_steel", "shear_area"),
                     "Vd = min(d tw fyw/√3, d tw τb) / γm0",
                     {"d": (d, "mm"), "tw": (tw, "mm"), "c": (inp.cg_c, "mm"), "Kv": (pc["Kv"], ""),
                      "τcr,e": (pc["tau_cre"], "MPa"), "λw": (pc["lam_w"], ""), "τb": (pc["tau_b"], "MPa"),
                      "Vp/γm0": (Vp, "kN"), "Vcr/γm0": (Vcr, "kN")}, Vd, "kN",
                     basis="IRC:24 cl. 509.4.1 plastic shear and cl. 509.4.2.2(a) simple post-critical method (Kv for the "
                           "stiffener spacing c); the tension field is not relied on, as in Module 5."))
    beta = Ze / Zp if semi else 1.0
    Md = min(beta * Zp * fy / gm0, 1.2 * Ze * fy / gm0) / 1e6
    lt = F.i_girder_ltb_props(g.top[0].b, g.t_top, g.bottom[0].b, g.t_bottom, d, tw, sp.ytop_girder)
    Mcr = F.mcr_general(E, G, lt["Iy"], lt["Iw"], lt["It"], inp.cg_L_LT, 1.0, 1.0, inp.cg_c1, inp.cg_c2, inp.cg_c3, lt["yg"], lt["yj"])
    lb = F.ltb_strength(beta, Zp, fy, Mcr, True, gm0)
    Md_lt = min(lb["Md"] / 1e6, Md)
    recs.append(info("cg_md", "Design bending strength with lateral torsional buckling", ("bending_steel", "ltb_strength", "ltb_mcr"),
                     "Md = βb Zp fy/γm0 ≤ 1.2 Ze fy/γm0; Md,LT = βb Zp χLT fy/γm0",
                     {"βb": (beta, ""), "LLT": (inp.cg_L_LT, "mm"), "Mcr": (Mcr / 1e6, "kNm"), "λLT": (lb["lam_LT"], ""),
                      "χLT": (lb["chi_LT"], ""), "Md": (Md, "kNm")}, Md_lt, "kNm",
                     basis="IRC:24 cl. 509.2.1.2 (βb = Ze/Zp for a Semi-Compact section) and cl. 509.2.2 with Mcr from "
                           "Annex C (own c1, c2, c3 from Table C.1, K = Kw = 1); welded section αLT = 0.49. The top flange is "
                           "taken as laterally unrestrained over LLT in both cases (conservative in service)."))
    for name, M, V, combo in cases(inp):
        tag = "svc" if name == "In service" else "jack"
        recs.append(chk(f"cg_v_{tag}", f"Shear, {name.lower()}", ("shear_steel", "load_factors"), "V ≤ Vd",
                        {"V": (V, "kN"), "Vd": (Vd, "kN")}, V, "kN", Vd, note=f"V = {combo}.",
                        basis="Factored with IRC:6 Annex B Table B.1 (γg on permanent loads, γq on live or construction "
                              "load; no live load on the bridge while it is jacked, as the design note)."))
        hs = V > 0.6 * Vd
        Mcap = Md_lt
        note = ""
        if hs:
            Mdv = Ze * fy / gm0 / 1e6 if semi else Md
            Mcap = min(Md_lt, Mdv)
            note = "V > 0.6 Vd: high shear, Mdv applies (IRC:24 cl. 509.2.1.3)."
        recs.append(chk(f"cg_m_{tag}", f"Bending, {name.lower()}", ("bending_steel", "ltb_strength", "high_shear_steel"),
                        "M ≤ min(Md, Md,LT) (Mdv when V > 0.6 Vd)",
                        {"M": (M, "kNm"), "V/Vd": (V / Vd, ""), "Md": (Md, "kNm"), "Md,LT": (Md_lt, "kNm")}, M, "kNm", Mcap,
                        note=note or "V ≤ 0.6 Vd: no reduction for shear.",
                        basis="IRC:24 cl. 509.2.1.2 low shear; above 0.6 Vd the design bending strength under high shear "
                              "of cl. 509.2.1.3 / 510.2 applies (Ze fy/γm0 for a Semi-Compact section)."))
    recs += _jacking(inp, g, grade, E)
    return recs


def _jacking(inp, g: IGirder, grade: str, E: float) -> list[CalcRecord]:
    recs: list[CalcRecord] = []
    gm0 = inp.gamma_m0
    _, _, R, _ = cases(inp)[1]
    tw, d = g.web_t, g.web_d
    fyw = fy_of(grade, tw)
    n2 = 2.5 * g.t_bottom
    Fw = (inp.cg_js_b1 + n2) * tw * fyw / gm0 / 1e3
    recs.append(info("cg_js_web", "Local capacity of the cross girder web over the jack", ("web_crippling",),
                     "Fw = (b1 + n2) tw fyw / γm0; n2 = 2.5 tf",
                     {"b1": (inp.cg_js_b1, "mm"), "n2": (n2, "mm"), "tw": (tw, "mm"), "jacking reaction": (R, "kN")}, Fw, "kN",
                     note="Jacking stiffeners are required." if R > Fw else "The web alone carries the jacking reaction.",
                     basis="IRC:24 cl. 509.7.4: stiff bearing length b1 of the jack head, dispersion 1:2.5 through the flange."))
    tq, b, n = inp.cg_js_t, inp.cg_js_b, int(inp.cg_js_pairs)
    fyq = fy_of(grade, tq)
    recs.append(_outstand("cg_js_outstand", "Jacking stiffener outstand", b, tq, fyq))
    b_eff = min(b, 14 * tq * math.sqrt(250 / fyq))
    Aq = n * 2 * b * tq
    Fpsd = Aq * fyq / (0.8 * gm0) / 1e3
    recs.append(chk("cg_js_bearing", "Bearing strength of jacking stiffeners", ("bearing_stiffener", "bearing_design"),
                    "R − Fw ≤ Fpsd = Aq fyq / (0.8 γm0)",
                    {"R": (R, "kN"), "Fw": (Fw, "kN"), "Aq": (Aq, "mm2"), "fyq": (fyq, "MPa")}, max(R - Fw, 0.0), "kN", Fpsd,
                    basis="IRC:24 cl. 509.7.5.2 and 509.7.6: the stiffener carries the reaction less the local web capacity."))
    s = _strut(tq, b_eff, tw, n, d, fyq, E, gm0)
    recs.append(chk("cg_js_buckling", "Buckling of jacking stiffeners", ("bearing_stiffener", "stiff_buckling", "compression"),
                    "R ≤ Fxd = A fcd (curve c, KL = 0.7 L)",
                    {"A": (s["A"], "mm2"), "r": (s["r"], "mm"), "KL/r": (s["lam"], ""), "fcd": (s["fcd"], "MPa")}, R, "kN",
                    s["Fd"] / 1e3,
                    basis="IRC:24 cl. 509.7.5.1 with cl. 509.7.1.5: core area plus 20 tw of web each side, strut curve c, "
                          "KL = 0.7 L with the flanges restrained."))
    c = inp.cg_c
    Is_req = 0.75 * d * tw ** 3 if c / d >= math.sqrt(2) else 1.5 * d ** 3 * tw ** 3 / c ** 2
    Is = n * tq * (2 * b_eff + tw) ** 3 / 12
    recs.append(chk("cg_js_is", "Minimum stiffness of jacking stiffeners", ("int_stiffener",),
                    "Is ≥ 1.5 d³ tw³ / c² (c/d < √2) or 0.75 d tw³", {"c/d": (c / d, ""), "Is": (Is, "mm4")},
                    Is_req, "mm4", Is,
                    basis="IRC:24 cl. 509.7.2.4, as the design note: a load-carrying stiffener must also meet the minimum "
                          "stiffness of a transverse web stiffener."))
    return recs


__all__ = ["run_cross_girder", "cross_girder", "cases", "NAME"]
