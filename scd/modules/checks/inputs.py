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
    shear_revised_web: int = 0              # 0 = full web (IRC:24 509.4.1.1, SP:120 ex., EN 1993-1-5 cl. 5) default from 2026-12-16; 1 = revised web (design note)
    L_LT: float = 5104.0                    # distance between cross frames (largest bay); LLT = this, x1.2 if llt_12 (Viraj 2026-12-17)
    llt_12: int = 0                         # 1 = LLT = 1.2 x L_LT (IRC:24 cl. 509.3.2 destabilising load); 0 = bare bay, yg carries the load height
    mcr_gross: int = 0                      # 0 = Mcr on the effective section (default, Viraj 2026-12-17); 1 = gross steel section
    yg_irc24: int = 1                       # 1 = IRC:24 Annex C sign (+ when the load acts towards the shear centre, default, Viraj 2026-12-17); 0 = IRC:SP:120 example sign
    ltb_load_top: int = 0                   # 0 = at the centroid (IRC:SP:120, Viraj 2026-12-17 default); 1 = wet concrete on the top flange (IRC:24 Annex C)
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
    sls_source: int = 1                     # SLS stresses from: 1 = unfactored load cases of each location (M/Z per case), 0 = rare combination rows
    sls_web: int = 0                        # slender web for SLS: 0 = same strip as ULS (default), 1 = Amendment 1 from the actual rare stresses (Viraj 2026-12-21)
    g_sls_dl: float = 1.0                   # rare combination factors (IRC:6 Table B.4, IRC:SP:120 example): DL, SIDL, surfacing
    g_sls_sidl: float = 1.0
    g_sls_wc: float = 1.2
    temp_method: int = 1                    # temperature difference: 1 = calculate (IRC:6 Fig. 16b), 0 = typed stresses only
    psi_temp: float = 0.6                   # temperature with full live load (IRC:6 Table B.4 rare, as IRC:SP:120)
    psi_ll_temp: float = 0.75               # live load share when temperature leads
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
    # Splices (IRC:24 cl. 512.5, 512.6), HSFG bolts
    gamma_m1: float = 1.25                  # ultimate stress (IRC:24 Table 1)
    bolt_d: float = 24.0
    bolt_fub: float = 1000.0                # property class 10.9
    hole_clear: float = 1.5                 # hole = d + 1.5 (IRC:24 cl. 512.5.4(a))
    slip_mu: float = 0.35                   # sand blasted (IS 800 Table 20)
    slip_ne: float = 2.0
    slip_kh: float = 1.0
    gamma_mf_sls: float = 1.10              # slip at service (IS 800 cl. 10.4.3)
    gamma_mb: float = 1.25
    bolt_nn: float = 1.0
    bolt_ns: float = 1.0
    packing_t: float = 0.0
    bolt_margin: float = 1.10               # extra bolts, as the design note (10 %)
    splice_e: float = 40.0
    splice_p_long: float = 65.0
    splice_web_gap: float = 10.0            # clear gap, web face to inner cover plate (weld + clearance), mm
    s1_top_tp: float = 16.0
    s1_top_wo: float = 0.0                # 0 = from the bolt layout (v0.12)
    s1_top_wi: float = 0.0
    s1_top_nl: int = 6
    s1_top_nt: int = 6
    s1_top_pt: float = 100.0
    s1_bot_tp: float = 20.0
    s1_bot_wo: float = 0.0                # 0 = from the bolt layout (v0.12)
    s1_bot_wi: float = 0.0
    s1_bot_nl: int = 8
    s1_bot_nt: int = 6
    s1_bot_pt: float = 100.0
    s1_web_tp: float = 16.0
    s1_web_nc: int = 3
    s1_web_nr: int = 25
    s1_web_p: float = 75.0
    s1_web_e: float = 40.0
    s2_top_tp: float = 16.0
    s2_top_wo: float = 0.0                # 0 = from the bolt layout (v0.12)
    s2_top_wi: float = 0.0
    s2_top_nl: int = 8
    s2_top_nt: int = 6
    s2_top_pt: float = 100.0
    s2_bot_tp: float = 32.0
    s2_bot_wo: float = 0.0                # 0 = from the bolt layout (v0.12)
    s2_bot_wi: float = 0.0
    s2_bot_nl: int = 12
    s2_bot_nt: int = 8
    s2_bot_pt: float = 85.0
    s2_web_tp: float = 16.0
    s2_web_nc: int = 3
    s2_web_nr: int = 25
    s2_web_p: float = 75.0
    s2_web_e: float = 40.0
    # End cross girder (Excel sheet 14): plate girder and unfactored forces per load
    cg_bt: float = 500.0
    cg_tt: float = 20.0
    cg_D: float = 2100.0
    cg_tw: float = 20.0
    cg_bb: float = 700.0
    cg_tb: float = 25.0
    cg_c: float = 3000.0                    # stiffener spacing on the cross girder web
    cg_L_LT: float = 6000.0
    cg_c1: float = 1.132                    # IRC:24 Table C.1 for the cross girder (K = 1.0), own values (v0.18.1)
    cg_c2: float = 0.459
    cg_c3: float = 0.525
    cg_M_dl: float = 135.0                  # service: self weight + deck, kNm
    cg_V_dl: float = 52.0
    cg_M_sidl: float = 61.0                 # SIDL + wearing coat
    cg_V_sidl: float = 23.0
    cg_M_ll: float = 241.0
    cg_V_ll: float = 121.0
    cg_Mj_dl: float = 929.0                 # jacking: self weight + deck
    cg_Vj_dl: float = 711.0
    cg_Mj_sidl: float = 344.0
    cg_Vj_sidl: float = 280.0
    cg_Mj_cl: float = 352.0                 # construction load during jacking (no live load)
    cg_Vj_cl: float = 268.0
    gamma_g: float = 1.35                   # IRC:6 Table B.1, permanent
    gamma_q: float = 1.50                   # IRC:6 Table B.1, live / construction load
    cg_js_b: float = 240.0                  # jacking stiffener outstand
    cg_js_t: float = 20.0
    cg_js_pairs: int = 1
    cg_js_b1: float = 40.0                  # stiff bearing length of the jack
    # Cross-frame bracing (Excel sheet 15)
    br_pz33: float = 512.5                  # wind pressure for Vb = 33 m/s at deck level, N/m2 (IRC:6 Table 12)
    br_vb: float = 39.0                     # basic wind speed, m/s
    br_depth: float = 5625.0                # exposed depth of superstructure, mm
    br_G: float = 2.0
    br_Cd: float = 2.15
    br_spacing: float = 6000.0              # c/c of cross frames, mm
    br_gamma_w: float = 1.5
    br_gamma_r: float = 1.15
    br_centrifugal: float = 0.0             # kN per frame
    br_girder_spacing: float = 2250.0       # mm
    br_frame_h: float = 2000.0              # depth between top and bottom chords, mm
    br_diagonals: int = 2                   # diagonals sharing the shear (2 for an X frame)
    br_angle_b: float = 100.0
    br_angle_t: float = 10.0
    br_fy: float = 250.0
    br_fu: float = 410.0
    br_gusset_t: float = 16.0
    br_bolts: int = 4                       # bolts in line in the end connection
    br_type: int = 1                        # 1 X bolted gussets, 2 X welded gussets, 3 K frame (Viraj, v0.12)
    br_cs_b: float = 180.0                  # connection stiffener at a cross frame, outstand each side, mm
    br_cs_t: float = 16.0
    br_gs_bolts: int = 4                    # bolts, gusset to connection stiffener (bolted lap), each gusset
    br_gs_weld: float = 6.0                 # fillet size, gusset to connection stiffener (welded type)
    br_gs_L: float = 300.0                  # weld length along the gusset, each face
    # Seismic stoppers (Excel sheet 16)
    st_W: float = 21107.7                   # DL + SIDL of the span, kN
    st_LL: float = 664.8                    # live load in the transverse direction (20 %), kN
    st_Z: float = 0.16
    st_I: float = 1.5
    st_Sa_g: float = 2.5
    st_gamma: float = 1.5
    st_n_long: int = 7
    st_n_trans: int = 8
    st_l_e: float = 350.0
    st_l_d: float = 350.0
    st_l_tw: float = 20.0
    st_l_b: float = 350.0
    st_l_tf: float = 20.0
    st_l_L: float = 900.0
    st_t_e: float = 450.0
    st_t_d: float = 450.0
    st_t_tw: float = 20.0
    st_t_b: float = 450.0
    st_t_tf: float = 20.0
    st_t_L: float = 480.0
    st_weld: float = 10.0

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

    @property
    def L_LT_eff(self) -> float:
        """Effective length for LTB, construction stage: the restraint spacing, x1.2 when llt_12 (IRC:24 cl. 509.3.2)."""
        return self.L_LT * (1.2 if self.llt_12 else 1.0)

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
                      "studs_per_row", "n_cycles", "gamma_mft", "int_stiff_t", "brg_stiff_t", "brg_stiff_pairs",
                      "gamma_m1", "bolt_d", "bolt_fub", "slip_ne", "gamma_mf_sls", "gamma_mb", "splice_e", "splice_p_long",
                      *[f"s{k}_{p}_{f}" for k in (1, 2) for p in ("top", "bot") for f in ("tp", "nl", "nt", "pt")],
                      *[f"s{k}_web_{f}" for k in (1, 2) for f in ("tp", "nc", "nr", "p", "e")],
                      "cg_bt", "cg_tt", "cg_D", "cg_tw", "cg_bb", "cg_tb", "cg_c", "cg_L_LT", "cg_c1", "cg_js_t", "cg_js_pairs",
                      "br_spacing", "br_girder_spacing", "br_frame_h", "br_diagonals", "br_angle_b", "br_angle_t", "br_fy",
                      "br_fu", "br_gusset_t", "br_bolts", "br_gs_bolts", "br_gs_weld", "br_gs_L", "br_cs_b", "br_cs_t", "st_n_long", "st_n_trans", "st_l_d", "st_l_tw", "st_l_b",
                      "st_l_tf", "st_l_L", "st_t_d", "st_t_tw", "st_t_b", "st_t_tf", "st_t_L", "st_weld"):
                if getattr(self, n) <= 0:
                    e.append(f"{LABEL.get(n, n)} must be greater than 0.")
            if not (0 <= self.psi_temp <= 1 and 0 <= self.psi_ll_temp <= 1):
                e.append("Temperature and live load combination factors must be between 0 and 1.")
            if self.sls_source not in (0, 1):
                e.append("SLS stresses from must be 1 (load cases) or 0 (rare combination rows).")
            if self.sls_web not in (0, 1):
                e.append("Slender web for SLS must be 0 (same as ULS) or 1 (actual SLS stresses).")
            if self.temp_method not in (0, 1):
                e.append("Temperature difference stresses must be 1 (calculate) or 0 (by hand).")
            if self.mcr_gross not in (0, 1):
                e.append("Mcr section must be 0 (effective) or 1 (gross).")
            if self.llt_12 not in (0, 1):
                e.append("LLT x 1.2 must be 1 (yes) or 0 (no).")
            if self.yg_irc24 not in (0, 1):
                e.append("yg sign must be 1 (IRC:24) or 0 (IRC:SP:120 example).")
            if self.ltb_load_top not in (0, 1):
                e.append("LTB load level must be 1 (top flange) or 0 (centroid).")
            if self.br_type not in (1, 2, 3):
                e.append("Frame type must be 1 (X, bolted gussets), 2 (X, welded gussets) or 3 (K frame).")
            if self.stud_dia not in STUD_DIAS:
                e.append(f"Stud diameter must be one of {', '.join(str(int(x)) for x in STUD_DIAS)} mm (IRC:22-2015 Table 7).")
        return e


