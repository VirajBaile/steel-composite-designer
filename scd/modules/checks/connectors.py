"""Module 8: shear connectors (IRC:22-2015 cl. 606)."""
from __future__ import annotations

import math
import re

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite

from .common import chk, info, warn
from .context import Ctx

# IRC:22-2015 Table 7 (p. 38): Qu (kN) of headed studs by (diameter, overall height) for fck 25/30/40/50
TABLE7_FCK = (25.0, 30.0, 40.0, 50.0)
TABLE7_ROWS = {(25.0, 100): (112, 125, 149, 156), (22.0, 100): (87, 97, 115, 120), (20.0, 100): (72, 80, 95, 100),
               (20.0, 75): (68, 76, 91, 100), (16.0, 75): (46, 51, 61, 64), (12.0, 65): (26, 29, 34, 36)}
TABLE7 = {d: (min(h for dd, h in TABLE7_ROWS if dd == d), None) for d, _ in TABLE7_ROWS}   # minimum tabulated height


def table7_row(dia: float, height: float | None = None) -> tuple[int, tuple]:
    """The Table 7 row for a stud: the tallest tabulated height not above the stud (note 5: over 100 mm use 100 mm)."""
    rows = sorted((h, v) for (d, h), v in TABLE7_ROWS.items() if d == dia)
    if height is None:
        return rows[-1]
    ok = [r for r in rows if r[0] <= height]
    return ok[-1] if ok else rows[0]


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


def qu_table7(dia: float, fck: float, height: float | None = None) -> float:
    """Ultimate static strength of one stud (kN), IRC:22-2015 Table 7, linear in fck between grades (note 2)."""
    return _interp(fck, TABLE7_FCK, table7_row(dia, height)[1])


