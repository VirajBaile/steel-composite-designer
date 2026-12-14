"""Module 8: shear connectors (IRC:22-2015 cl. 606)."""
from __future__ import annotations

import math
import re

from scd.core.records import CalcRecord, Verdict

from .common import chk, info
from .context import Ctx

# IRC:22-2015 Table 7: Qu (kN) by stud diameter and fck 25/30/40/50; nominal height (mm)
TABLE7_FCK = (25.0, 30.0, 40.0, 50.0)
TABLE7 = {25.0: (100, (125, 130, 140, 150)), 22.0: (100, (79, 91, 113, 133)), 20.0: (100, (65, 75, 93, 110)),
          18.0: (75, (62, 71, 88, 105)), 16.0: (75, (42, 48, 59, 70))}
# IRC:22-2015 Table 8: Qr (kN) by stud diameter at 1e5, 5e5, 2e6, 1e7, 1e8 cycles
TABLE8_N = (1e5, 5e5, 2e6, 1e7, 1e8)
TABLE8 = {25.0: (71, 52, 39, 28, 18), 22.0: (55, 40, 30, 22, 14), 20.0: (46, 33, 25, 18, 11), 16.0: (29, 21, 16, 11, 7)}


def _interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for k in range(len(xs) - 1):
        if xs[k] <= x <= xs[k + 1]:
            return ys[k] + (ys[k + 1] - ys[k]) * (x - xs[k]) / (xs[k + 1] - xs[k])


def qu_table7(dia: float, fck: float) -> float:
    """Ultimate static strength of one stud (kN), linear in fck between the tabulated grades."""
    return _interp(fck, TABLE7_FCK, TABLE7[dia][1])


def qr_table8(dia: float, nsc: float) -> float:
    """Nominal fatigue strength of one stud (kN); log-linear in the number of cycles. 18 mm lies between 16 and 20."""
    lx = [math.log10(n) for n in TABLE8_N]
    if dia in TABLE8:
        return _interp(math.log10(nsc), lx, TABLE8[dia])
    lo, hi = 16.0, 20.0
    a, b = qr_table8(lo, nsc), qr_table8(hi, nsc)
    return a + (b - a) * (dia - lo) / (hi - lo)


def vl(V_kN: float, Aec: float, Y: float, I: float) -> float:
    """Longitudinal shear per unit length (N/mm = kN/m): V Aec Y / I."""
    return V_kN * 1e3 * Aec * Y / I


def is_end_zone(name: str) -> bool:
    n = name.lower()
    return "end" in n or re.search(r"splice\s*(1|i)\b", n) is not None


def _q(props, ctx, m):
    Aec = ctx.deck.b_eff * ctx.deck.t / m
    Y = props.ytop_deck - ctx.deck.t / 2
    return Aec, Y, props.I


def split_v(ctx: Ctx, ctype: str, row) -> dict:
    g1, g2 = ctx.forces.factors.get(ctype, [1.0, 1.0])
    vs = g1 * ctx.loc.perm_steel.Vz
    vl_ = g2 * ctx.loc.perm_long.Vz
    return {"steel": vs, "long": vl_, "short": row.Vz - vs - vl_}


