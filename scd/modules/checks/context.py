"""What every check needs for one force location: the revised section by stage, materials and forces."""
from __future__ import annotations

from dataclasses import dataclass

from scd.materials import concrete as _concrete
from scd.materials.is2062 import flange_fy, fu as fu_of, fy as fy_of
from scd.modules.forces.model import COMBO_TYPES, ForceRow, Forces, Location, stage_split
from scd.modules.section_properties.effective_web import effective_web_hole
from scd.modules.section_properties.geometry import Deck, IGirder
from scd.modules.section_properties.properties import SectionProps
from scd.modules.section_properties.stages import composite_props, steel_props, steel_rects

from .inputs import CheckInputs


@dataclass
class Ctx:
    loc: Location
    forces: Forces
    g: IGirder
    deck: Deck
    hole: tuple[float, float] | None
    steel: SectionProps          # revised steel section
    short: SectionProps          # revised composite, m short
    long: SectionProps           # revised composite, m long
    steel_gross: SectionProps
    m_short: float
    m_long: float
    fy_top: float
    fy_web: float
    fy_bot: float
    fu: float
    fck: float
    Ecm: float
    Es: float
    G: float
    nu: float
    span: float
    rebar_fy: float
    weld_fu: float
    gamma_mw: float
    inp: CheckInputs
    propped: bool = False        # IRC:22 cl. 604.1.1: props carry the steel stage; permanent loads on the composite
    web_method: str = "amd1"
    web_ratio: float = 1.0       # fcw/fyw for the Amendment 1 slender web: 1.0 at yield (default), < 1 with actual stresses
    web_r1: str = "axial"        # Table 2 web "generally": r1 from axial force (default) or from bending
    alpha: float = 1.2e-5        # coefficient of thermal expansion (IRC:SP:120: 12e-6 /°C for composite sections)
    b_restraint: float = 0.0     # slab width restrained by temperature (IRC:SP:120 sec. 5: full width to the girder's share)
    wc_t: float = 50.0           # wearing coat (surfacing) thickness, mm: T1 of IRC:6 Fig. 16b depends on it

    @property
    def fy_min(self) -> float:
        return min(self.fy_top, self.fy_web, self.fy_bot)

    @property
    def d_eff(self) -> float:
        """Web depth with the ineffective strip removed (for bending only)."""
        return self.g.web_d - (self.hole[1] if self.hole else 0.0)

    @property
    def d_shear(self) -> float:
        """Web depth for shear: the full web (IRC:24 cl. 509.4.1.1; IRC:SP:120 worked example 7.2(B); EN 1993-1-5 cl. 5)
        by default, or the revised web (ineffective strip removed, as the Excel design note) when shear_revised_web = 1."""
        return self.d_eff if self.inp.shear_revised_web else self.g.web_d

    def rows(self, ctype: str) -> list[ForceRow]:
        """Non-empty rows of a combination type, with the My sign convention applied."""
        out = []
        for r in self.loc.combos.get(ctype, []):
            d = self.loc.design_row(r)
            if any(getattr(d, c) for c in ("N", "Vy", "Vz", "Mx", "My", "Mz")):
                out.append(d)
        return out

    def split(self, ctype: str, row: ForceRow) -> dict[str, float]:
        """My (kNm) by stage. Construction rows act on the steel section alone."""
        if ctype == "Construction":
            return {"steel": row.My, "long": 0.0, "short": 0.0}
        raw = next((r for r in self.loc.combos[ctype] if r.name == row.name), row)
        s = stage_split(self.forces, self.loc, ctype, raw)
        if self.propped:      # IRC:22 cl. 604.1.1(2): after the props are removed the composite section carries it all
            s = {"steel": 0.0, "long": s["long"] + s["steel"], "short": s["short"]}
        return s

    def stresses(self, ctype: str, row: ForceRow, short_factor: float = 1.0) -> dict[str, float]:
        """Elastic bending stresses (N/mm2, compression +) summed stage by stage (IRC:22 cl. 604.3). short_factor
        scales the short-term (live load) share, e.g. 0.75 when temperature leads the rare combination."""
        s = self.split(ctype, row)
        Ms, Ml, Mx = s["steel"] * 1e6, s["long"] * 1e6, s["short"] * 1e6 * short_factor
        out = {
            "girder_top": Ms / self.steel.Ztop_girder + Ml / self.long.Ztop_girder + Mx / self.short.Ztop_girder,
            "girder_bot": -(Ms / self.steel.Zbot + Ml / self.long.Zbot + Mx / self.short.Zbot),
            "deck_top": Ml / (self.long.Ztop_deck * self.m_long) + Mx / (self.short.Ztop_deck * self.m_short),
        }
        return out


def web_stress_ratio(loc: Location, g: IGirder, gross: SectionProps, mode: str) -> float:
    """fcw/fyw at the top of the web for IRC:22 Amendment 1 Fig. 4b. "yield" (default, Viraj 2026-12-21): 1.0, the
    section is taken at yield as the ULS moment capacity assumes. "actual": the largest factored construction-stage
    moment on the gross steel section, fcw = M (yt - tf) / I (as IRC:SP:120 Annex 2 works its example on the steel
    section), capped at 1.0. No construction rows: 1.0."""
    if mode != "actual":
        return 1.0
    rows = [loc.design_row(r) for r in loc.combos.get("Construction", [])]
    M = max((abs(r.My) for r in rows), default=0.0) * 1e6
    if M <= 0:
        return 1.0
    fcw = M * (gross.ytop_girder - g.t_top) / gross.I
    return max(min(fcw / fy_of(g.grade, g.web_t), 1.0), 0.0)


def build_ctx(loc: Location, forces: Forces, g: IGirder, deck: Deck, design, inp: CheckInputs) -> Ctx:
    gross = steel_props(g)
    ratio = web_stress_ratio(loc, g, gross, getattr(design, "web_stress", "yield"))
    hole = effective_web_hole(g, gross.ytop_girder, getattr(design, "web_method", "amd1"), getattr(design, "web_r1", "axial"),
                              ratio)
    conc = _concrete.concrete(design.concrete_grade)
    return Ctx(
        loc=loc, forces=forces, g=g, deck=deck, hole=hole,
        steel=steel_props(g, hole), short=composite_props(g, deck, design.m_short, hole),
        long=composite_props(g, deck, design.m_long, hole), steel_gross=gross,
        m_short=design.m_short, m_long=design.m_long,
        fy_top=flange_fy(g.grade, g.top), fy_web=fy_of(g.grade, g.web_t), fy_bot=flange_fy(g.grade, g.bottom),
        fu=fu_of(g.grade), fck=conc.fck, Ecm=design.Ecm, Es=design.Es, G=design.G, nu=design.nu,
        span=design.span_eff, rebar_fy=design.rebar_fy, weld_fu=design.weld_fu, gamma_mw=design.gamma_mw,
        inp=inp, propped=getattr(design, "construction", "unpropped") == "propped",
        alpha=getattr(design, "alpha", 1.2e-5), wc_t=float(getattr(design, "wc_t", 50.0) or 0.0), b_restraint=max(deck.b_eff, getattr(design, "spacing", 0.0)),
        web_method=getattr(design, "web_method", "amd1"), web_r1=getattr(design, "web_r1", "axial"), web_ratio=ratio)


def steel_rects_revised(ctx: Ctx):
    return steel_rects(ctx.g, ctx.hole)


COMBOS_ULS = ("ULS", "Seismic")
__all__ = ["Ctx", "build_ctx", "COMBO_TYPES", "COMBOS_ULS"]
