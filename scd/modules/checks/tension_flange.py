"""Module 12: bolt holes in the tension flange at a splice (IRC:24-2010 cl. 509.2.1.4)."""
from __future__ import annotations

import copy

from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import fu as fu_of, fy as fy_of
from scd.modules.section_properties.geometry import Plate

from .common import info
from .context import Ctx, build_ctx
from .uls import run_flexure


def net_flange(ctx: Ctx, k: int, side: str) -> dict:
    i, g = ctx.inp, ctx.g
    plates = g.bottom if side == "bottom" else g.top
    tf = sum(p.t for p in plates)
    Agf = sum(p.b * p.t for p in plates)
    nt = int(getattr(i, f"s{k}_{side[:3]}_nt"))
    do = i.bolt_d + i.hole_clear
    Anf = Agf - nt * do * tf
    fy, fu = fy_of(g.grade, max(p.t for p in plates)), fu_of(g.grade)
    limit = (fy / fu) * (i.gamma_m1 / i.gamma_m0) / 0.9
    ratio = Anf / Agf
    Aef = Agf if ratio >= limit else min(Agf, Anf / limit)
    return {"tf": tf, "Agf": Agf, "nt": nt, "do": do, "Anf": Anf, "fy": fy, "fu": fu, "limit": limit, "ratio": ratio,
            "Aef": Aef, "reduce": ratio < limit}


def run_tension_flange(ctx: Ctx, k: int, design) -> list[CalcRecord]:
    """Ratio check, then the ULS flexure checks of Module 4 repeated on the section with the effective tension flange."""
    rows = ctx.rows("ULS") or ctx.rows("Construction")
    sagging = (max(rows, key=lambda r: abs(r.My)).My >= 0) if rows else True
    side = "bottom" if sagging else "top"
    n = net_flange(ctx, k, side)
    label = "bottom" if side == "bottom" else "top"
    rec = CalcRecord(
        key="tf_ratio", title=f"Holes in the tension ({label}) flange at the splice", clause="IRC:24-2010 cl. 509.2.1.4",
        formula="Holes ignored if Anf/Agf ≥ (fy/fu)(γm1/γm0)/0.9; otherwise Aef = Anf / [(fy/fu)(γm1/γm0)/0.9] ≤ Agf",
        values={"Agf": (n["Agf"], "mm2"), "holes across": (n["nt"], ""), "do": (n["do"], "mm"), "tf": (n["tf"], "mm"),
                "Anf": (n["Anf"], "mm2"), "Anf/Agf": (n["ratio"], ""), "fy": (n["fy"], "MPa"), "fu": (n["fu"], "MPa"),
                "limit": (n["limit"], ""), "Aef": (n["Aef"], "mm2")},
        result=n["Aef"], unit="mm2", verdict=Verdict.INFO, result_sym="Aef",
        note=("The holes reduce the tension flange: the flexure checks below use Aef." if n["reduce"]
              else "The holes need not be considered; the gross flange is used."),
        basis="IRC:24 cl. 509.2.1.4(a): the effect of holes in the tension flange on the design bending strength need not "
              "be considered if Anf/Agf ≥ (fy/fu)(γm1/γm0)/0.9; otherwise the reduced flange area Aef that satisfies the "
              "equation is taken as the effective tension flange. Holes in the compression zone are ignored (c). fy and fu "
              "of the flange plate from IS 2062 Table 2.")
    recs = [rec]
    if not n["reduce"]:
        return recs
    g2 = copy.deepcopy(ctx.g)
    scale = n["Aef"] / n["Agf"]
    plates = g2.bottom if side == "bottom" else g2.top
    for j, p in enumerate(plates):
        plates[j] = Plate(max(p.b * scale, g2.web_t), p.t)
    ctx2 = build_ctx(ctx.loc, ctx.forces, g2, ctx.deck, design, ctx.inp)
    recs.append(info("tf_section", f"Effective {label} flange width at the splice", ("holes_tension",),
                     "b,ef = b x Aef / Agf", {"b": (sum(p.b * p.t for p in (ctx.g.bottom if side == 'bottom' else ctx.g.top)) / n["tf"], "mm"),
                                               "b,ef": (sum(p.b * p.t for p in plates) / n["tf"], "mm")},
                     sum(p.b * p.t for p in plates) / n["tf"], "mm",
                     basis="The flange width is reduced in proportion so that its area equals Aef; the section is revised "
                           "and the Module 4 checks are repeated on it (as the design note, sheet 13A)."))
    for r in run_flexure(ctx2):
        r.key = "tf_" + r.key
        r.title = "Net flange: " + r.title
        recs.append(r)
    return recs


__all__ = ["run_tension_flange", "net_flange"]
