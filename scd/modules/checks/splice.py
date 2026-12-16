"""Module 11: bolted cover-plate splices of the girder (IRC:24-2010 cl. 512.5.2, HSFG bolts cl. 512.6)."""
from __future__ import annotations

from scd.core.records import CalcRecord
from scd.materials.is2062 import fu as fu_of, fy as fy_of

from .bolts import arrangement_records, bolt_value_records, bolt_values, reductions
from .common import chk, info, warn
from .connectors import split_v
from .context import Ctx

STAGES = ("steel", "long", "short")


def is_splice(name: str) -> bool:
    return "splice" in name.lower()


def splice_set(index: int) -> int:
    """Splice detail set used by the k-th splice location (0-based): 1 for the first, 2 for the rest."""
    return 1 if index == 0 else 2


def stage_forces(ctx: Ctx, ctype: str):
    """Governing row (largest |My|) of a combination type, with My (kNm) and Vz (kN) split by stage."""
    rows = ctx.rows(ctype)
    if not rows:
        return None
    r = max(rows, key=lambda x: abs(x.My))
    if ctype == "Construction":
        return r, {"steel": r.My, "long": 0.0, "short": 0.0}, {"steel": r.Vz, "long": 0.0, "short": 0.0}
    return r, ctx.split(ctype, r), split_v(ctx, ctype, r)


def _props(ctx: Ctx, stage: str):
    return {"steel": ctx.steel, "long": ctx.long, "short": ctx.short}[stage]


def flange_force(ctx: Ctx, side: str, M: dict) -> tuple[float, dict]:
    """Force in a flange (kN) from the stage moments: σ at the flange centroid x flange area (IRC:22 cl. 604.3)."""
    g = ctx.g
    plates = g.top if side == "top" else g.bottom
    Af = sum(p.b * p.t for p in plates)
    tf = g.t_top if side == "top" else g.t_bottom
    parts = {}
    for s in STAGES:
        P = _props(ctx, s)
        y = (P.ytop_girder if side == "top" else P.ybot) - tf / 2
        parts[s] = M[s] * 1e6 * y / P.I * Af / 1e3
    return sum(parts.values()), parts