STUD_DIAS = (12.0, 16.0, 20.0, 22.0, 25.0)

# name, label, unit, factor (stored = shown x factor), decimals
GROUPS: list[tuple[str, list[tuple]]] = [
    ("Partial safety factors", [
        ("gamma_m0", "γm0, steel (yield)", "", 1, 2), ("gamma_c", "γc, concrete", "", 1, 2),
        ("alpha_cc", "αcc, long-term concrete factor", "", 1, 2)]),
    ("Web panels and lateral restraint", [
        ("stiffener_spacing", "Intermediate stiffener spacing c (0 = none)", "mm", 1, 0),
        ("shear_revised_web", "Shear area on the revised web (1 = yes, 0 = full web)", "", 1, 0),
        ("L_LT", "Distance between cross frames (lateral restraints), construction stage", "mm", 1, 0),
        ("llt_12", "LLT = 1.2 x that distance (1) or the distance itself (0)", "", 1, 0),
        ("ltb_load_top", "LTB load on the top flange (1) or at the centroid (0)", "", 1, 0),
        ("yg_irc24", "yg sign, load at the centroid: IRC:24 (1) or IRC:SP:120 example (0)", "", 1, 0),
        ("mcr_gross", "Section for Mcr: effective (0) or gross steel (1)", "", 1, 0),
        ("K_LT", "Effective length factor K", "", 1, 2), ("Kw_LT", "Warping restraint factor Kw", "", 1, 2),
        ("c1", "c1 (IRC:24 Table C.1)", "", 1, 3), ("c2", "c2", "", 1, 3), ("c3", "c3", "", 1, 3)]),
    ("Serviceability", [
        ("gamma_m_ser", "γm,ser for steel stress limits", "", 1, 2),
        ("conc_stress_factor", "Concrete compressive stress limit (x fck)", "", 1, 2),
        ("shrinkage_strain", "Differential shrinkage strain", "", 1, 5),
        ("creep_factor", "Creep factor on shrinkage stress", "", 1, 2),
        ("sls_source", "SLS stresses from", "", 1, 0),
        ("sls_web", "Slender web for SLS", "", 1, 0),
        ("g_sls_dl", "Rare factor on dead load (steel + wet concrete)", "", 1, 2),
        ("g_sls_sidl", "Rare factor on SIDL", "", 1, 2), ("g_sls_wc", "Rare factor on wearing coat (surfacing)", "", 1, 2),
        ("temp_method", "Temperature difference stresses", "", 1, 0),
        ("psi_temp", "Temperature factor with full live load", "", 1, 2),
        ("psi_ll_temp", "Live load factor with full temperature", "", 1, 2),
        ("extra_deck_top", "Other added stress, top of deck (any effect not covered)", "MPa", 1, 2),
        ("extra_girder_top", "Added stress, top of girder", "MPa", 1, 2),
        ("extra_girder_bot", "Added stress, bottom of girder", "MPa", 1, 2),
        ("defl_ll", "Live load deflection, all locations (0 = from the location's table or estimate)", "mm", 1, 1),
        ("defl_total", "Total deflection, all locations (0 = from the location's table or estimate)", "mm", 1, 1),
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
    ("Splices: HSFG bolts", [
        ("bolt_d", "Bolt diameter", "mm", 1, 0), ("bolt_fub", "Bolt fub (10.9)", "MPa", 1, 0),
        ("hole_clear", "Hole clearance (hole = d + this)", "mm", 1, 1),
        ("slip_mu", "Slip factor μf", "", 1, 2), ("slip_ne", "Friction interfaces ne", "", 1, 0),
        ("slip_kh", "Hole factor Kh", "", 1, 2), ("gamma_mf_sls", "γmf for slip at service", "", 1, 2),
        ("gamma_mb", "γmb, bearing-type value", "", 1, 2), ("gamma_m1", "γm1, net section", "", 1, 2),
        ("bolt_nn", "Shear planes with threads nn", "", 1, 0), ("bolt_ns", "Shear planes without threads ns", "", 1, 0),
        ("packing_t", "Packing thickness", "mm", 1, 0), ("bolt_margin", "Extra bolts factor (design note 1.10)", "", 1, 2),
        ("splice_e", "Edge distance e (flanges)", "mm", 1, 0), ("splice_p_long", "Pitch along the span (flanges)", "mm", 1, 0),
        ("splice_web_gap", "Clear gap c, web face to inner plate", "mm", 1, 0)]),
] + [(f"Splice {n}: {part}", [(f"s{k}_{pp}_{f}", lab, u, 1, dec) for f, lab, u, dec in rows])
     for k, n in ((1, "I"), (2, "II"))
     for pp, part, rows in (("top", "top flange", (("tp", "Cover plate thickness", "mm", 0), ("wo", "Outer plate width (0 = from bolts)", "mm", 0),
                                                ("wi", "Inner plate width, 2 plates (0 = from bolts)", "mm", 0),
                                                ("nl", "Bolt rows along the span, each side", "", 0),
                                                ("nt", "Bolts across the flange (both inner plates)", "", 0), ("pt", "Pitch across", "mm", 0))),
                            ("bot", "bottom flange", (("tp", "Cover plate thickness", "mm", 0), ("wo", "Outer plate width (0 = from bolts)", "mm", 0),
                                                      ("wi", "Inner plate width, 2 plates (0 = from bolts)", "mm", 0),
                                                      ("nl", "Bolt rows along the span, each side", "", 0),
                                                      ("nt", "Bolts across the flange (both inner plates)", "", 0), ("pt", "Pitch across", "mm", 0))),
                            ("web", "web", (("tp", "Splice plate thickness (2 plates)", "mm", 0),
                                            ("nc", "Bolt columns each side", "", 0), ("nr", "Bolt rows (vertical)", "", 0),
                                            ("p", "Pitch", "mm", 0), ("e", "Edge distance", "mm", 0))))] + [
    ("End cross girder", [
        ("cg_bt", "Top flange width", "mm", 1, 0), ("cg_tt", "Top flange thickness", "mm", 1, 0),
        ("cg_D", "Overall depth", "mm", 1, 0), ("cg_tw", "Web thickness", "mm", 1, 0),
        ("cg_bb", "Bottom flange width", "mm", 1, 0), ("cg_tb", "Bottom flange thickness", "mm", 1, 0),
        ("cg_c", "Web stiffener spacing", "mm", 1, 0), ("cg_L_LT", "Effective length for LTB", "mm", 1, 0),
        ("cg_c1", "c1 (IRC:24 Table C.1, K = 1.0)", "", 1, 3), ("cg_c2", "c2", "", 1, 3), ("cg_c3", "c3", "", 1, 3),
        ("gamma_g", "γ on permanent loads (IRC:6 Table B.1)", "", 1, 2), ("gamma_q", "γ on live / construction load", "", 1, 2)]),
    ("End cross girder: forces (unfactored)", [
        ("cg_M_dl", "In service: self weight + deck, M", "kNm", 1, 0), ("cg_V_dl", "V", "kN", 1, 0),
        ("cg_M_sidl", "In service: SIDL + wearing coat, M", "kNm", 1, 0), ("cg_V_sidl", "V", "kN", 1, 0),
        ("cg_M_ll", "In service: live load, M", "kNm", 1, 0), ("cg_V_ll", "V", "kN", 1, 0),
        ("cg_Mj_dl", "Jacking: self weight + deck, M", "kNm", 1, 0), ("cg_Vj_dl", "V", "kN", 1, 0),
        ("cg_Mj_sidl", "Jacking: SIDL + wearing coat, M", "kNm", 1, 0), ("cg_Vj_sidl", "V", "kN", 1, 0),
        ("cg_Mj_cl", "Jacking: construction load, M", "kNm", 1, 0), ("cg_Vj_cl", "V", "kN", 1, 0)]),
    ("End cross girder: jacking stiffener", [
        ("cg_js_b", "Stiffener outstand", "mm", 1, 0), ("cg_js_t", "thickness", "mm", 1, 0),
        ("cg_js_pairs", "Pairs", "", 1, 0), ("cg_js_b1", "Stiff bearing length of the jack", "mm", 1, 0)]),
    ("Cross-frame bracing", [
        ("br_pz33", "Wind pressure for Vb = 33 m/s (IRC:6 Table 12)", "N/m2", 1, 1), ("br_vb", "Basic wind speed Vb", "m/s", 1, 1),
        ("br_depth", "Exposed depth of superstructure", "mm", 1, 0), ("br_G", "Gust factor G", "", 1, 2),
        ("br_Cd", "Drag coefficient CD", "", 1, 2), ("br_spacing", "Cross-frame spacing", "mm", 1, 0),
        ("br_gamma_w", "γ on wind", "", 1, 2), ("br_gamma_r", "γ on restraint force", "", 1, 2),
        ("br_centrifugal", "Centrifugal force per frame", "kN", 1, 1),
        ("br_girder_spacing", "Girder spacing", "mm", 1, 0), ("br_frame_h", "Frame depth (chord to chord)", "mm", 1, 0),
        ("br_type", "Frame type", "", 1, 0), ("br_diagonals", "Diagonals sharing the shear (X frame = 2)", "", 1, 0),
        ("br_cs_b", "Connection stiffener width (each side)", "mm", 1, 0), ("br_cs_t", "Connection stiffener thickness", "mm", 1, 0),
        ("br_gs_bolts", "Bolts, gusset to stiffener (bolted types)", "", 1, 0), ("br_gs_weld", "Weld size, gusset to stiffener (welded type)", "mm", 1, 0),
        ("br_gs_L", "Weld length each face (welded type)", "mm", 1, 0),
        ("br_angle_b", "Angle leg (equal angle, 2 back to back)", "mm", 1, 0), ("br_angle_t", "Angle thickness", "mm", 1, 0),
        ("br_fy", "Angle fy", "MPa", 1, 0), ("br_fu", "Angle fu", "MPa", 1, 0),
        ("br_gusset_t", "Gusset thickness", "mm", 1, 0), ("br_bolts", "Bolts in line at each end", "", 1, 0)]),
    ("Seismic stoppers", [
        ("st_W", "Permanent load of the span (DL + SIDL)", "kN", 1, 1), ("st_LL", "Live load, transverse (20 %)", "kN", 1, 1),
        ("st_Z", "Zone factor Z", "", 1, 2), ("st_I", "Importance factor I", "", 1, 2), ("st_Sa_g", "Sa/g", "", 1, 3),
        ("st_gamma", "γ on seismic force", "", 1, 2),
        ("st_n_long", "Longitudinal stoppers (pairs)", "", 1, 0), ("st_n_trans", "Transverse stoppers", "", 1, 0),
        ("st_l_e", "Longitudinal: load height above base", "mm", 1, 0), ("st_l_d", "depth", "mm", 1, 0),
        ("st_l_tw", "web thickness", "mm", 1, 0), ("st_l_b", "flange width", "mm", 1, 0),
        ("st_l_tf", "flange thickness", "mm", 1, 0), ("st_l_L", "base plate length", "mm", 1, 0),
        ("st_t_e", "Transverse: load height above base", "mm", 1, 0), ("st_t_d", "depth", "mm", 1, 0),
        ("st_t_tw", "web thickness", "mm", 1, 0), ("st_t_b", "flange width", "mm", 1, 0),
        ("st_t_tf", "flange thickness", "mm", 1, 0), ("st_t_L", "base plate length", "mm", 1, 0),
        ("st_weld", "Fillet weld to the girder", "mm", 1, 0)]),
]
LABEL = {n: lab for _, rows in GROUPS for n, lab, *_ in rows}
