"""Derived design data: effective widths, deck areas, material strengths."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt

from scd.core.records import CalcRecord
from scd.materials import concrete as _concrete
from scd.materials import is2062

from .model import DesignData

EFF_CLAUSE = "IRC:22-2015 cl. 603.2.1"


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


def run_design_data(d: DesignData, bf_top: float) -> DesignDataReport:
    """bf_top: top flange width (mm) used for the deck area over the flange."""
    r = DesignDataReport(d, bf_top)
    v, rec = r.values, r.records

    def info(key, title, clause, formula, values, result, unit, note=""):
        v[key] = result
        rec.append(CalcRecord(key, title, clause, formula, values, result, unit, note=note))

    # Geometry
    w_req = (d.n_girders - 1) * d.spacing + 2 * d.cantilever
    rec.append(CalcRecord.check(
        key="deck_width_check", title="Deck width from girder layout", clause="Geometry",
        formula="(n - 1) x s + 2 x cantilever = total deck width",
        values={"n": (d.n_girders, "-"), "s": (d.spacing, "mm"), "cantilever": (d.cantilever, "mm"),
                "Total deck width": (d.deck_width, "mm")},
        result=abs(w_req - d.deck_width), unit="mm", limit=1.0,
        note=f"Girder layout gives {w_req:,.0f} mm."))
    info("clear_carriageway", "Clear carriageway width", "Geometry", "W - n_cb x b_cb",
         {"W": (d.deck_width, "mm"), "n_cb": (d.n_cb, "-"), "b_cb": (d.cb_width, "mm")},
         d.deck_width - d.n_cb * d.cb_width, "mm")
    t_fl = d.slab_t + d.deck_sheet_t
    info("t_at_flange", "Slab thickness over the top flange", "Geometry", "t_slab + t_deck sheet",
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
        info(f"area_{g}", f"Deck area over {label} girder", "Geometry",
             "(b_eff - b_f) x t_slab + b_f x (t_slab + t_deck sheet)",
             {"b_eff": (b_used, "mm"), "b_f": (bf_top, "mm"), "t_slab": (d.slab_t, "mm"),
              "t over flange": (t_fl, "mm")}, area, "mm2")
        info(f"t_avg_{g}", f"Average deck thickness, {label} girder", "Geometry", "A / b_eff",
             {"A": (area, "mm2"), "b_eff": (b_used, "mm")}, area / b_used, "mm")
        for m, tag in ((d.m_long, "long"), (d.m_short, "short")):
            kind = "permanent" if tag == "long" else "transient"
            info(f"w_eq_{g}_{tag}", f"Equivalent slab width, {label} girder, {kind} loads", "Modular ratio",
                 "b_eff / m", {"b_eff": (b_used, "mm"), "m": (m, "-")}, b_used / m, "mm")

    # Materials
    c = _concrete.concrete(d.concrete_grade)
    info("fck", f"Concrete {c.grade}: fck", "IRC:112-2020 Table 6.5", "table", {}, c.fck, "MPa")
    info("fctm", f"Concrete {c.grade}: fctm", "IRC:112-2020 Table 6.5", "table", {}, c.fctm, "MPa")
    info("Ecm_table", f"Concrete {c.grade}: Ecm (table)", "IRC:112-2020 Table 6.5", "table", {}, c.Ecm, "MPa",
         note="" if d.Ecm == c.Ecm else f"Design uses Ecm = {d.Ecm:,.0f} MPa (user input).")
    info("Es_Ecm", "Short-term ratio Es/Ecm (for information)", "IRC:22-2015 cl. 603.2.2", "Es / Ecm",
         {"Es": (d.Es, "MPa"), "Ecm": (d.Ecm, "MPa")}, d.Es / d.Ecm, "-",
         note=f"Modular ratios used: {d.m_short:g} transient, {d.m_long:g} permanent.")
    fu_, f1, f2, f3 = is2062.GRADES[d.steel_grade]
    info("fu", f"Steel {d.steel_grade}: fu", "IS 2062:2011 Table 2", "table", {}, fu_, "MPa")
    for key, band, val in (("fy1", "t < 20 mm", f1), ("fy2", "20 <= t <= 40 mm", f2), ("fy3", "t > 40 mm", f3)):
        info(key, f"Steel {d.steel_grade}: fy, {band}", "IS 2062:2011 Table 2", "table", {}, val, "MPa")
    fu_w = min(d.weld_fu, fu_)
    info("f_wd", "Design shear strength of fillet weld (shop)", "IRC:24-2010 cl. 512.4.5.1.1",
         "fu / (sqrt(3) x gamma_mw), fu = smaller of weld and parent metal",
         {"fu weld": (d.weld_fu, "MPa"), "fu parent": (fu_, "MPa"), "gamma_mw": (d.gamma_mw, "-")},
         fu_w / sqrt(3) / d.gamma_mw, "MPa")
    return r