def qr_table8(dia: float, nsc: float) -> float:
    """Nominal fatigue strength of one stud (kN), IRC:22-2015 Table 8, log-linear in cycles; Eq. 6.3 for other diameters."""
    lx = [math.log10(n) for n in TABLE8_N]
    if dia in TABLE8:
        return _interp(math.log10(nsc), lx, TABLE8[dia])
    # not tabulated (12 mm): Eq. 6.3, tau_f = 67 (5e6 / N)^(1/5) MPa on the stud shank area (gives Table 8 for 20 mm)
    return 67.0 * (5e6 / nsc) ** 0.2 * math.pi * dia ** 2 / 4 / 1e3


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
    h_nom = TABLE7[d][0]
    fck = ctx.fck
    Qu = qu_table7(d, fck, i.stud_height)
    note = "" if 25 <= fck <= 50 else "fck is outside Table 7 (25 to 50 MPa): the nearest column is used."
    recs.append(info("conn_qu", "Ultimate static strength of one stud, Qu", ("connector_static",),
                     "Qu from Table 7 for the stud diameter and fck (linear between grades)",
                     {"dia": (d, "mm"), "fck": (fck, "MPa"), "height": (i.stud_height, "mm")}, Qu, "kN", note=note,
                     basis="IRC:22-2015 cl. 606.3.1 Table 7 gives Qu of headed studs by diameter, height and concrete grade; "
                           "intermediate grades are interpolated linearly (Table 7 note 2) and studs taller than 100 mm take "
                           "the 100 mm value (note 5). The design note's sheet 9A used a different table (e.g. 110 kN for "
                           "20 mm in M50 against 100 kN in the code)."))
    recs[-1].result_sym = "Qu"
    if i.stud_height < h_nom:
        recs.append(CalcRecord(key="conn_height", title="Stud height", clause=cite("connector_static"),
                               formula="h ≥ nominal height of Table 7", values={"h": (i.stud_height, "mm")},
                               result=i.stud_height, unit="mm", limit=h_nom, verdict=Verdict.NOT_OK,
                               note=f"Table 7 strengths are for studs at least {h_nom} mm high.",
                               basis="Table 7 values hold only for studs of at least the tabulated height."))
    recs += _detailing(ctx)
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
                               if i.connector_dl_all_stages else "Steel-stage shear excluded (acts before composite action)."),
                         basis="IRC:22 cl. 606.4.1 (IRC:SP:120 C.6.4.1): VL = (V Aec Y / I) summed for dead and live load, "
                               "each on its own section (dead: m long; live: m short), and SL1 = ΣQu/VL. Uses the ULS or "
                               "Seismic row with the largest shear."))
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
                     note="Shear span L = half the effective span (zero to maximum moment, simply supported).",
                     basis="IRC:22 cl. 606.4.1.1 (IRC:SP:120 C.6.4.1.1): the force H = min(H1, H2) must be transferred "
                           "over the shear span L from zero to maximum moment, so SL2 = ΣQu L/H. H1 on the steel area As "
                           "with γm = 1.25 as the design note; H2 on the gross concrete area beff ds (not transformed)."))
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
                         {"VR": (rg["dV"], "kN"), "Qr": (Qr, "kN"), "NSC": (i.n_cycles, ""), "Vr": (Vr, "kN/m")}, SR, "mm",
                         basis="IRC:22 cl. 606.4.2 (IRC:SP:120 C.6.4.2): Vr = VR Aec Y/I with VR the live-load shear range "
                               "on the short-term section; Qr from Table 8 (log-interpolated in NSC; 18 mm between 16 "
                               "and 20 mm); SR = ΣQr/Vr."))
    else:
        recs.append(CalcRecord(key="conn_sr", title="Spacing for fatigue SR", clause=cite("connector_sls"), formula="",
                               verdict=Verdict.WARN, note="No fatigue shear range entered for this location.",
                               basis="IRC:22 cl. 606.4.2 needs the fatigue shear range at the location."))
    s_req = min(out_s)
    recs.append(chk("conn_spacing", "Connector spacing provided", ("connector_uls", "connector_full", "connector_sls"),
                    "s ≤ min(SL1, SL2, SR)", {"s provided": (s_prov, "mm"), "studs per row": (n, "")},
                    s_prov, "mm", s_req,
                    note="End-zone spacing (End span, Splice I)." if is_end_zone(ctx.loc.name) else "Mid-zone spacing.",
                    basis="For full shear connection the spacing provided shall not exceed the least of SL1, SL2 and SR "
                          "(IRC:22 cl. 606.4.2, IRC:SP:120 C.6.4.2)."))
    eps = math.sqrt(250 / ctx.fy_top)
    smax = min(600.0, 3 * ctx.deck.t, 4 * i.stud_height, 21 * ctx.g.t_top * eps)
    recs.append(chk("conn_max", "Maximum spacing", ("connector_spacing",), "s ≤ min(600, 3 ds, 4 hs, 21 tf ε)",
                    {"3 ds": (3 * ctx.deck.t, "mm"), "4 hs": (4 * i.stud_height, "mm"),
                     "21 tf ε": (21 * ctx.g.t_top * eps, "mm")}, s_prov, "mm", smax,
                    basis="IRC:22 cl. 606.9 eqn 6.11 (IRC:SP:120 C.6.9(1)): for a solid slab s ≤ 21 tf √(250/fy), which "
                          "keeps the restrained compression flange Class 1. 600 mm, 3 ds and 4 hs are the further limits "
                          "of cl. 606.9 as used in the design note."))
    recs.append(chk("conn_min", "Minimum spacing", ("connector_spacing",), "smin = 75 mm ≤ s provided",
                    {"s provided": (s_prov, "mm")}, 75.0, "mm", s_prov,
                    basis="75 mm minimum longitudinal spacing as in the design note (sheet 9A) for cl. 606.9. The IRC:22 "
                          "text itself is not in the book bank to confirm this value."))
    # ---- transverse shear (606.10)
    if VL > 0:
        VLd = VL
        fyk = ctx.rebar_fy
        At = math.pi / 4 * i.trans_bar_top ** 2 * 1000 / i.trans_spacing_top / 100 if i.trans_spacing_top else 0.0
        Ab = math.pi / 4 * i.trans_bar_bot ** 2 * 1000 / i.trans_spacing_bot / 100 if i.trans_spacing_bot else 0.0
        sq = math.sqrt(fck)
        Lbb = 2 * i.stud_height + (n - 1) * i.stud_pitch_trans + 1.5 * d
        planes = [("a-a, through the slab", ctx.deck.t, At + Ab, 1),
                  ("b-b, around the studs", Lbb, 2 * Ab, 1)]
        for k, (nm, L, Ast, nn) in enumerate(planes):
            lim = min(0.632 * L * sq, 0.232 * L * sq + 0.1 * Ast * fyk * nn)
            recs.append(chk(f"conn_trans_{k}", f"Transverse shear, plane {nm}", ("transverse_shear",),
                            "VL ≤ 0.632 L √fck and VL ≤ 0.232 L √fck + 0.1 Ast fyk n",
                            {"L": (L, "mm"), "Ast": (Ast, "cm2/m"), "fyk": (fyk, "MPa"), "n": (nn, ""),
                             "0.632 L √fck": (0.632 * L * sq, "kN/m"),
                             "0.232 L √fck + 0.1 Ast fyk n": (0.232 * L * sq + 0.1 * Ast * fyk * nn, "kN/m")},
                            VLd, "kN/m", lim,
                            note="Plane b-b: 2 hs + (n − 1) × pitch + head (1.5 d); crossed by the bottom bars twice."
                            if k else "Full VL taken on the plane (conservative).",
                            basis="IRC:22 cl. 606.10 (IRC:SP:120 C.6.10, Fig. 11 of IRC:22): the longitudinal shear per "
                                  "unit length on each potential shear plane, VL (ULS, kN/m), shall not exceed both "
                                  "limits; L is the plane length (mm), Ast the bars crossing it (cm²/m), n the times each "
                                  "bar is crossed. fyk is the characteristic yield stress of the bars, as Eq. 6.14 (the design note used fy/1.15). Taking the full VL on each "
                                  "plane is conservative."))
        Ast_min = 2.5 * VLd / ctx.rebar_fy
        Ast_prov = Ab          # cl. 606.10: transverse steel in the BOTTOM of the slab
        recs.append(chk("conn_trans_min", "Minimum transverse reinforcement", ("transverse_reinf", "transverse_shear"),
                        "Ast ≥ 2.5 VL / fy (cm²/m, VL in kN/m)",
                        {"VL": (VLd, "kN/m"), "fy": (ctx.rebar_fy, "MPa"), "Ab provided (bottom bars)": (Ast_prov, "cm2/m")},
                        Ast_min, "cm2/m", Ast_prov,
                        basis="IRC:22 cl. 606.11 (IRC:SP:120 C.6.11): enough transverse reinforcement, fully anchored "
                              "both sides of the plane, must cross every critical shear plane; the minimum 2.5 VL/fy "
                              "follows the design note (sheet 9A, with cl. 606.10)."))
    return recs


