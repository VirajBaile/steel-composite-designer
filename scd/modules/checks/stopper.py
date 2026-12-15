"""Module 15: steel seismic stoppers on the girder (limit state, IRC:24-2010; seismic force IRC:6-2017 cl. 219)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord
from scd.materials.is2062 import fu as fu_of, fy as fy_of

from .common import chk, info

SQ3 = math.sqrt(3)


def seismic_force(inp) -> dict:
    Ah = inp.st_Z / 2 * inp.st_Sa_g * inp.st_I
    F_long = Ah * inp.st_W
    F_trans = Ah * (inp.st_W + inp.st_LL)
    return {"Ah": Ah, "long": F_long, "trans": F_trans}


def _stopper(tag: str, title: str, inp, grade: str, F_total: float, n: int, design) -> list[CalcRecord]:
    p = "st_l_" if tag == "long" else "st_t_"
    e, D, tw, b, tf, L = (getattr(inp, p + k) for k in ("e", "d", "tw", "b", "tf", "L"))
    gm0 = inp.gamma_m0
    fy = min(fy_of(grade, tw), fy_of(grade, tf))
    fu = fu_of(grade)
    P = inp.st_gamma * F_total / n            # kN, factored, per stopper
    M = P * e / 1e3                           # kNm at the base
    d = D - 2 * tf
    I = b * D ** 3 / 12 - (b - tw) * d ** 3 / 12
    Ze = I / (D / 2)
    Zp = b * tf * (D - tf) + tw * d ** 2 / 4
    Vd = d * tw * fy / (SQ3 * gm0) / 1e3
    Md = min(Zp, 1.2 * Ze) * fy / gm0 / 1e6 if b / 2 / tf <= 9.4 * math.sqrt(250 / fy) else Ze * fy / gm0 / 1e6
    key = f"st_{tag}"
    recs = [chk(f"{key}_v", f"{title}: shear", ("shear_steel", "shear_area", "seismic_coeff", "load_factors"),
                "V = γ Fh / n ≤ Vd = d tw fy / (√3 γm0), d = D − 2 tf",
                {"Fh": (F_total, "kN"), "γ": (inp.st_gamma, ""), "stoppers": (n, ""), "D": (D, "mm"), "tw": (tw, "mm"),
                 "fy": (fy, "MPa")}, P, "kN", Vd,
                basis="The seismic force of the span is shared equally by the stoppers in that direction and factored by "
                      "γ (IRC:6 Annex B Table B.1, seismic combination). Plastic shear on the web of the stopper section, "
                      "IRC:24 cl. 509.4.1.")]
    hs = P > 0.6 * Vd
    Mcap = Md
    if hs:
        beta = (2 * P / Vd - 1) ** 2
        Mfd = b * tf * (D - tf) * fy / gm0 / 1e6
        Mcap = max(Md - beta * (Md - Mfd), 0.0)
    recs.append(chk(f"{key}_m", f"{title}: bending at the base", ("bending_steel", "high_shear_steel"),
                    "M = V e ≤ Md (Mdv = Md − β (Md − Mfd) when V > 0.6 Vd)",
                    {"V": (P, "kN"), "e": (e, "mm"), "Ze": (Ze, "mm3"), "Zp": (Zp, "mm3"), "V/Vd": (P / Vd, ""),
                     "Md": (Md, "kNm")}, M, "kNm", Mcap,
                    note="High shear: bending strength reduced." if hs else "V ≤ 0.6 Vd: no reduction for shear.",
                    basis="The stopper is a short welded I-section cantilever loaded at height e. IRC:24 cl. 509.2.1.2 "
                          "(Zp for a compact section, Ze for semi-compact flanges), reduced for high shear by cl. "
                          "509.2.1.3 / 510.2 with Mfd from the flanges alone."))
    if hs:
        recs[-1].limit_sym = "Mdv"
        recs[-1].values["Mdv"] = (Mcap, "kNm")
    # Weld of the stopper base to the girder flange: fillet all round the I-shape footprint
    s = inp.st_weld
    Lw = 2 * b + 2 * L
    q = P * 1e3 / Lw                              # N/mm, horizontal force spread over the weld
    Iw = 2 * L ** 3 / 12 + 2 * b * (L / 2) ** 2   # line inertia of the weld group about the bending axis, mm3
    f = M * 1e6 * (L / 2) / Iw                    # N/mm from the moment
    throat = 0.7 * s
    fe = math.sqrt((f / throat) ** 2 + 3 * (q / throat) ** 2)
    fwd = min(design.weld_fu, fu) / (SQ3 * design.gamma_mw)
    recs.append(chk(f"{key}_weld", f"{title}: fillet weld to the girder", ("weld_combined", "fillet_weld"),
                    "fe = √(fa² + 3 q²) ≤ fu / (√3 γmw); fa = M y / Iw / (0.7 s), q = V / Lw / (0.7 s)",
                    {"s": (s, "mm"), "Lw": (Lw, "mm"), "q": (q, "N/mm"), "f": (f, "N/mm"), "fwd": (fwd, "MPa")}, fe, "MPa", fwd,
                    basis="IRC:24 cl. 512.4.8.1.1: equivalent stress of a fillet weld under normal and shear stress; the "
                          "weld runs on both sides of the base plate (length 2b + 2L) and acts as a line section for the "
                          "base moment. γmw from IRC:22 Table 1 (shop weld)."))
    return recs


def run_stoppers(inp, design, grade: str) -> dict[str, list[CalcRecord]]:
    sf = seismic_force(inp)
    head = info("st_force", "Seismic force on the span", ("seismic_coeff", "seismic_restrainer"),
                "Ah = (Z/2)(Sa/g) I; Fh,long = Ah W; Fh,trans = Ah (W + LL)",
                {"Z": (inp.st_Z, ""), "Sa/g": (inp.st_Sa_g, ""), "I": (inp.st_I, ""), "Ah": (sf["Ah"], ""), "W": (inp.st_W, "kN"),
                 "LL transverse": (inp.st_LL, "kN"), "Fh long": (sf["long"], "kN"), "Fh trans": (sf["trans"], "kN")}, sf["trans"], "kN",
                basis="IRC:6-2017 cl. 219.5.1 horizontal seismic coefficient without the response reduction factor, since "
                      "a stopper must stay elastic (cl. 219.10 seismic restrainers). Sa/g = 2.5 (plateau) as the design "
                      "note's 'Max' option; 20 percent of the live load in the transverse direction only.")
    return {
        "Longitudinal stoppers": [head] + _stopper("long", "Longitudinal stopper", inp, grade, sf["long"], int(inp.st_n_long), design),
        "Transverse stoppers": [head] + _stopper("trans", "Transverse stopper", inp, grade, sf["trans"], int(inp.st_n_trans), design),
    }


__all__ = ["run_stoppers", "seismic_force"]
