"""Inputs used by the design checks (Modules 4 to 10) that Design Data does not already hold."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields


@dataclass
class CheckInputs:
    # ULS: partial factors (IRC:22-2015 Table 1, IRC:24-2010 cl. 503.4)
    gamma_m0: float = 1.10
    gamma_c: float = 1.50
    alpha_cc: float = 0.67
    # Web panels and lateral restraint
    stiffener_spacing: float = 3000.0       # c, mm; 0 = stiffeners at supports only
    shear_revised_web: int = 1              # 1 = shear area on the revised web (design note); 0 = full web (IRC:24 509.4.1.1)
    L_LT: float = 6000.0                    # effective length for LTB in construction stage, mm
    K_LT: float = 1.0
    Kw_LT: float = 1.0
    c1: float = 1.132                       # IRC:24 Table C.1, simply supported + UDL, K = 1
    c2: float = 0.459
    c3: float = 0.525
    # SLS (IRC:22 cl. 604.3.1)
    gamma_m_ser: float = 1.0
    conc_stress_factor: float = 0.48        # x fck
    shrinkage_strain: float = 0.0002
    creep_factor: float = 0.5
    extra_deck_top: float = 0.0             # user stresses from temperature difference etc., N/mm2 (+ compression)
    extra_girder_top: float = 0.0
    extra_girder_bot: float = 0.0
    defl_ll: float = 0.0                    # live load deflection from the analysis, mm (0 = estimate)
    defl_total: float = 0.0                 # total deflection from the analysis, mm (0 = estimate)
    precamber: int = 1                      # 1 = precamber provided for permanent loads (IRC:22 cl. 604.3.2)
    # Fatigue (IRC:22 cl. 605)
    n_cycles: float = 2.0e6
    detail_flange: float = 92.0             # detail category, N/mm2
    detail_web_shear: float = 92.0
    gamma_mft: float = 1.25
    gamma_fft: float = 1.0
    # Shear connectors (IRC:22 cl. 606)
    stud_dia: float = 20.0
    stud_height: float = 100.0
    studs_per_row: int = 3
    stud_pitch_trans: float = 150.0         # c/c of studs across the flange, mm
    stud_spacing_end: float = 150.0         # provided, mm
    stud_spacing_mid: float = 300.0
    gamma_m_conn: float = 1.25              # on H1 = As fy / gamma (IRC:22 cl. 606.4.1.1)
    connector_dl_all_stages: int = 1        # 1 = steel-stage shear also in VL (as SP:120 and the Excel note)
    trans_bar_top: float = 16.0
    trans_spacing_top: float = 150.0
    trans_bar_bot: float = 16.0
    trans_spacing_bot: float = 150.0
    # Stiffeners (IRC:24 cl. 509.7)
    int_stiff_b: float = 150.0              # outstand, mm (one each side of the web)
    int_stiff_t: float = 12.0
    stiff_weld: float = 6.0                 # fillet leg, intermediate stiffener to web, mm (two sided)
    brg_stiff_b: float = 250.0
    brg_stiff_t: float = 25.0
    brg_stiff_pairs: int = 2
    bearing_length: float = 300.0           # b1, stiff bearing length, mm
    support_reaction: float = 0.0           # ULS support reaction, kN (0 = largest ULS shear entered)
    # Welds (IRC:24 cl. 512)
    weld_top: float = 8.0                   # fillet leg size, web to top flange, mm (two sided)
    weld_bot: float = 8.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "CheckInputs":
        c = cls()
        for f in fields(cls):
            if d and f.name in d:
                v = float(d[f.name])
                setattr(c, f.name, int(round(v)) if f.type in ("int", int) else v)
        return c

    def validate(self) -> list[str]:
        e = []
        for f in fields(self):
            v = getattr(self, f.name)
            if not isinstance(v, (int, float)) or not math.isfinite(v):
                e.append(f"{f.name} must be a number.")
            elif v < 0:
                e.append(f"{LABEL.get(f.name, f.name)} cannot be negative.")
        if not e:
            for n in ("gamma_m0", "gamma_c", "L_LT", "K_LT", "Kw_LT", "c1", "stud_dia", "stud_height",
                      "studs_per_row", "n_cycles", "gamma_mft", "int_stiff_t", "brg_stiff_t", "brg_stiff_pairs"):
                if getattr(self, n) <= 0:
                    e.append(f"{LABEL.get(n, n)} must be greater than 0.")
            if self.stud_dia not in STUD_DIAS:
                e.append(f"Stud diameter must be one of {', '.join(str(int(x)) for x in STUD_DIAS)} mm (IRC:22-2015 Table 7).")
        return e


STUD_DIAS = (16.0, 18.0, 20.0, 22.0, 25.0)

# name, label, unit, factor (stored = shown x factor), decimals
GROUPS: list[tuple[str, list[tuple]]] = [
    ("Partial safety factors", [
        ("gamma_m0", "γm0, steel (yield)", "", 1, 2), ("gamma_c", "γc, concrete", "", 1, 2),
        ("alpha_cc", "αcc, long-term concrete factor", "", 1, 2)]),
    ("Web panels and lateral restraint", [
        ("stiffener_spacing", "Intermediate stiffener spacing c (0 = none)", "mm", 1, 0),
        ("shear_revised_web", "Shear area on the revised web (1 = yes, 0 = full web)", "", 1, 0),
        ("L_LT", "Effective length for LTB, construction stage", "mm", 1, 0),
        ("K_LT", "Effective length factor K", "", 1, 2), ("Kw_LT", "Warping restraint factor Kw", "", 1, 2),
        ("c1", "c1 (IRC:24 Table C.1)", "", 1, 3), ("c2", "c2", "", 1, 3), ("c3", "c3", "", 1, 3)]),
    ("Serviceability", [
        ("gamma_m_ser", "γm,ser for steel stress limits", "", 1, 2),
        ("conc_stress_factor", "Concrete compressive stress limit (x fck)", "", 1, 2),
        ("shrinkage_strain", "Differential shrinkage strain", "", 1, 5),
        ("creep_factor", "Creep factor on shrinkage stress", "", 1, 2),
        ("extra_deck_top", "Added stress, top of deck (temperature etc.)", "MPa", 1, 2),
        ("extra_girder_top", "Added stress, top of girder", "MPa", 1, 2),
        ("extra_girder_bot", "Added stress, bottom of girder", "MPa", 1, 2),
        ("defl_ll", "Live load deflection from analysis (0 = estimate)", "mm", 1, 1),
        ("defl_total", "Total deflection from analysis (0 = estimate)", "mm", 1, 1),
        ("precamber", "Precamber provided for permanent loads (1 = yes)", "", 1, 0)]),
    ("Fatigue", [
        ("n_cycles", "Number of stress cycles NSC", "", 1, 0),
        ("detail_flange", "Detail category, flange (normal stress)", "MPa", 1, 0),
        ("detail_web_shear", "Detail category, web (shear stress)", "MPa", 1, 0),
        ("gamma_mft", "γmft (IRC:22 Table 3)", "", 1, 2), ("gamma_fft", "γfft", "", 1, 2)]),
    ("Shear connectors", [
        ("stud_dia", "Stud diameter", "mm", 1, 0), ("stud_height", "Stud height", "mm", 1, 0),
        ("studs_per_row", "Studs per row", "", 1, 0),
        ("stud_pitch_trans", "Stud pitch across the flange (c/c)", "mm", 1, 0),
        ("stud_spacing_end", "Spacing provided, end and splice I", "mm", 1, 0),
        ("stud_spacing_mid", "Spacing provided, splice II and mid span", "mm", 1, 0),
        ("gamma_m_conn", "γm in H1 = As fy / γm", "", 1, 2),
        ("connector_dl_all_stages", "Include steel-stage shear in VL (1 = yes)", "", 1, 0),
        ("trans_bar_top", "Transverse bar, top", "mm", 1, 0), ("trans_spacing_top", "spacing", "mm", 1, 0),
        ("trans_bar_bot", "Transverse bar, bottom", "mm", 1, 0), ("trans_spacing_bot", "spacing", "mm", 1, 0)]),
    ("Stiffeners", [
        ("int_stiff_b", "Intermediate stiffener outstand", "mm", 1, 0), ("int_stiff_t", "thickness", "mm", 1, 0),
        ("stiff_weld", "Fillet weld, intermediate stiffener to web", "mm", 1, 0),
        ("brg_stiff_b", "Bearing stiffener outstand", "mm", 1, 0), ("brg_stiff_t", "thickness", "mm", 1, 0),
        ("brg_stiff_pairs", "Bearing stiffener pairs", "", 1, 0),
        ("bearing_length", "Stiff bearing length b1", "mm", 1, 0),
        ("support_reaction", "ULS support reaction (0 = largest ULS shear)", "kN", 1, 0)]),
    ("Welds", [("weld_top", "Fillet weld, web to top flange", "mm", 1, 0),
               ("weld_bot", "Fillet weld, web to bottom flange", "mm", 1, 0)]),
]
LABEL = {n: lab for _, rows in GROUPS for n, lab, *_ in rows}
