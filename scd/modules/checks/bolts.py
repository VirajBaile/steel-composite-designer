"""High-strength friction grip (HSFG) bolt values and bolt-arrangement limits (IRC:24-2010 cl. 512.5, 512.6)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord

from .common import chk, info

SQ3 = math.sqrt(3)
# Tensile stress area of ISO metric bolts, IRC:24-2010 cl. 512.5.5.1 table (mm2)
ANB = {12: 84, 14: 115, 16: 157, 18: 192, 20: 245, 22: 303, 24: 353, 27: 459, 30: 561, 33: 694}


def anb(d: float) -> float:
    """Net tensile stress area: the IRC:24 table where listed, else 0.78 π d²/4."""
    return float(ANB.get(int(round(d)), 0.78 * math.pi * d * d / 4)) if abs(d - round(d)) < 1e-9 else 0.78 * math.pi * d * d / 4


def bolt_values(inp, d: float, t_bearing: float, e: float, p: float, fu_plate: float) -> dict:
    """Slip (SLS) and bearing-type (ULS) values of one bolt in double shear, kN."""
    do = d + inp.hole_clear
    An, As = anb(d), math.pi * d * d / 4
    Fo = 0.7 * inp.bolt_fub * An / 1e3
    Vnsf = inp.slip_mu * inp.slip_ne * inp.slip_kh * Fo
    Vdsf = Vnsf / inp.gamma_mf_sls
    Vnsb = inp.bolt_fub / SQ3 * (inp.bolt_nn * An + inp.bolt_ns * As) / 1e3
    Vdsb = Vnsb / inp.gamma_mb
    f1u = min(inp.bolt_fub, fu_plate)
    kb = min(e / (3 * do), p / (3 * do) - 0.25, inp.bolt_fub / fu_plate, 1.0)
    Vnpb = 2.5 * kb * d * t_bearing * f1u / 1e3
    Vdpb = Vnpb / inp.gamma_mb
    return {"do": do, "Anb": An, "Asb": As, "Fo": Fo, "Vnsf": Vnsf, "Vdsf": Vdsf, "Vnsb": Vnsb, "Vdsb": Vdsb,
            "kb": kb, "f1u": f1u, "Vnpb": Vnpb, "Vdpb": Vdpb, "Vdb": min(Vdsb, Vdpb)}


def reductions(d: float, lj: float, grip: float, t_pack: float, uniform: bool = False) -> dict:
    """βlj (cl. 512.5.8), βlg (cl. 512.5.9) and βpk for packing plates."""
    blj = 1.0
    if lj > 15 * d and not uniform:
        blj = min(max(1.075 - lj / (200 * d), 0.75), 1.0)
    lg = min(grip, 8 * d)
    blg = min(8 * d / (3 * d + lg), blj) if lg > 5 * d else 1.0
    bpk = 1 - 0.0125 * t_pack if t_pack > 6 else 1.0
    return {"blj": blj, "blg": blg, "bpk": bpk, "beta": blj * blg * bpk, "lj": lj, "lg": lg}


def bolt_value_records(key: str, title: str, inp, bv: dict, red: dict, t_bearing: float, fu_plate: float,
                       uniform: bool = False) -> list[CalcRecord]:
    d = inp.bolt_d
    sls = bv["Vdsf"] * red["beta"]
    uls = bv["Vdb"] * red["beta"]
    return [
        info(f"{key}_slip", f"{title}: slip resistance per bolt (SLS)", ("hsfg", "hsfg_slip", "bolt_factors"),
             "Vdsf = μf ne Kh Fo / γmf; Fo = 0.7 fub Anb",
             {"d": (d, "mm"), "fub": (inp.bolt_fub, "MPa"), "Anb": (bv["Anb"], "mm2"), "Fo": (bv["Fo"], "kN"),
              "μf": (inp.slip_mu, ""), "ne": (inp.slip_ne, ""), "Kh": (inp.slip_kh, ""), "γmf": (inp.gamma_mf_sls, ""),
              "βlj βlg βpk": (red["beta"], "")}, sls, "kN",
             basis="IRC:24 cl. 512.6 designs HSFG bolts not to slip under service loads; the slip resistance is taken "
                   "from IS 800:2007 cl. 10.4.3 as the design note does (μf = 0.35 blasted surface, Table 20; Fo = proof "
                   "load 0.7 fub Anb; γmf = 1.10 at service). Reduced for long joints, large grip and packing "
                   "(IRC:24 cl. 512.5.8, 512.5.9, 512.6.2)."),
        info(f"{key}_value", f"{title}: bolt value after slip (ULS)", ("hsfg", "bolt_shear", "bolt_bearing", "long_joint", "large_grip"),
             "Vdb = min(Vdsb, Vdpb) βlj βlg βpk; Vdsb = fub (nn Anb + ns Asb)/(√3 γmb); Vdpb = 2.5 kb d t f1u / γmb",
             {"Vdsb": (bv["Vdsb"], "kN"), "kb": (bv["kb"], ""), "do": (bv["do"], "mm"), "t": (t_bearing, "mm"),
              "f1u": (bv["f1u"], "MPa"), "Vdpb": (bv["Vdpb"], "kN"), "lj": (red["lj"], "mm"), "βlj": (red["blj"], ""),
              "lg": (red["lg"], "mm"), "βlg": (red["blg"], ""), "βpk": (red["bpk"], "")}, uls, "kN",
             note="Shear spread evenly along the joint: no long-joint reduction." if uniform else "",
             basis="IRC:24 cl. 512.6.3: friction bolts designed not to slip at service may be taken at ULS as bearing-type "
                   "bolts, Vdb = min(shear, bearing) (cl. 512.5.5.2-512.5.5.4), double shear with threads in one plane "
                   "(nn = ns = 1); t = the thinner of the parent plate and the two cover plates bearing the other way; "
                   "f1u = smaller of fub and fu of the plate. γmb = 1.25 (Table 1)."),
    ]


def arrangement_records(key: str, title: str, inp, e: float, p_long: float, p_trans: float, t_outer: float,
                        compression: bool) -> list[CalcRecord]:
    d, do = inp.bolt_d, inp.bolt_d + inp.hole_clear
    p_min = 2.5 * d
    p_max = min(32 * t_outer, 300.0)
    p_stress = min((12 if compression else 16) * t_outer, 200.0)
    recs = [
        chk(f"{key}_edge_min", f"{title}: minimum edge distance", ("bolt_edge", "bolt_holes"), "1.5 do ≤ e",
            {"do": (do, "mm"), "e": (e, "mm")}, 1.5 * do, "mm", e,
            basis="IRC:24 cl. 512.5.4(b)(1): at least 1.5 times the hole diameter for rolled, machine flame cut, sawn or "
                  "planed edges; hole diameter d + 1.5 mm (cl. 512.5.4(a))."),
        chk(f"{key}_edge_max", f"{title}: maximum edge distance", ("bolt_edge",), "e ≤ 40 + 4 t",
            {"e": (e, "mm"), "t thinner outer plate": (t_outer, "mm")}, e, "mm", 40 + 4 * t_outer,
            basis="IRC:24 cl. 512.5.4(b)(3): where members are exposed to corrosive influences the edge distance shall "
                  "not exceed 40 mm + 4t (t = thinner connected plate); taken for an exposed bridge girder."),
        chk(f"{key}_pitch_min", f"{title}: minimum pitch", ("bolt_pitch",), "2.5 d ≤ p",
            {"d": (d, "mm"), "p along": (p_long, "mm"), "p across": (p_trans, "mm")}, p_min, "mm", min(p_long, p_trans),
            basis="IRC:24 cl. 512.5.4(c)(1): centres of adjacent bolts at least 2.5 times the shank diameter."),
        chk(f"{key}_pitch_max", f"{title}: maximum pitch", ("bolt_pitch",),
            "p across ≤ min(32 t, 300); p along the stress ≤ min(12 t (compression) or 16 t (tension), 200)",
            {"t": (t_outer, "mm"), "p across": (p_trans, "mm"), "limit across": (p_max, "mm"),
             "p along": (p_long, "mm"), "limit along": (p_stress, "mm")},
            max(p_trans / p_max, p_long / p_stress), "", 1.0,
            basis="IRC:24 cl. 512.5.4(c)(2) and (3): 32t or 300 mm between any two adjacent bolts; along the stress 12t or "
                  "200 mm in compression and 16t or 200 mm in tension; t = thinner outside plate."),
    ]
    return recs
