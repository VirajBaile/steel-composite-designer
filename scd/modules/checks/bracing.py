"""Module 14: intermediate cross-frame bracing, two equal angles back to back (IRC:24-2010 cl. 506, 507, 509.3.4)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord
from scd.materials.is2062 import fy as fy_of

from . import formulas as F
from .bolts import bolt_values
from .common import chk, info

NAME = "Intermediate cross frame"
ALPHA_C = 0.49   # buckling class c for angles (IRC:24 Table 10)


def angle_props(b: float, t: float) -> dict:
    """Equal angle from its leg and thickness (root radius ignored): area, centroid and I about the leg axes."""
    A = t * (2 * b - t)
    c = (b * b + b * t - t * t) / (2 * (2 * b - t))
    I = (t * (b - c) ** 3 + b * c ** 3 - (b - t) * (c - t) ** 3) / 3
    return {"A": A, "c": c, "I": I}


def double_angle(b: float, t: float, gap: float) -> dict:
    a = angle_props(b, t)
    A = 2 * a["A"]
    Ix = 2 * a["I"]                                      # axis normal to the gusset (legs in line)
    Iy = 2 * (a["I"] + a["A"] * (a["c"] + gap / 2) ** 2)  # axis through the gusset
    return {"A1": a["A"], "c": a["c"], "I1": a["I"], "A": A, "rx": math.sqrt(Ix / A), "ry": math.sqrt(Iy / A),
            "rmin": math.sqrt(min(Ix, Iy) / A)}


FRAME_TYPES = {1: "X frame, gussets bolted to the connection stiffener",
               2: "X frame, gussets welded to the connection stiffener",
               3: "K frame (V): diagonals from the top chord ends to the bottom chord mid-point"}


def frame_type(inp) -> int:
    t = int(round(getattr(inp, "br_type", 1)))
    return t if t in FRAME_TYPES else 1


def diag_run(inp) -> float:
    """Horizontal run of one diagonal: the girder spacing for an X frame, half of it for a K frame."""
    return inp.br_girder_spacing / (2 if frame_type(inp) == 3 else 1)


def forces(inp, flange_area: float, fy_flange: float) -> dict:
    pz = inp.br_pz33 * (inp.br_vb / 33.0) ** 2
    wind = pz * inp.br_G * inp.br_Cd * inp.br_depth / 1e3 * inp.br_spacing / 1e3 / 1e3     # kN per frame
    Pf = flange_area * fy_flange / inp.gamma_m0 / 1e3
    restraint = 0.025 * Pf
    total = inp.br_centrifugal + inp.br_gamma_r * restraint + inp.br_gamma_w * wind
    theta = math.atan(inp.br_frame_h / diag_run(inp))
    diag = total / (max(inp.br_diagonals, 1) * math.cos(theta))
    return {"pz": pz, "wind": wind, "Pf": Pf, "restraint": restraint, "total": total, "theta": math.degrees(theta),
            "diag": diag}


def _member(key: str, title: str, inp, N: float, L: float, E: float) -> list[CalcRecord]:
    b, t = inp.br_angle_b, inp.br_angle_t
    da = double_angle(b, t, inp.br_gusset_t)
    fy, fu, gm0, gm1 = inp.br_fy, inp.br_fu, inp.gamma_m0, inp.gamma_m1
    lam = L / da["rmin"]
    fcd = F.fcd(fy, lam, E, ALPHA_C, gm0)
    Pd = da["A"] * fcd / 1e3
    recs = [chk(f"{key}_comp", f"{title}: compression (buckling)", ("compression_design", "slenderness"),
                "P ≤ Pd = Ae fcd; fcd for class c, KL = L",
                {"2 ISA": (b, "mm"), "t": (t, "mm"), "A": (da["A"], "mm2"), "r min": (da["rmin"], "mm"), "KL": (L, "mm"),
                 "KL/r": (lam, ""), "fcd": (fcd, "MPa")}, N, "kN", Pd,
                note="Angle properties from b and t (root radius ignored, within about 2 percent of IS 808).",
                basis="IRC:24 cl. 507.1.2: fcd = χ fy/γm0 with the imperfection factor of buckling class c for angles "
                      "(Table 10); K = 1.0 for a bolted member pinned at both ends (cl. 507.2); r about the weaker axis of the "
                      "pair with the gusset between the angles.")]
    Tdg = da["A"] * fy / gm0 / 1e3
    recs.append(chk(f"{key}_ten_y", f"{title}: tension, yielding of gross section", ("tension_yield",), "T ≤ Ag fy / γm0",
                    {"Ag": (da["A"], "mm2"), "fy": (fy, "MPa")}, N, "kN", Tdg,
                    basis="IRC:24 cl. 506.1.1 (the bracing is reversible: wind acts from either side)."))
    do = inp.bolt_d + inp.hole_clear
    An = da["A"] - 2 * do * t
    nb = int(inp.br_bolts)
    alpha = 0.6 if nb <= 2 else (0.7 if nb == 3 else 0.8)
    Tdn = alpha * An * fu / gm1 / 1e3
    recs.append(chk(f"{key}_ten_r", f"{title}: tension, rupture of net section", ("tension_rupture",),
                    "T ≤ α An fu / γm1; α = 0.6 (1-2 bolts), 0.7 (3), 0.8 (≥ 4)",
                    {"An": (An, "mm2"), "bolts in line": (nb, ""), "α": (alpha, ""), "fu": (fu, "MPa")}, N, "kN", Tdn,
                    basis="IRC:24 cl. 506.1.2.3/506.1.2.4: angles connected by one leg, preliminary rupture strength with α "
                          "for the number of bolts in the end connection; An = gross area less one hole in each angle."))
    bv = bolt_values(inp, inp.bolt_d, min(inp.br_gusset_t, 2 * t), 40.0, 2.5 * inp.bolt_d + 5, fu)
    recs.append(chk(f"{key}_bolts", f"{title}: end bolts (bearing type)", ("bolt_shear", "bolt_bearing"),
                    "P ≤ n Vdb", {"bolts": (nb, ""), "Vdsb": (bv["Vdsb"], "kN"), "Vdpb": (bv["Vdpb"], "kN")}, N, "kN",
                    nb * bv["Vdb"],
                    basis="IRC:24 cl. 512.5.5: double shear through the gusset; bearing on the thinner of the gusset and "
                          "the two angle legs, e = 40 mm."))
    Ag_g = 2 * (b + 20) * inp.br_gusset_t
    An_g = (2 * b - 2 * do) * inp.br_gusset_t
    fyg = fy_of("E250", inp.br_gusset_t) if inp.br_fy <= 250 else inp.br_fy
    Tg = min(Ag_g * fyg / gm0, 0.9 * An_g * inp.br_fu / gm1) / 1e3
    recs.append(chk(f"{key}_gusset", f"{title}: gusset plate", ("tension_yield", "tension_rupture"),
                    "T ≤ min(Ag fy/γm0, 0.9 An fu/γm1)", {"t": (inp.br_gusset_t, "mm"), "Ag": (Ag_g, "mm2"), "An": (An_g, "mm2")},
                    N, "kN", Tg,
                    basis="IRC:24 cl. 506.1.1 and 506.1.2.1 on the gusset section across the angle legs (as the design "
                          "note)."))
    return recs


def run_bracing(inp, design, flange_area: float, fy_flange: float) -> list[CalcRecord]:
    f = forces(inp, flange_area, fy_flange)
    recs = [info("br_forces", "Lateral force on each cross frame", ("restraint_force", "lateral_bracing", "wind_load", "load_factors"),
                 "F = Fc + γr x 2.5 % Pf + γw x Pz G CD h s; Pz = Pz(33) (Vb/33)²",
                 {"Pz": (f["pz"], "N/m2"), "G": (inp.br_G, ""), "CD": (inp.br_Cd, ""), "h": (inp.br_depth, "mm"),
                  "s": (inp.br_spacing, "mm"), "wind per frame": (f["wind"], "kN"), "Pf = Af fy/γm0": (f["Pf"], "kN"),
                  "2.5 % Pf": (f["restraint"], "kN"), "γr": (inp.br_gamma_r, ""), "γw": (inp.br_gamma_w, ""),
                  "centrifugal": (inp.br_centrifugal, "kN")}, f["total"], "kN",
                 basis="IRC:24 cl. 509.3.4 / 508.11.4: a lateral restraint resists 2.5 percent of the maximum force in the "
                       "compression flange (taken as the flange capacity Af fy/γm0, which bounds it). Wind on the "
                       "superstructure by IRC:6 cl. 209.3 (F = Pz A G CD, Pz scaled from the 33 m/s table by (Vb/33)²) on the "
                       "exposed depth over one frame spacing. Factors as the design note (1.5 on wind, 1.15 on the "
                       "restraint force).")]
    recs += _member("br_top", "Top lateral member", inp, f["total"], inp.br_girder_spacing, design.Es)
    ft = frame_type(inp)
    recs.append(info("br_type", "Cross-frame type and connection", ("lateral_bracing",), "type", {"type": (ft, "")}, ft, "",
                     note=FRAME_TYPES[ft] + f"; connection stiffener {inp.br_cs_b:.0f} x {inp.br_cs_t:.0f} mm each side, full depth, "
                          "welded to the web and to both flanges.",
                     basis="Cross frames connect through a full-depth connection stiffener attached to both flanges, so the "
                           "frame restrains the compression flange and distortion is not forced into the web (IRC:24 "
                           "cl. 509.7.2; same practice as AASHTO 6.6.1.3.1). The angles are bolted to gusset plates; the "
                           "gussets are bolted or welded to the connection stiffener as chosen for the project."))
    L_d = math.hypot(diag_run(inp), inp.br_frame_h)
    recs.append(info("br_diag_force", "Force in each diagonal", ("geometry",), "N = F / (n cos θ)",
                     {"F": (f["total"], "kN"), "n": (inp.br_diagonals, ""), "θ": (f["theta"], "deg"), "L": (L_d, "mm")},
                     f["diag"], "kN",
                     basis="Statics of the frame: the diagonals carry the horizontal shear F between the girders; with an X "
                           "frame both diagonals share it (n = 2), one in tension and one in compression. In a K (V) frame "
                           "each diagonal runs from a girder to the bottom chord mid-point, so its run is half the girder "
                           "spacing and the angle θ is steeper."))
    recs += _member("br_diag", "Diagonal", inp, f["diag"], L_d, design.Es)
    recs += _gusset_connection(inp, design, f, ft)
    return recs


def _gusset_connection(inp, design, f: dict, ft: int) -> list[CalcRecord]:
    """Gusset to connection stiffener (v0.12.1): bolted lap in single shear, or two fillet welds along the gusset."""
    th = math.radians(f["theta"])
    H = f["total"] + f["diag"] * math.cos(th)            # chord + horizontal part of the diagonal at the same gusset
    V = f["diag"] * math.sin(th)
    R = math.hypot(H, V)
    vals = {"F chord": (f["total"], "kN"), "N diagonal": (f["diag"], "kN"), "θ": (f["theta"], "deg"), "H": (H, "kN"), "V": (V, "kN")}
    basis_f = ("The gusset collects the chord and the diagonal meeting at that corner of the frame and passes the "
               "resultant into the connection stiffener: H = F + N cos θ, V = N sin θ, R = √(H² + V²). Eccentricity of the "
               "bolt group is small at this size and is not added.")
    if ft == 2:
        s, Lw = inp.br_gs_weld, inp.br_gs_L
        fwd = design.weld_fu / (math.sqrt(3) * design.gamma_mw)
        q = R * 1e3 / (2 * Lw)
        return [chk("br_gs_weld", "Gusset to connection stiffener: fillet welds", ("fillet_weld",),
                    "q = R / (2 Lw) ≤ 0.7 s fwd; fwd = fu / (√3 γmw)",
                    {**vals, "R": (R, "kN"), "s": (s, "mm"), "Lw": (Lw, "mm"), "fu": (design.weld_fu, "MPa"),
                     "γmw": (design.gamma_mw, ""), "fwd": (fwd, "MPa")}, q, "N/mm", 0.7 * s * fwd,
                    basis=basis_f + " Two fillet welds, one each face of the gusset, along its length Lw (IRC:24 cl. 512.4).")]
    n = int(inp.br_gs_bolts)
    d, fub = inp.bolt_d, inp.bolt_fub
    from .bolts import anb
    Vdsb = fub / math.sqrt(3) * anb(d) / 1e3 / inp.gamma_mb                         # one shear plane, threads in it
    do = d + inp.hole_clear
    tb = min(inp.br_gusset_t, inp.br_cs_t)
    kb = min(40.0 / (3 * do), 70.0 / (3 * do) - 0.25, fub / inp.br_fu, 1.0)
    Vdpb = 2.5 * kb * d * tb * min(fub, inp.br_fu) / 1e3 / inp.gamma_mb
    Vb = min(Vdsb, Vdpb)
    return [chk("br_gs_bolts", "Gusset to connection stiffener: bolts (single shear)", ("bolt_shear", "bolt_bearing"),
                "R ≤ n min(Vdsb, Vdpb); Vdsb = fub Anb / (√3 γmb), one shear plane",
                {**vals, "R": (R, "kN"), "bolts": (n, ""), "d": (d, "mm"), "t bearing": (tb, "mm"),
                 "Vdsb": (Vdsb, "kN"), "Vdpb": (Vdpb, "kN")}, R, "kN", n * Vb,
                basis=basis_f + " Lap joint of the gusset on the stiffener: each bolt has one shear plane with the "
                      "threads in it; bearing on the thinner of the gusset and the stiffener (IRC:24 cl. 512.3, 512.4).")]


__all__ = ["run_bracing", "angle_props", "double_angle", "forces", "NAME"]