def _detailing(ctx: Ctx) -> list[CalcRecord]:
    """Stud detailing (IRC:22 cl. 606.6) and edge distance to the compression flange (cl. 606.9)."""
    i, g, recs = ctx.inp, ctx.g, []
    d, h, n, p = i.stud_dia, i.stud_height, int(i.studs_per_row), i.stud_pitch_trans
    tf, bf = g.t_top, g.top[0].b
    recs.append(chk("conn_dia", "Stud diameter against flange thickness", ("connector_detailing",), "d ≤ 2 tf",
                    {"d": (d, "mm"), "tf": (tf, "mm")}, d, "mm", 2 * tf,
                    basis="IRC:22 cl. 606.6(1): the stud diameter shall not exceed twice the thickness of the plate it is "
                          "welded to."))
    hmin = max(4 * d, 100.0)
    recs.append(chk("conn_hmin", "Stud height", ("connector_detailing",), "h ≥ 4 d and h ≥ 100 mm",
                    {"h": (h, "mm"), "4 d": (4 * d, "mm")}, hmin, "mm", h,
                    basis="IRC:22 cl. 606.6(2) and (10): stud height not less than 4 d or 100 mm."))
    edge = (bf - (n - 1) * p - d) / 2
    recs.append(chk("conn_edge_min", "Clear edge distance, flange edge to stud", ("connector_detailing",),
                    "e = [bf − (n − 1) p − d]/2 ≥ 25 mm",
                    {"bf": (bf, "mm"), "n": (n, ""), "pitch": (p, "mm"), "d": (d, "mm")}, 25.0, "mm", edge,
                    basis="IRC:22 cl. 606.6(6): the clear distance between the flange edge and the connector shall not "
                          "be less than 25 mm."))
    eps = math.sqrt(250 / ctx.fy_top)
    emax = min(9 * tf * eps, 50.0)
    basis = ("IRC:22 cl. 606.9(3) (IRC:SP:120 C.6.9): the clear distance from the edge of the compression flange to the "
             "nearest line of connectors should not exceed 9 tf √(250/fy) or 50 mm. It is what lets the deck restrain "
             "the flange so that it can be taken as Class 1 (cl. 603.1.3(1)).")
    vals = {"e": (edge, "mm"), "9 tf ε": (9 * tf * eps, "mm")}
    if edge <= emax:
        recs.append(chk("conn_edge_max", "Edge distance for flange restraint", ("connector_spacing", "class_composite_flange"),
                        "e ≤ min(9 tf ε, 50 mm)", vals, edge, "mm", emax, basis=basis))
    else:
        from scd.modules.section_properties.classification import SectionClass, classify_outstand
        c, _ = classify_outstand((bf - g.web_t) / 2, tf, ctx.fy_top, g.flange_type, "x", "x")
        own_ok = c in (SectionClass.PLASTIC, SectionClass.COMPACT)
        if own_ok:
            recs.append(info("conn_edge_max", "Edge distance for flange restraint", ("connector_spacing", "class_steel"),
                             "e ≤ min(9 tf ε, 50 mm)", vals, edge, "mm",
                             note=f"e exceeds the limit, but the top flange is {c.label} on its own (IRC:24 Table 2), "
                                  "so the composite class does not depend on the restraint.", basis=basis))
        else:
            recs.append(warn("conn_edge_max", "Edge distance for flange restraint", ("connector_spacing", "class_composite_flange"),
                             "e ≤ min(9 tf ε, 50 mm)", vals, edge, "mm", emax,
                             note=f"e exceeds the limit and the flange alone is {c.label}: move the outer studs nearer the "
                                  "edge, or classify the flange without the deck restraint.", basis=basis))
    return recs
