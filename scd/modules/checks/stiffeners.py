"""Module 9: web stiffeners (IRC:24-2010 cl. 509.7, called up by IRC:22-2015)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite
from scd.materials.is2062 import fy as fy_of

from . import formulas as F
from .common import chk, info, warn
from .context import Ctx

ALPHA_C = 0.49     # buckling curve c (IRC:24 cl. 509.7.1.5)


def _strut(tq: float, b: float, tw: float, n_pairs: int, L: float, fy: float, E: float, gm0: float, k: float = 0.7):
    """Stiffener pair(s) on both faces with 20 tw of web on each side of the centreline."""
    web_len = 40 * tw
    A = n_pairs * 2 * b * tq + web_len * tw
    I = n_pairs * tq * (2 * b + tw) ** 3 / 12 + web_len * tw ** 3 / 12
    r = math.sqrt(I / A)
    KL = k * L
    f = F.fcd(fy, KL / r, E, ALPHA_C, gm0)
    return {"A": A, "I": I, "r": r, "KL": KL, "lam": KL / r, "fcd": f, "Fd": A * f}


def _outstand(key, title, b, tq, fy):
    eps = math.sqrt(250 / fy)
    return chk(key, title, ("stiff_outstand",), "b ≤ 20 tq ε (14 tq ε taken in the design if larger)",
               {"b": (b, "mm"), "tq": (tq, "mm"), "ε": (eps, "")}, b, "mm", 20 * tq * eps,
               note="Outstand above 14 tq ε is ignored in the strength checks." if b > 14 * tq * eps else "",
               basis="IRC:24 cl. 509.7.1.2: unless the outer edge is stiffened the outstand shall not exceed 20 tq ε; "
                     "between 14 tq ε and 20 tq ε the design uses a core section with an outstand of 14 tq ε. "
                     "ε = √(250/fy) with fy of the stiffener plate (IS 2062 Table 2).")


def run_web_thickness(ctx: Ctx) -> list[CalcRecord]:
    """Minimum web thickness, IRC:24 cl. 509.6.1 (also governs stiffener spacing, cl. 509.7.2.2)."""
    g, c = ctx.g, ctx.inp.stiffener_spacing
    d, tw = g.web_d, g.web_t
    ew = math.sqrt(250 / ctx.fy_web)
    ef = math.sqrt(250 / ctx.fy_top)
    if c <= 0 or c > 3 * d:
        lhs, lim, case = d / tw, 200 * ew, "unstiffened (no stiffeners or c > 3d): d/tw ≤ 200 εw"
    elif c >= d:
        lhs, lim, case = d / tw, 200 * ew, "3d ≥ c ≥ d: d/tw ≤ 200 εw"
    elif c >= 0.74 * d:
        lhs, lim, case = c / tw, 200 * ew, "0.74d ≤ c < d: c/tw ≤ 200 εw"
    else:
        lhs, lim, case = d / tw, 270 * ew, "c < 0.74d: d/tw ≤ 270 εw"
    recs = [chk("web_thk_service", "Web thickness, serviceability", ("web_thk_service", "stiff_spacing"), case,
                {"d": (d, "mm"), "tw": (tw, "mm"), "c": (c, "mm"), "εw": (ew, "")}, lhs, "", lim,
                basis="IRC:24 cl. 509.6.1.1(a)/(b) for a web with transverse stiffeners only. Cl. 509.7.2.2 requires the "
                      "spacing of intermediate stiffeners to comply with this clause. The gross web depth is used.")]
    if c > 0 and c < 1.5 * d:
        lim2, case2 = 345 * ef, "c < 1.5d: d/tw ≤ 345 εf"
    else:
        lim2, case2 = 345 * ef ** 2, ("no stiffeners: d/tw ≤ 345 εf²" if c <= 0 else "c ≥ 1.5d: d/tw ≤ 345 εf²")
    recs.append(chk("web_thk_flange", "Web thickness, compression flange buckling", ("web_thk_flange",), case2,
                    {"d": (d, "mm"), "tw": (tw, "mm"), "εf": (ef, "")}, d / tw, "", lim2,
                    basis="IRC:24 cl. 509.6.1.2: the web must be thick enough to stop the compression flange buckling "
                          "into it; εf = √(250/fyf) of the compression (top) flange."))
    return recs


def run_intermediate(ctx: Ctx, shear: dict) -> list[CalcRecord]:
    """Intermediate transverse stiffeners at one location; shear = ULS shear strength results."""
    i, g, recs = ctx.inp, ctx.g, []
    c = i.stiffener_spacing
    if c <= 0:
        return [info("stiff_int_none", "Intermediate stiffeners not provided", ("int_stiffener",),
                     "Kv = 5.35 (stiffeners at supports only)", {}, 0.0, "",
                     basis="With stiffeners at the supports only, the web is designed as unstiffened (IRC:24 cl. 509.4.2.2(a))."),
                ]
    tq, b, tw, d = i.int_stiff_t, i.int_stiff_b, g.web_t, g.web_d
    fyq = fy_of(g.grade, tq)
    recs.append(_outstand("stiff_int_outstand", "Intermediate stiffener outstand", b, tq, fyq))
    b_eff = min(b, 14 * tq * math.sqrt(250 / fyq))
    root2 = math.sqrt(2)
    Is_req = 0.75 * d * tw ** 3 if c / d >= root2 else 1.5 * d ** 3 * tw ** 3 / c ** 2
    Is = tq * (2 * b_eff + tw) ** 3 / 12
    recs.append(chk("stiff_int_is", "Minimum stiffness of intermediate stiffeners", ("int_stiffener",),
                    "Is ≥ 0.75 d tw³ (c/d ≥ √2), Is ≥ 1.5 d³ tw³ / c² (c/d < √2)",
                    {"c/d": (c / d, ""), "Is required": (Is_req, "mm4"), "tq": (tq, "mm"), "b": (b_eff, "mm")},
                    Is_req, "mm4", Is, note="Is about the web centreline, stiffeners on both faces.",
                    basis="IRC:24 cl. 509.7.2.4. The PDF text of the threshold reads 'c/d ≥ 2'; the √2 of IS 800:2007 "
                          "cl. 8.7.2.4 and of the IRC:SP:120 worked example 9(A) ('c/d = 0.76 < √2') is used. tw is the "
                          "actual web thickness, which is not less than the minimum the clause refers to, so the "
                          "requirement is conservative."))
    rows = ctx.rows("ULS") + ctx.rows("Seismic")
    V = max((abs(r.Vz) for r in rows), default=0.0)
    Vcr = shear["Vcr"] / 1e3
    Fq = max(V - Vcr / i.gamma_m0, 0.0)
    s = _strut(tq, b_eff, tw, 1, d, fyq, ctx.Es, i.gamma_m0)
    recs.append(chk("stiff_int_buckling", "Buckling of intermediate stiffener", ("int_stiff_buckling", "stiff_buckling", "compression"),
                    "Fq = V − Vcr/γm0 ≤ Fqd = A fcd (curve c, KL = 0.7 L)",
                    {"V": (V, "kN"), "Vcr": (Vcr, "kN"), "A": (s["A"], "mm2"), "r": (s["r"], "mm"), "KL/r": (s["lam"], ""),
                     "fcd": (s["fcd"], "MPa")}, Fq, "kN", s["Fd"] / 1e3,
                    note="V ≤ Vcr/γm0: no force in the stiffener (as IRC:SP:120 worked example 9(A))." if Fq == 0 else "",
                    basis="IRC:24 cl. 509.7.2.5: stiffeners not carrying external loads are checked for Fq = V − Vcr/γm0 "
                          "≤ Fqd. Fqd by cl. 509.7.1.5: strut curve c (cl. 507.1.2.1), core stiffener area plus 20 tw of web "
                          "each side of the centreline, effective length 0.7 L, buckling about the axis parallel to the web."))
    # connection to the web, cl. 509.7.2.6
    qreq = tw ** 2 / (5 * b_eff)                      # kN/mm
    fwd = min(ctx.weld_fu, ctx.fu) / (math.sqrt(3) * ctx.gamma_mw)
    qcap = 2 * 0.7 * i.stiff_weld * fwd / 1e3          # kN/mm, two fillets
    recs.append(chk("stiff_int_weld", "Weld of intermediate stiffener to web", ("stiff_connection", "fillet_weld"),
                    "q = tw² / (5 bs) ≤ 2 × 0.7 s fwd", {"tw": (tw, "mm"), "bs": (b_eff, "mm"), "s": (i.stiff_weld, "mm"),
                                                         "fwd": (fwd, "MPa")}, qreq, "kN/mm", qcap,
                    basis="IRC:24 cl. 509.7.2.6: a stiffener without external load is connected to the web for a shear of "
                          "at least tw²/(5 bs) kN/mm per component; fillet weld strength fwd = fu/(√3 γmw) on the throat "
                          "0.7 s (cl. 512.4.5.1.1)."))
    return recs


def run_bearing(ctx: Ctx, reaction: float) -> list[CalcRecord]:
    """Load-carrying (bearing) stiffeners at the support; reaction in kN."""
    i, g, recs = ctx.inp, ctx.g, []
    tq, b, n = i.brg_stiff_t, i.brg_stiff_b, int(i.brg_stiff_pairs)
    tw, d = g.web_t, g.web_d
    fyq = fy_of(g.grade, tq)
    n2 = 2.5 * g.t_bottom
    Fw = (i.bearing_length + n2) * tw * ctx.fy_web / i.gamma_m0 / 1e3
    recs.append(CalcRecord(key="brg_web", title="Local capacity of the web at the support", clause=cite("web_crippling"),
                           formula="Fw = (b1 + n2) tw fyw / γm0; n2 = 2.5 tf",
                           values={"b1": (i.bearing_length, "mm"), "n2": (n2, "mm"), "tw": (tw, "mm"), "Fx": (reaction, "kN")},
                           result=Fw, unit="kN", verdict=Verdict.INFO,
                           note="Fx > Fw: bearing stiffeners are required." if reaction > Fw else "The web alone can carry the reaction.",
                           basis="IRC:24 cl. 509.7.4: n2 by 1:2.5 dispersion through the flange to the web junction; b1 "
                                 "the stiff bearing length of cl. 509.7.1.3 (45° through the bearing plates)."))
    recs.append(_outstand("brg_outstand", "Bearing stiffener outstand", b, tq, fyq))
    b_eff = min(b, 14 * tq * math.sqrt(250 / fyq))
    s = _strut(tq, b_eff, tw, n, d, fyq, ctx.Es, i.gamma_m0)
    recs.append(chk("brg_buckling", "Buckling of bearing stiffeners", ("bearing_stiffener", "stiff_buckling", "compression"),
                    "Fx ≤ Fxd = A fcd (curve c, KL = 0.7 L, flange restrained by the end cross girder)",
                    {"pairs": (n, ""), "A": (s["A"], "mm2"), "I": (s["I"], "mm4"), "r": (s["r"], "mm"),
                     "KL/r": (s["lam"], ""), "fcd": (s["fcd"], "MPa")}, reaction, "kN", s["Fd"] / 1e3,
                    basis="IRC:24 cl. 509.7.5.1 with cl. 509.7.1.5: Fx ≤ Fxd, strut curve c, core area plus 20 tw of web "
                          "each side, KL = 0.7 L since the end cross girder restrains the loaded flange against rotation "
                          "(as IRC:SP:120 worked example 9(B)). The full reaction is used for buckling."))
    Aq = n * 2 * b * tq
    Fpsd = Aq * fyq / (0.8 * i.gamma_m0) / 1e3
    Fx_net = max(reaction - Fw, 0.0)
    recs.append(chk("brg_bearing", "Bearing strength of stiffeners", ("bearing_stiffener", "bearing_design"),
                    "Fx − Fw ≤ Fpsd = Aq fyq / (0.8 γm0)",
                    {"Fx": (reaction, "kN"), "Fw": (Fw, "kN"), "Aq": (Aq, "mm2"), "fyq": (fyq, "MPa"), "γm0": (i.gamma_m0, "")},
                    Fx_net, "kN", Fpsd,
                    note="Aq taken as the full stiffener area in contact with the flange; reduce b for corner snipes if needed.",
                    basis="IRC:24 cl. 509.7.5.2 gives Fpsd = Aq fyq/(0.8 γm0); cl. 509.7.6 designs a bearing stiffener for "
                          "the reaction less the local capacity of the web Fw (IRC:SP:120 worked example 9(B) does the same)."))
    recs += _torsional(ctx, b, tq, n)
    return recs


def _torsional(ctx: Ctx, b: float, tq: float, n: int) -> list[CalcRecord]:
    """Torsional restraint at the support, IRC:24 cl. 509.7.9."""
    i, g = ctx.inp, ctx.g
    S = ctx.steel_gross
    top, bot = g.top[0], g.bottom[0]
    Iy = g.t_top * top.b ** 3 / 12 + g.t_bottom * bot.b ** 3 / 12 + g.web_d * g.web_t ** 3 / 12
    ry = math.sqrt(Iy / S.A)
    r = i.L_LT_eff / ry
    a_s = 0.006 if r <= 50 else (0.3 / r if r <= 100 else 30 / r ** 2)
    D = g.depth
    Is_req = 0.34 * a_s * D ** 3 * g.t_top
    b_eff = min(b, 14 * tq * math.sqrt(250 / fy_of(g.grade, tq)))
    Is = n * tq * (2 * b_eff + g.web_t) ** 3 / 12
    vals = {"LLT/ry": (r, ""), "αs": (a_s, ""), "D": (D, "mm"), "Tcf": (g.t_top, "mm"), "Is provided": (Is, "mm4")}
    basis = ("IRC:24 cl. 509.7.9: bearing stiffeners that give torsional restraint at the supports (needed for the LTB "
             "effective length of cl. 509.3.1) shall have Is about the web centreline ≥ 0.34 αs D³ Tcf, αs = 0.006 "
             "(LLT/ry ≤ 50), 0.3/(LLT/ry) (≤ 100), 30/(LLT/ry)² (> 100); Tcf = compression flange thickness. Cl. 509.3.1(c) "
             "also accepts an end frame as the torsional restraint.")
    if Is >= Is_req:
        return [chk("brg_torsion", "Torsional restraint at the support", ("torsional_stiffener",), "Is ≥ 0.34 αs D³ Tcf",
                    vals, Is_req, "mm4", Is, basis=basis)]
    return [warn("brg_torsion", "Torsional restraint at the support", ("torsional_stiffener", "ltb_length"),
                 "Is ≥ 0.34 αs D³ Tcf", vals, Is_req, "mm4", Is,
                 note="The bearing stiffeners alone are too flexible to give the torsional restraint. Increase them, or "
                      "rely on the end cross girder / end frame (IRC:24 cl. 509.3.1(c)), checked in Module 13.",
                 basis=basis)]
