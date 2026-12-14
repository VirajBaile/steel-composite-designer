"""Module 9: web stiffeners (IRC:24-2010 cl. 509.7, called up by IRC:22-2015)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import fy as fy_of

from . import formulas as F
from .common import chk, info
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
               note="Outstand above 14 tq ε is ignored in the strength checks." if b > 14 * tq * eps else "")


def run_intermediate(ctx: Ctx, shear: dict) -> list[CalcRecord]:
    """Intermediate transverse stiffeners at one location; shear = ULS shear strength results."""
    i, g, recs = ctx.inp, ctx.g, []
    c = i.stiffener_spacing
    if c <= 0:
        return [info("stiff_int_none", "Intermediate stiffeners not provided", ("int_stiffener",),
                     "Kv = 5.35 (stiffeners at supports only)", {}, 0.0, "")]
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
                    Is_req, "mm4", Is, note="Is about the web centreline, stiffeners on both faces."))
    rows = ctx.rows("ULS") + ctx.rows("Seismic")
    V = max((abs(r.Vz) for r in rows), default=0.0)
    Vcr = shear["Vcr"] / 1e3
    Fq = max(V - Vcr / i.gamma_m0, 0.0)
    s = _strut(tq, b_eff, tw, 1, d, fyq, ctx.Es, i.gamma_m0)
    recs.append(chk("stiff_int_buckling", "Buckling of intermediate stiffener", ("int_stiff_buckling", "stiff_buckling", "compression"),
                    "Fq = V − Vcr/γm0 ≤ Fqd = A fcd (curve c, KL = 0.7 L)",
                    {"V": (V, "kN"), "Vcr": (Vcr, "kN"), "A": (s["A"], "mm2"), "r": (s["r"], "mm"), "KL/r": (s["lam"], ""),
                     "fcd": (s["fcd"], "MPa")}, Fq, "kN", s["Fd"] / 1e3,
                    note="Fq = 0: the web carries the shear without tension field action." if Fq == 0 else ""))
    return recs


def run_bearing(ctx: Ctx, reaction: float) -> list[CalcRecord]:
    """Load-carrying (bearing) stiffeners at the support; reaction in kN."""
    i, g, recs = ctx.inp, ctx.g, []
    tq, b, n = i.brg_stiff_t, i.brg_stiff_b, int(i.brg_stiff_pairs)
    tw, d = g.web_t, g.web_d
    fyq = fy_of(g.grade, tq)
    n2 = 2.5 * g.t_bottom
    Fw = (i.bearing_length + n2) * tw * ctx.fy_web / i.gamma_m0 / 1e3
    recs.append(CalcRecord(key="brg_web", title="Local capacity of the web at the support", clause="IRC:24-2010 cl. 509.7.4",
                           formula="Fw = (b1 + n2) tw fyw / γm0; n2 = 2.5 tf",
                           values={"b1": (i.bearing_length, "mm"), "n2": (n2, "mm"), "tw": (tw, "mm"), "Fx": (reaction, "kN")},
                           result=Fw, unit="kN", verdict=Verdict.INFO,
                           note="Fx > Fw: bearing stiffeners are required." if reaction > Fw else "The web alone can carry the reaction."))
    recs.append(_outstand("brg_outstand", "Bearing stiffener outstand", b, tq, fyq))
    b_eff = min(b, 14 * tq * math.sqrt(250 / fyq))
    s = _strut(tq, b_eff, tw, n, d, fyq, ctx.Es, i.gamma_m0)
    recs.append(chk("brg_buckling", "Buckling of bearing stiffeners", ("bearing_stiffener", "stiff_buckling", "compression"),
                    "Fx ≤ Fxd = A fcd (curve c, KL = 0.7 L, flange restrained by the end cross girder)",
                    {"pairs": (n, ""), "A": (s["A"], "mm2"), "I": (s["I"], "mm4"), "r": (s["r"], "mm"),
                     "KL/r": (s["lam"], ""), "fcd": (s["fcd"], "MPa")}, reaction, "kN", s["Fd"] / 1e3))
    Aq = n * 2 * b * tq
    Fpsd = Aq * fyq / (0.8 * i.gamma_m0) / 1e3
    recs.append(chk("brg_bearing", "Bearing strength of stiffeners", ("bearing_stiffener",), "Fpsd = Aq fyq / (0.8 γm0) ≥ Fx",
                    {"Aq": (Aq, "mm2"), "fyq": (fyq, "MPa"), "γm0": (i.gamma_m0, "")}, reaction, "kN", Fpsd,
                    note="Aq taken as the full stiffener area in contact with the flange; reduce b for corner snipes if needed."))
    return recs
