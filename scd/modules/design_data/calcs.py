"""Derived design data: effective widths, deck areas, material strengths."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite
from scd.materials import concrete as _concrete
from scd.materials import is2062

from .model import DesignData

EFF_CLAUSE = cite("eff_width")
GEOM = cite("geometry")


def effective_width(Lo: float, B: float, B0: float, girder: str) -> float:
    """IRC:22 cl. 603.2.1 effective width (equal girder spacing B, cantilever B0), mm."""
    if girder == "inner":
        return min(Lo / 4, B)
    if girder == "outer":
        return min(Lo / 8, B / 2) + min(B0, Lo / 8)
    raise ValueError("girder must be 'inner' or 'outer'")


@dataclass
class DesignDataReport:
    data: DesignData
    bf_top: float
    values: dict[str, float] = field(default_factory=dict)
    records: list[CalcRecord] = field(default_factory=list)


def run_design_data(d: DesignData, bf_top: float, layout=None) -> DesignDataReport:
    """bf_top: top flange width (mm) used for the deck area over the flange; layout: the bridge layout, for the
    continuous-span effective spans and the scope warnings (optional)."""
    r = DesignDataReport(d, bf_top)
    v, rec = r.values, r.records

    def info(key, title, clause, formula, values, result, unit, note=""):
        v[key] = result
        rec.append(CalcRecord(key, title, clause, formula, values, result, unit, note=note))

    # Geometry
    w_req = (d.n_girders - 1) * d.spacing + 2 * d.cantilever
    rec.append(CalcRecord.check(
        key="deck_width_check", title="Deck width from girder layout", clause=GEOM,
        formula="(n - 1) x s + 2 x cantilever = total deck width",
        values={"n": (d.n_girders, "-"), "s": (d.spacing, "mm"), "cantilever": (d.cantilever, "mm"),
                "Total deck width": (d.deck_width, "mm")},
        result=abs(w_req - d.deck_width), unit="mm", limit=1.0,
        note=f"Girder layout gives {w_req:,.0f} mm."))
    info("clear_carriageway", "Clear carriageway width", GEOM, "W - n_cb x b_cb",
         {"W": (d.deck_width, "mm"), "n_cb": (d.n_cb, "-"), "b_cb": (d.cb_width, "mm")},
         d.deck_width - d.n_cb * d.cb_width, "mm")
    t_fl = d.slab_t + d.deck_sheet_t
    info("t_at_flange", "Slab thickness over the top flange", GEOM, "t_slab + t_deck sheet",
         {"t_slab": (d.slab_t, "mm"), "t_deck sheet": (d.deck_sheet_t, "mm")}, t_fl, "mm")

    # Effective widths and deck areas
    for g, label in (("inner", "inner"), ("outer", "outer")):
        b = effective_width(d.span_eff, d.spacing, d.cantilever, g)
        formula = "min(Lo/4, B)" if g == "inner" else "min(Lo/8, B/2) + min(B0, Lo/8)"
        info(f"b_eff_{g}_irc22", f"Effective width, {label} girder (IRC:22)", EFF_CLAUSE, formula,
             {"Lo": (d.span_eff, "mm"), "B": (d.spacing, "mm"), "B0": (d.cantilever, "mm")}, b, "mm")
        b_used = d.b_eff_override or b
        info(f"b_eff_{g}", f"Effective width used, {label} girder", EFF_CLAUSE,
             "user override" if d.b_eff_override else "IRC:22 value", {}, b_used, "mm")
        area = (b_used - bf_top) * d.slab_t + bf_top * t_fl
        info(f"area_{g}", f"Deck area over {label} girder", GEOM,
             "(b_eff - b_f) x t_slab + b_f x (t_slab + t_deck sheet)",
             {"b_eff": (b_used, "mm"), "b_f": (bf_top, "mm"), "t_slab": (d.slab_t, "mm"),
              "t over flange": (t_fl, "mm")}, area, "mm2")
        info(f"t_avg_{g}", f"Average deck thickness, {label} girder", GEOM, "A / b_eff",
             {"A": (area, "mm2"), "b_eff": (b_used, "mm")}, area / b_used, "mm")
        for m, tag in ((d.m_long, "long"), (d.m_short, "short")):
            kind = "permanent" if tag == "long" else "transient"
            info(f"w_eq_{g}_{tag}", f"Equivalent slab width, {label} girder, {kind} loads", cite("modular_ratio"),
                 "b_eff / m", {"b_eff": (b_used, "mm"), "m": (m, "-")}, b_used / m, "mm")

    # Materials
    c = _concrete.concrete(d.concrete_grade)
    info("fck", f"Concrete {c.grade}: fck", cite("concrete"), "table", {}, c.fck, "MPa")
    info("fctm", f"Concrete {c.grade}: fctm", cite("concrete"), "table", {}, c.fctm, "MPa")
    info("Ecm_table", f"Concrete {c.grade}: Ecm (table)", cite("concrete"), "table", {}, c.Ecm, "MPa",
         note="" if d.Ecm == c.Ecm else f"Design uses Ecm = {d.Ecm:,.0f} MPa (user input).")
    info("Es_Ecm", "Short-term ratio Es/Ecm (for information)", cite("modular_ratio"), "Es / Ecm",
         {"Es": (d.Es, "MPa"), "Ecm": (d.Ecm, "MPa")}, d.Es / d.Ecm, "-",
         note=f"Modular ratios used: {d.m_short:g} transient, {d.m_long:g} permanent.")
    # IRC:22 Annex III: minimum grade and the aggregate factor on Ecm
    rec.append(CalcRecord(
        key="concrete_min", title="Minimum concrete grade M25", clause=cite("concrete_min"), formula="fck ≥ 25 MPa",
        values={"fck": (c.fck, "MPa")}, result=c.fck, unit="MPa", limit=_concrete.MIN_GRADE_FCK,
        verdict=Verdict.OK if c.fck >= _concrete.MIN_GRADE_FCK else Verdict.NOT_OK,
        note="" if c.fck >= _concrete.MIN_GRADE_FCK else f"{c.grade} is below M25: IRC:22 Annex III.2 needs M25 or higher.",
        basis="All structural concrete shall be of minimum grade M25 (IRC:22 Annex III.2)."))
    agg_name, agg_k = _concrete.AGGREGATES[d.aggregate]
    ecm_agg = c.Ecm * agg_k
    differs = abs(d.Ecm - ecm_agg) > 0.01 * ecm_agg
    rec.append(CalcRecord(
        key="Ecm_aggregate", title=f"Ecm for {agg_name.lower()} aggregate", clause=cite("ecm_aggregate"),
        formula="Ecm = Ecm,table × k_agg", values={"Ecm,table": (c.Ecm, "MPa"), "k_agg": (agg_k, "")},
        result=ecm_agg, unit="MPa", verdict=Verdict.INFO,
        note=(f"The Ecm used ({d.Ecm:,.0f} MPa) differs from this value; check the input." if differs else
              "Matches the Ecm used."),
        basis="The table values of Ecm are for quartzite/granite aggregates; multiply by 0.9 for limestone, 0.7 for "
              "sandstone and 1.2 for basalt (IRC:22 Table III.1 note, from IRC:112 Table 6.5)."))
    # IRC:22 cl. 604.3: modular ratios
    m_s, m_l = max(d.Es / d.Ecm, 7.5), max(d.Es / (0.5 * d.Ecm), 15.0)
    for key, title, typed, code, f in (
            ("m_short_code", "Modular ratio, short term", d.m_short, m_s, "m = Es/Ecm ≥ 7.5"),
            ("m_long_code", "Modular ratio, long term", d.m_long, m_l, "m = Es/(Kc Ecm) ≥ 15, Kc = 0.5")):
        ok = typed >= code - 1e-6
        rec.append(CalcRecord(
            key=key, title=title, clause=cite("modular_ratio_code"), formula=f,
            values={"Es": (d.Es, "MPa"), "Ecm": (d.Ecm, "MPa"), "m used": (typed, "")},
            result=typed, unit="", limit=code, verdict=Verdict.OK if ok else Verdict.WARN,
            note=f"Code value {code:.2f}; used {typed:g}." + ("" if ok else " The value used is below IRC:22 cl. 604.3."),
            basis="IRC:22 cl. 604.3: m = Es/Ecm but not less than 7.5 for short-term loading, and Es/(Kc Ecm) with the "
                  "creep factor Kc = 0.5 but not less than 15 for permanent loading."))
    rec.append(CalcRecord(
        key="construction_method", title="Method of construction", clause=cite("construction_method"), formula="",
        values={}, result=0.0, unit="", verdict=Verdict.INFO,
        note=("Propped: the props carry the girder and the wet concrete, and every permanent load acts on the "
              "composite section. No construction-stage check of the bare steel girder."
              if d.construction == "propped" else
              "Un-propped: the steel girder alone carries its own weight, the shuttering and the wet concrete; "
              "it is checked for this construction stage (IRC:22 cl. 603.3.3.1)."),
        basis="IRC:22 cl. 601.1 and 604.1.1: the stresses depend on whether the girder is propped during construction; "
              "the ultimate flexural strength does not."))
    if layout is not None:
        if layout.span_type == "continuous" and len(layout.spans) > 1:
            lo = layout.effective_spans()
            rec.append(CalcRecord(
                key="lo_continuous", title="Effective spans Lo, continuous girder", clause=cite("eff_span_continuous"),
                formula="Lo = 0.8 L (outer span), 0.7 L (inner span), 0.25 (L1 + L2) (interior support)",
                values={k: (v, "mm") for k, v in lo}, result=min(v for _, v in lo), unit="mm", verdict=Verdict.INFO,
                note="; ".join(f"{k}: {v / 1000:.3f} m" for k, v in lo)
                     + f". The effective width above uses Lo = {d.span_eff / 1000:.3f} m.",
                basis="IRC:22 cl. 603.2.2 and Fig. 6b: the effective width of a continuous girder uses these effective "
                      "spans for the span and support moments."))
        gaps = []
        if layout.span_type == "continuous":
            gaps.append("continuous girder: hogging moments over the supports (Annex I.3), cracking of the deck "
                        "(cl. 603.1, 604.4) and bottom flange buckling near the supports (cl. 603.3.3.1) are not designed yet")
        if layout.alignment == "curved":
            gaps.append("curved girder: the checks treat the girder as straight; torsion and flange lateral bending "
                        "from curvature are not designed yet")
        if gaps:
            rec.append(CalcRecord(
                key="not_designed", title="Not designed in this version", clause=cite("scope_ss"), formula="",
                values={}, result=0.0, unit="", verdict=Verdict.WARN, note=(lambda t: t[0].upper() + t[1:])("; ".join(gaps)) + ".",
                basis="This version designs straight, simply supported girders. The items listed are part of IRC:22 "
                      "for this layout and must be checked separately."))

    fu_, f1, f2, f3 = is2062.GRADES[d.steel_grade]
    info("fu", f"Steel {d.steel_grade}: fu", cite("steel"), "table", {}, fu_, "MPa")
    for key, band, val in (("fy1", "t < 20 mm", f1), ("fy2", "20 <= t <= 40 mm", f2), ("fy3", "t > 40 mm", f3)):
        info(key, f"Steel {d.steel_grade}: fy, {band}", cite("steel"), "table", {}, val, "MPa")
    fu_w = min(d.weld_fu, fu_)
    info("f_wd", "Design shear strength of fillet weld (shop)", cite("fillet_weld"),
         "fu / (sqrt(3) x gamma_mw), fu = smaller of weld and parent metal",
         {"fu weld": (d.weld_fu, "MPa"), "fu parent": (fu_, "MPa"), "gamma_mw": (d.gamma_mw, "-")},
         fu_w / sqrt(3) / d.gamma_mw, "MPa")
    return r
