"""Design Data inputs, as on Excel sheet '2. Design Data'. Lengths in mm, stresses in MPa."""
from __future__ import annotations

import math
from dataclasses import dataclass, fields

from scd.materials import concrete as _concrete
from scd.materials import is2062
from scd.modules.section_properties.geometry import Deck

GIRDER_POSITIONS = ("inner", "outer")
CONSTRUCTION = {"unpropped": "Un-propped (steel girder carries the wet concrete)",
                "propped": "Propped (props carry the wet concrete)"}


@dataclass
class DesignData:
    # Geometry (defaults: PP83-PP84)
    span_total: float = 59074.0
    span_eff: float = 58174.0       # full girder length = bearing c/c 57 174 + 2 x 500 (Viraj, v0.13.6; Excel used 57 045)
    n_girders: int = 11
    spacing: float = 2250.0
    bearing_to_ej: float = 950.0
    bearing_to_end: float = 500.0
    cantilever: float = 1500.0
    deck_width: float = 25500.0
    cb_width: float = 500.0
    cb_height: float = 1200.0
    cb_area: float = 0.32e6          # mm2
    n_cb: int = 2
    # Deck slab
    slab_t: float = 200.0
    deck_sheet_t: float = 75.0
    haunch: float = 0.0              # gap between steel and slab soffit used in section properties
    wc_t: float = 50.0
    wc_density: float = 22.0         # kN/m3
    overlay: float = 0.0             # kN/m2
    b_eff_override: float = 0.0      # 0 = use IRC:22 cl. 603.2.1
    m_long: float = 15.0
    m_short: float = 7.5
    construction: str = "unpropped"  # IRC:22 cl. 601.1, 604.1.1: "unpropped" (steel carries the wet concrete) or "propped"
    # Concrete
    concrete_grade: str = "M45"
    Ecm: float = 34000.0
    aggregate: str = "quartzite"     # IRC:22 Table III.1 note: Ecm factor 1.0 quartzite/granite, 0.9, 0.7, 1.2
    density_hard: float = 25.0
    density_wet: float = 26.0
    alpha: float = 1.2e-5
    # Structural steel
    steel_grade: str = "E350"
    Es: float = 200000.0
    G: float = 77000.0
    nu: float = 0.3
    steel_density: float = 78.54
    web_r1: str = "axial"            # Table 2 web "generally": r1 from the axial force (default) or the web bending stress (Viraj 2026-12-16)
    web_stress: str = "yield"        # Amendment 1 stresses at ULS: "yield" fcw = fyw (default, Viraj 2026-12-21) or "actual" (factored construction M on the gross steel section)
    web_method: str = "amd1"         # slender web: "amd1" = IRC:22 Amendment 1 Fig. 4b (Viraj, 2026-12-16); "sp120" = SP:120 Annex 2 / Excel
    # Studs, rebar, welds
    stud_fu: float = 495.0
    stud_fy: float = 385.0
    stud_elongation: float = 18.0
    rebar_fy: float = 550.0
    weld_fu: float = 410.0
    gamma_mw: float = 1.25

    def validate(self) -> list[str]:
        nums = [getattr(self, f.name) for f in fields(self) if f.type in ("float", "int")]
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in nums):
            return ["All design data values must be finite numbers."]
        e: list[str] = []
        if self.span_total <= 0:
            e.append("Total span must be greater than 0 m.")
        if self.span_eff <= 0:
            e.append("Effective span must be greater than 0 m.")
        elif self.span_eff > self.span_total:
            e.append("Effective span cannot exceed the total span.")
        if self.n_girders < 2 or self.n_girders != int(self.n_girders):
            e.append("Number of girders must be a whole number, at least 2.")
        if self.spacing <= 0:
            e.append("Girder spacing must be greater than 0 m.")
        for name, v in (("Cantilever", self.cantilever), ("Deck sheet thickness", self.deck_sheet_t),
                        ("Haunch", self.haunch), ("Wearing coat thickness", self.wc_t),
                        ("Effective width override", self.b_eff_override)):
            if v < 0:
                e.append(f"{name} cannot be negative.")
        if self.deck_width <= 0:
            e.append("Total deck width must be greater than 0 m.")
        if self.slab_t <= 0:
            e.append("Slab thickness must be greater than 0 mm.")
        if min(self.m_long, self.m_short) <= 0:
            e.append("Modular ratios must be greater than 0.")
        if self.web_method not in ("amd1", "sp120"):
            e.append("Slender web method must be amd1 or sp120.")
        if self.web_stress not in ("yield", "actual"):
            e.append("Web stresses for the slender web must be yield or actual.")
        if self.web_r1 not in ("axial", "bending"):
            e.append("Web stress ratio r1 must be axial or bending.")
        if self.construction not in CONSTRUCTION:
            e.append("Construction method must be unpropped or propped.")
        if self.aggregate not in _concrete.AGGREGATES:
            e.append(f"Unknown aggregate '{self.aggregate}'.")
        if self.concrete_grade not in _concrete.GRADES:
            e.append(f"Unknown concrete grade '{self.concrete_grade}'.")
        if self.steel_grade not in is2062.GRADES:
            e.append(f"Unknown steel grade '{self.steel_grade}'.")
        if min(self.Ecm, self.Es) <= 0:
            e.append("Elastic moduli must be greater than 0 MPa.")
        if self.weld_fu <= 0:
            e.append("Weld ultimate strength must be greater than 0 MPa.")
        if self.gamma_mw <= 0:
            e.append("Weld partial safety factor must be greater than 0.")
        return e

    def deck(self, girder: str = "inner") -> Deck:
        """Deck slab acting with one girder, for the Section Properties module."""
        from .calcs import effective_width
        b = self.b_eff_override or effective_width(self.span_eff, self.spacing, self.cantilever, girder)
        return Deck(b_eff=b, t=self.slab_t, haunch=self.haunch,
                    fck=_concrete.concrete(self.concrete_grade).fck, Ecm=self.Ecm)