def run_connectors(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    d, n = i.stud_dia, int(i.studs_per_row)
    h_nom, _ = TABLE7[d]
    fck = ctx.fck
    Qu = qu_table7(d, fck)
    note = "" if 25 <= fck <= 50 else "fck is outside Table 7 (25 to 50 MPa): the nearest column is used."
    recs.append(info("conn_qu", "Ultimate static strength of one stud, Qu", ("connector_static",),
                     "Qu from Table 7 for the stud diameter and fck (linear between grades)",
                     {"dia": (d, "mm"), "fck": (fck, "MPa"), "height": (i.stud_height, "mm")}, Qu, "kN", note=note))
    if i.stud_height < h_nom:
        recs.append(CalcRecord(key="conn_height", title="Stud height", clause="IRC:22-2015 cl. 606.3.1, Table 7",
                               formula="h ≥ nominal height of Table 7", values={"h": (i.stud_height, "mm")},
                               result=i.stud_height, unit="mm", limit=h_nom, verdict=Verdict.NOT_OK,
                               note=f"Table 7 strengths are for studs at least {h_nom} mm high."))
    s_prov = i.stud_spacing_end if is_end_zone(ctx.loc.name) else i.stud_spacing_mid
    out_s = []
    # ---- SL1: ultimate longitudinal shear (606.4.1)
    AL, YL, IL = _q(ctx.long, ctx, ctx.m_long)
    AS, YS, IS = _q(ctx.short, ctx, ctx.m_short)
    rows = [("ULS", r) for r in ctx.rows("ULS")] + [("Seismic", r) for r in ctx.rows("Seismic")]
    if rows:
        ct, r = max(rows, key=lambda t: abs(t[1].Vz))
        sv = split_v(ctx, ct, r)
        vdl = (abs(sv["steel"]) if i.connector_dl_all_stages else 0.0) + abs(sv["long"])
        vll = max(abs(r.Vz) - abs(sv["steel"]) - abs(sv["long"]), 0.0)
        VLdl, VLll = vl(vdl, AL, YL, IL), vl(vll, AS, YS, IS)
        VL = VLdl + VLll
        SL1 = n * Qu * 1e3 / VL if VL > 0 else math.inf
        out_s.append(SL1)
        recs.append(info("conn_sl1", f"Spacing for ultimate longitudinal shear SL1, {ct} ({r.name})", ("connector_uls",),
                         "VL = Σ V Aec Y / I; SL1 = ΣQu / VL",
                         {"V permanent": (vdl, "kN"), "Aec (m long)": (AL, "mm2"), "Y": (YL, "mm"), "I": (IL, "mm4"),
                          "VL permanent": (VLdl, "kN/m"), "V live": (vll, "kN"), "Aec (m short)": (AS, "mm2"),
                          "Y short": (YS, "mm"), "I short": (IS, "mm4"), "VL live": (VLll, "kN/m"),
                          "VL": (VL, "kN/m"), "ΣQu": (n * Qu, "kN")}, SL1, "mm",
                         note=("Permanent shear includes the steel-stage share, as in IRC:SP:120 Appendix IV."
                               if i.connector_dl_all_stages else "Steel-stage shear excluded (acts before composite action).")))
    else:
        VL = 0.0
    # ---- SL2: full shear connection (606.4.1.1)
    As = ctx.steel.A
    H1 = As * ctx.fy_min / i.gamma_m_conn
    H2 = 0.36 * fck * ctx.deck.b_eff * ctx.deck.t
    H = min(H1, H2)
    Lsh = ctx.span / 2
    SL2 = n * Qu * 1e3 * Lsh / H
    out_s.append(SL2)
    recs.append(info("conn_sl2", "Spacing for full shear connection SL2", ("connector_full",),
                     "H1 = As fy/γm; H2 = 0.36 fck beff ds; H = min(H1, H2); SL2 = ΣQu L / H",
                     {"As": (As, "mm2"), "fy": (ctx.fy_min, "MPa"), "γm": (i.gamma_m_conn, ""), "H1": (H1 / 1e3, "kN"),
                      "H2": (H2 / 1e3, "kN"), "H": (H / 1e3, "kN"), "L (shear span)": (Lsh, "mm")}, SL2, "mm",
                     note="Shear span L = half the effective span (zero to maximum moment, simply supported)."))
    # ---- SR: fatigue (606.4.2)
    from .fatigue import ranges
    rg = ranges(ctx)
    if rg and rg["dV"] > 0:
        Qr = qr_table8(d, i.n_cycles)
        Vr = vl(rg["dV"], AS, YS, IS)
        SR = n * Qr * 1e3 / Vr
        out_s.append(SR)
        recs.append(info("conn_sr", "Spacing for fatigue SR", ("connector_fatigue", "connector_sls"),
                         "Vr = VR Aec Y / I (short term); SR = ΣQr / Vr",
                         {"VR": (rg["dV"], "kN"), "Qr": (Qr, "kN"), "NSC": (i.n_cycles, ""), "Vr": (Vr, "kN/m")}, SR, "mm"))
    else:
        recs.append(CalcRecord(key="conn_sr", title="Spacing for fatigue SR", clause="", formula="",
                               verdict=Verdict.WARN, note="No fatigue shear range entered for this location."))
    s_req = min(out_s)
    recs.append(chk("conn_spacing", "Connector spacing provided", ("connector_uls", "connector_full", "connector_sls"),
                    "s ≤ min(SL1, SL2, SR)", {"s provided": (s_prov, "mm"), "studs per row": (n, "")},
                    s_prov, "mm", s_req,
                    note="End-zone spacing (End span, Splice I)." if is_end_zone(ctx.loc.name) else "Mid-zone spacing."))
    eps = math.sqrt(250 / ctx.fy_top)
    smax = min(600.0, 3 * ctx.deck.t, 4 * i.stud_height, 21 * ctx.g.t_top * eps)
    recs.append(chk("conn_max", "Maximum spacing", ("connector_spacing",), "s ≤ min(600, 3 ds, 4 hs, 21 tf ε)",
                    {"3 ds": (3 * ctx.deck.t, "mm"), "4 hs": (4 * i.stud_height, "mm"),
                     "21 tf ε": (21 * ctx.g.t_top * eps, "mm")}, s_prov, "mm", smax))
    recs.append(chk("conn_min", "Minimum spacing", ("connector_spacing",), "smin = 75 mm ≤ s provided",
                    {"s provided": (s_prov, "mm")}, 75.0, "mm", s_prov))
    # ---- transverse shear (606.10)
    if VL > 0:
        VLd = VL
        fyd = ctx.rebar_fy / 1.15
        At = math.pi / 4 * i.trans_bar_top ** 2 * 1000 / i.trans_spacing_top / 100 if i.trans_spacing_top else 0.0
        Ab = math.pi / 4 * i.trans_bar_bot ** 2 * 1000 / i.trans_spacing_bot / 100 if i.trans_spacing_bot else 0.0
        sq = math.sqrt(fck)
        planes = [("a-a, through the slab", ctx.deck.t, At + Ab, 1),
                  ("b-b, around the studs", 2 * i.stud_height + (n - 1) * 4 * d + d, 2 * Ab, 1)]
        for k, (nm, L, Ast, nn) in enumerate(planes):
            lim = min(0.632 * L * sq, 0.232 * L * sq + 0.1 * Ast * fyd * nn)
            recs.append(chk(f"conn_trans_{k}", f"Transverse shear, plane {nm}", ("transverse_shear",),
                            "VL ≤ 0.632 L √fck and VL ≤ 0.232 L √fck + 0.1 Ast fyd n",
                            {"L": (L, "mm"), "Ast": (Ast, "cm2/m"), "fyd": (fyd, "MPa"), "n": (nn, ""),
                             "0.632 L √fck": (0.632 * L * sq, "kN/m"),
                             "0.232 L √fck + 0.1 Ast fyd n": (0.232 * L * sq + 0.1 * Ast * fyd * nn, "kN/m")},
                            VLd, "kN/m", lim,
                            note="fyd = fy/1.15 as in the design note. Plane b-b length: 2 hs + stud spread (4d pitch) + d."
                            if k else "Full VL taken on the plane (conservative, as IRC:SP:120 Appendix IV)."))
    return recs