def flange_plates(i, k: int, side: str, tw: float) -> dict:
    """Cover plate sizes from the bolt layout (Viraj, v0.12): half the bolt lines on each inner plate, one each side
    of the web; the outer plate spans both inner plates and the web with a clear gap c each side.
    wi = (nt/2 - 1) pt + 2 e ;  wo = 2 wi + tw + 2 c ;  L = 2 [2 e + (nl - 1) p] + gap.
    A width typed in (> 0) overrides the value from the bolts."""
    pre = f"s{k}_{side[:3]}_"
    nl, nt, pt = int(getattr(i, pre + "nl")), int(getattr(i, pre + "nt")), getattr(i, pre + "pt")
    e, pl, c = i.splice_e, i.splice_p_long, i.splice_web_gap
    per_side = -(-nt // 2)
    wi_auto = (per_side - 1) * pt + 2 * e
    wo_auto = 2 * wi_auto + tw + 2 * c
    wo_in, wi_in = getattr(i, pre + "wo"), getattr(i, pre + "wi")
    return {"nl": nl, "nt": nt, "pt": pt, "per_side": per_side, "c": c, "wi_auto": wi_auto, "wo_auto": wo_auto,
            "wi": wi_in if wi_in > 0 else wi_auto, "wo": wo_in if wo_in > 0 else wo_auto,
            "typed": wo_in > 0 or wi_in > 0, "L": 2 * (2 * e + (nl - 1) * pl) + SPLICE_GAP}


SPLICE_GAP = 10.0      # gap between the girder ends at the joint, mm


def _flange(ctx: Ctx, side: str, k: int) -> list[CalcRecord]:
    i, g = ctx.inp, ctx.g
    pre = f"s{k}_{side[:3]}_"
    fp = flange_plates(i, k, side, g.web_t)
    tp, wo, wi = getattr(i, pre + "tp"), fp["wo"], fp["wi"]
    nl, nt, pt = fp["nl"], fp["nt"], fp["pt"]
    plates = g.top if side == "top" else g.bottom
    tf = g.t_top if side == "top" else g.t_bottom
    Af = sum(p.b * p.t for p in plates)
    bf = Af / tf
    label = "Top flange" if side == "top" else "Bottom flange"
    key = f"sp_{side}"
    fu = fu_of(g.grade)
    fyf = fy_of(g.grade, max(p.t for p in plates))
    e, pl = i.splice_e, i.splice_p_long
    recs: list[CalcRecord] = []
    # Cover plate sizes from the bolt layout
    recs.append(info(f"{key}_plates", f"{label}: cover plate sizes from the bolt layout", ("flange_splice",),
                     "wi = (nt/2 - 1) pt + 2 e ; wo = 2 wi + tw + 2 c ; L = 2 [2 e + (nl - 1) p] + gap",
                     {"nt": (nt, ""), "nt/2": (fp["per_side"], ""), "pt": (pt, "mm"), "e": (e, "mm"), "tw": (g.web_t, "mm"),
                      "c": (fp["c"], "mm"), "nl": (nl, ""), "p": (pl, "mm"), "wi": (fp["wi_auto"], "mm"), "wo": (fp["wo_auto"], "mm"),
                      "L": (fp["L"], "mm")}, fp["wo_auto"], "mm",
                     note=(f"Typed widths used instead: outer {wo:.0f} mm, inner {wi:.0f} mm." if fp["typed"] else
                           f"One outer plate {wo:.0f} × {tp:.0f} × {fp['L']:.0f} and two inner plates {wi:.0f} × {tp:.0f} × {fp['L']:.0f}, "
                           f"{fp['per_side']} bolt lines on each inner plate."),
                     basis="Outer plate on the outside face of the flange, two inner plates on the inside face, one each "
                           "side of the web, with a clear gap c to the web face for the web-flange weld. Plate widths and "
                           "length follow from the bolt lines, pitches and edge distance (IRC:24 cl. 512.5.4)."))
    if nt % 2:
        recs.append(warn(f"{key}_odd", f"{label}: odd number of bolts across", ("flange_splice",), "nt even",
                         {"nt": (nt, "")}, nt, "", note="The bolts are split between the two inner plates; use an even number."))
    if wo > bf + 1e-6:
        recs.append(warn(f"{key}_wide", f"{label}: outer plate wider than the flange", ("flange_splice",), "wo ≤ bf",
                         {"wo": (wo, "mm"), "bf": (bf, "mm")}, wo, "mm", bf,
                         note="Reduce the pitch across, the edge distance or the bolt lines, or check the outstand."))
    # Cover plates
    Asp = wo * tp + 2 * wi * tp
    recs.append(chk(f"{key}_area", f"{label}: area of cover plates", ("flange_splice", "splice_flange_509"),
                    "Asp = wo tp + 2 wi tp ≥ 1.05 Af",
                    {"flange": (bf, "mm"), "tf": (tf, "mm"), "Af": (Af, "mm2"), "outer plate": (wo, "mm"),
                     "inner plates (2)": (wi, "mm"), "tp": (tp, "mm"), "Asp": (Asp, "mm2")}, 1.05 * Af, "mm2", Asp,
                    basis="IRC:24 cl. 512.5.2(b)(2): the splice plates shall have at least the area of the flange spliced, "
                          "with outer and inner plates so that their centroid coincides with the flange; cl. 509.6.3.3 adds "
                          "5 percent to the load to be developed, as the design note does (1.05 Af)."))
    if wi > (bf - g.web_t) / 2:
        recs.append(info(f"{key}_fit", f"{label}: inner plates wider than the flange outstand", ("geometry",),
                         "2 wi + tw + clearance ≤ bf", {"wi": (wi, "mm"), "bf": (bf, "mm"), "tw": (g.web_t, "mm")}, wi, "mm",
                         note="The inner plates do not fit beside the web; reduce their width."))
    # Bolt arrangement
    recs += arrangement_records(key, label, i, e, pl, pt, min(tp, tf), compression=(side == "top"))
    lj = (nl - 1) * pl
    grip = tf + 2 * tp
    t_b = min(tf, 2 * tp)
    bv = bolt_values(i, i.bolt_d, t_b, e, min(pl, pt), fu)
    red = reductions(i.bolt_d, lj, grip, i.packing_t)
    recs += bolt_value_records(key, label, i, bv, red, t_b, fu)
    n = nl * nt
    v_sls = bv["Vdsf"] * red["beta"]
    v_uls = bv["Vdb"] * red["beta"]
    margin = i.bolt_margin
    # Service: no slip (IRC:24 cl. 512.6.1)
    sf = stage_forces(ctx, "Rare")
    if sf:
        row, M, _ = sf
        F, parts = flange_force(ctx, side, M)
        recs.append(chk(f"{key}_sls", f"{label} bolts, service (rare), no slip ({row.name})", ("hsfg", "hsfg_slip", "sls_stages"),
                        "margin x F ≤ n Vdsf βlj βlg βpk",
                        {"F steel stage": (abs(parts["steel"]), "kN"), "F long term": (abs(parts["long"]), "kN"),
                         "F short term": (abs(parts["short"]), "kN"), "F": (abs(F), "kN"), "margin": (margin, ""),
                         "bolts each side": (n, ""), "bolt value": (v_sls, "kN")}, margin * abs(F), "kN", n * v_sls,
                        note=f"Bolts needed {margin * abs(F) / v_sls:.1f}, provided {n} ({nl} along x {nt} across).",
                        basis="Flange force = stress at the flange centroid x flange area, summed over the stages that "
                              "load the steel section, the long-term and the short-term composite section (IRC:22 "
                              "cl. 604.3). HSFG splices shall not slip under service loads (IRC:24 cl. 512.6; IRC:SP:120 "
                              "notes that SLS governs slip of HSFG splices). 'margin' is the 10 percent extra bolts of the "
                              "design note."))
    # Construction stage, bare steel girder: factored forces on the steel section, bearing-type value
    sf = stage_forces(ctx, "Construction")
    if sf:
        row, M, _ = sf
        F, _p = flange_force(ctx, side, M)
        Fd = 1.10 * abs(F)
        recs.append(chk(f"{key}_con", f"{label} bolts, construction stage, bare steel ({row.name})",
                        ("flange_splice", "hsfg", "bolt_shear", "bolt_bearing"),
                        "margin x 1.10 F ≤ n Vdb βlj βlg βpk (steel section only)",
                        {"F": (abs(F), "kN"), "1.10 F": (Fd, "kN"), "margin": (margin, ""), "bolts each side": (n, ""),
                         "bolt value": (v_uls, "kN")}, margin * Fd, "kN", n * v_uls,
                        note=f"Bolts needed {margin * Fd / v_uls:.1f}, provided {n}.",
                        basis="The construction combination (factored self weight, wet concrete and construction load) acts "
                              "on the bare steel girder. Being factored, it is a ULS case: 1.10 x the flange force "
                              "(IRC:24 cl. 512.5.2(b)(2)(i)) against the bearing-type value after slip (cl. 512.6.3)."))
    # Ultimate
    sf = stage_forces(ctx, "ULS")
    if sf:
        row, M, _ = sf
        F, parts = flange_force(ctx, side, M)
        tension = (side == "bottom") == (row.My >= 0)
        if tension:
            do = i.bolt_d + i.hole_clear
            Anet = Af - nt * do * tf
            cap = 0.9 * Anet * fu / i.gamma_m1 / 1e3
            cap_txt = "0.9 Anet fu / γm1 (net section, tension flange)"
        else:
            Anet = Af
            cap = Af * fyf / i.gamma_m0 / 1e3
            cap_txt = "Af fy / γm0 (gross section, compression flange)"
        Fd = max(1.10 * abs(F), 0.80 * cap)
        recs.append(chk(f"{key}_uls", f"{label} bolts, ULS ({row.name})", ("flange_splice", "hsfg", "bolt_shear", "bolt_bearing"),
                        "Fd = max(1.10 F, 0.80 x flange capacity); margin x Fd ≤ n Vdb βlj βlg βpk",
                        {"F": (abs(F), "kN"), "1.10 F": (1.10 * abs(F), "kN"), "flange capacity": (cap, "kN"),
                         "0.80 capacity": (0.8 * cap, "kN"), "Anet": (Anet, "mm2"), "Fd": (Fd, "kN"), "margin": (margin, ""),
                         "bolts each side": (n, ""), "bolt value": (v_uls, "kN")}, margin * Fd, "kN", n * v_uls,
                        note=f"Capacity = {cap_txt}. Bolts needed {margin * Fd / v_uls:.1f}, provided {n}.",
                        basis="IRC:24 cl. 512.5.2(b)(2): splice plates and connections on each side transmit at least the "
                              "greater of 1.10 x the flange force from factored loads and 0.80 x the capacity of the weaker "
                              "flange (net section for the tension flange, cl. 506.1.2; gross for compression). The "
                              "flange on each side is the same plate here."))
    return recs


def _web(ctx: Ctx, k: int) -> list[CalcRecord]:
    i, g = ctx.inp, ctx.g
    pre = f"s{k}_web_"
    tp, nc, nr, p, e = (getattr(i, pre + "tp"), int(getattr(i, pre + "nc")), int(getattr(i, pre + "nr")),
                        getattr(i, pre + "p"), getattr(i, pre + "e"))
    tw, d = g.web_t, g.web_d
    fu = fu_of(g.grade)
    hp = 2 * e + (nr - 1) * p
    recs: list[CalcRecord] = []
    recs.append(chk("sp_web_area", "Web: area of splice plates", ("web_splice", "splice_flange_509"),
                    "2 tp hp ≥ 1.05 tw d; hp = 2e + (rows − 1) p",
                    {"tw": (tw, "mm"), "d": (d, "mm"), "tp": (tp, "mm"), "hp": (hp, "mm"), "plates": (2, "")},
                    1.05 * tw * d, "mm2", 2 * tp * hp,
                    basis="IRC:24 cl. 512.5.2(c): web plates spliced symmetrically by plates on each side, extending as far "
                          "as practicable over the depth; area at least the web area plus 5 percent (cl. 509.6.3.3), as "
                          "the design note."))
    recs.append(chk("sp_web_depth", "Web: splice plate depth fits the web", ("web_splice",), "hp ≤ d",
                    {"hp": (hp, "mm"), "d": (d, "mm")}, hp, "mm", d,
                    basis="The plates must sit between the flanges (clear of the web-flange welds)."))
    if nc < 2:
        recs.append(info("sp_web_rows", "Web: at least two rows of bolts each side", ("web_splice",), "columns ≥ 2",
                         {"columns": (nc, "")}, nc, "", note="IRC:24 cl. 512.5.2(c) asks for at least two rows each side."))
    recs += arrangement_records("sp_web", "Web", i, e, p, p, min(tp, tw), compression=True)
    t_b = min(tw, 2 * tp)
    bv = bolt_values(i, i.bolt_d, t_b, e, p, fu)
    red = reductions(i.bolt_d, (nc - 1) * p, tw + 2 * tp, i.packing_t, uniform=True)
    recs += bolt_value_records("sp_web", "Web", i, bv, red, t_b, fu, uniform=True)
    n = nc * nr
    xs = [(c - (nc - 1) / 2) * p for c in range(nc)]
    ys = [(r - (nr - 1) / 2) * p for r in range(nr)]
    sr2 = nr * sum(x * x for x in xs) + nc * sum(y * y for y in ys)
    xm, ym = max(abs(x) for x in xs), max(abs(y) for y in ys)
    ecc = e + (nc - 1) * p / 2
    y_web = g.t_bottom + d / 2
    vals_geo = {"bolts each side": (n, ""), "Σr²": (sr2, "mm2"), "x max": (xm, "mm"), "y max": (ym, "mm"), "e": (ecc, "mm")}
    for ctype, tag, value, title in (("Rare", "sls", bv["Vdsf"] * red["beta"], "service (rare), no slip"),
                                     ("Construction", "con", bv["Vdb"] * red["beta"], "construction stage, bare steel"),
                                     ("ULS", "uls", bv["Vdb"] * red["beta"], "ULS")):
        sf = stage_forces(ctx, ctype)
        if not sf:
            continue
        row, M, V = sf
        Mw = 0.0
        for s in STAGES:
            P = _props(ctx, s)
            Iw = tw * d ** 3 / 12 + tw * d * (y_web - P.yna) ** 2
            Mw += M[s] * Iw / P.I
        Vt = sum(V.values())
        Mt = abs(Mw) + abs(Vt) * ecc / 1e3
        fv = abs(Vt) / n + Mt * 1e3 * xm / sr2
        fh = Mt * 1e3 * ym / sr2
        Fb = (fv ** 2 + fh ** 2) ** 0.5
        refs = ("web_splice", "hsfg", "hsfg_slip") if tag != "uls" else ("web_splice", "hsfg", "bolt_shear", "bolt_bearing")
        recs.append(chk(f"sp_web_{tag}", f"Web bolts, {title} ({row.name})", refs,
                        "Mw = Σ M Iw/I + V e; Fb = √((V/n + Mw x/Σr²)² + (Mw y/Σr²)²) ≤ bolt value",
                        {"V": (abs(Vt), "kN"), "web moment Σ M Iw/I": (abs(Mw), "kNm"), "Mw total": (Mt, "kNm"), **vals_geo,
                         "vertical": (fv, "kN"), "horizontal": (fh, "kN"), "bolt value": (value, "kN")}, Fb, "kN", value,
                        basis="IRC:24 cl. 512.5.2(c): the web splice carries the shear, the share of the moment carried by "
                              "the web (M Iw/I for each stage, Iw = web about the stage neutral axis) and the moment of the "
                              "shear about the bolt group centroid (V e). The farthest bolt takes V/n plus the elastic "
                              "polar share of the moment. Slip is checked at service and construction, bearing-type "
                              "capacity at ULS and for the factored construction stage (cl. 512.6.3)."))
    return recs


def run_splice(ctx: Ctx, k: int) -> list[CalcRecord]:
    """All splice checks for a location using detail set k (1 or 2)."""
    i = ctx.inp
    recs = [info("sp_set", f"Splice details used: set {k} ({'Splice I' if k == 1 else 'Splice II'} in Check inputs)",
                 ("bolt_area",), "HSFG bolts in double shear",
                 {"bolt d": (i.bolt_d, "mm"), "fub": (i.bolt_fub, "MPa"), "hole": (i.bolt_d + i.hole_clear, "mm")}, k, "",
                 basis=("The first location named 'Splice' uses detail set 1, the others set 2. HSFG bolts of property class "
                        f"{'10.9' if i.bolt_fub >= 1000 else '8.8' if abs(i.bolt_fub - 800) < 1 else f'fub {i.bolt_fub:g} MPa'} to IS 3757 "
                        f"(fub = {i.bolt_fub:g} MPa); hole d + {i.hole_clear:g} mm (IRC:24 cl. 512.5.4(a))."))]
    recs += _flange(ctx, "top", k) + _flange(ctx, "bottom", k) + _web(ctx, k)
    return recs
