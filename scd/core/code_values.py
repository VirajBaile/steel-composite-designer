"""Code values offered as drop-downs on numeric inputs (Viraj, 2026-12-16).

Each entry: the values the code tables give, a short label, and the clause they come
from. ``strict`` inputs only take a listed value (the code gives no others); the rest
keep an "Other (type a value)" choice (the only route for a value outside the table) so a project-specific value can still be entered.
"""

IRC22, IRC24, IS800 = "IRC:22-2015", "IRC:24-2010", "IS 800:2007"
WELDS = [(s, f"{s:g} mm") for s in (5.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0)]
DETAILS = [(float(c), f"{c}") for c in (118, 103, 92, 83, 67, 66, 59, 52, 46, 41, 37, 33, 27)]
BARS = [(float(d), f"{d} mm") for d in (10, 12, 16, 20, 25, 32)]
YES_NO = [(1.0, "Yes"), (0.0, "No")]


def _p(source, options, strict=False):
    return {"source": source, "options": options, "strict": strict}


PICKS: dict[str, dict] = {
    # ---- Design data: studs, rebar and welds
    "stud_fu": _p(f"{IRC22} Table 7", [(495.0, "495 MPa (Table 7 studs)")]),
    "stud_fy": _p(f"{IRC22} Table 7", [(385.0, "385 MPa (Table 7 studs)")]),
    "stud_elongation": _p(f"{IRC22} Table 7", [(18.0, "18 % minimum (Table 7)")]),
    "rebar_fy": _p("IS 1786 / IRC:112 cl. 6.2", [(415.0, "Fe 415"), (500.0, "Fe 500 / 500D"), (550.0, "Fe 550 / 550D"), (600.0, "Fe 600")]),
    "weld_fu": _p(f"{IS800} cl. 10.5.7 / IS 814", [(410.0, "410 MPa (E41 electrode)"), (440.0, "440 MPa"), (510.0, "510 MPa")]),
    "gamma_mw": _p(f"{IRC24} Table 1", [(1.25, "1.25 shop welds"), (1.5, "1.50 field welds")]),
    # ---- Partial safety factors
    "gamma_m0": _p(f"{IRC24} Table 1", [(1.10, "1.10 yielding and buckling")]),
    "gamma_m1": _p(f"{IRC24} Table 1", [(1.25, "1.25 ultimate stress")]),
    "gamma_mb": _p(f"{IRC24} Table 1", [(1.25, "1.25 bearing-type bolts")]),
    "gamma_mf_sls": _p(f"{IS800} Table 5 / cl. 10.4.3 (IRC:24 Table 1 gives 1.25)", [(1.10, "1.10 slip at service (IS 800)"), (1.25, "1.25 (IRC:24 Table 1, IS 800 ultimate)")]),
    "gamma_m_conn": _p(f"{IRC22} cl. 606.4.1.1", [(1.25, "1.25"), (1.10, "1.10")]),
    "gamma_c": _p("IRC:112 Table 6.3", [(1.50, "1.50 basic and seismic"), (1.20, "1.20 accidental")]),
    "alpha_cc": _p("IRC:112 cl. 6.4.2.8", [(0.67, "0.67"), (0.85, "0.85")]),
    "gamma_m_ser": _p(f"{IRC22} cl. 604.3.1 (Amd 1)", [(1.0, "1.00"), (1.10, "1.10")]),
    "conc_stress_factor": _p("IRC:112 cl. 12.2.1", [(0.48, "0.48 fck, rare"), (0.36, "0.36 fck, quasi-permanent")]),
    "gamma_g": _p("IRC:6 Table B.1", [(1.35, "1.35 permanent, adverse"), (1.0, "1.00 relieving")]),
    "gamma_q": _p("IRC:6 Table B.1", [(1.50, "1.50 live / construction"), (1.15, "1.15 accompanying")]),
    # ---- LTB and web
    "K_LT": _p(f"{IRC24} cl. 509.3.1 / Table 13", [(0.50, "0.50 full restraint to weak-axis rotation (Annex C)"), (0.70, "0.70 both flanges fully restrained"), (0.85, "0.85 compression flange partially restrained"),
                                                   (1.0, "1.00 compression flange free to rotate"), (1.2, "1.20 (509.3.1 option)")]),
    "Kw_LT": _p(f"{IRC24} Annex C", [(1.0, "1.0 no warping restraint"), (0.7, "0.7 one end fixed"), (0.5, "0.5 both ends fixed")]),
    "shear_revised_web": _p(f"{IRC24} cl. 509.4.1.1 / EN 1993-1-5 cl. 5", [(0.0, "Full web (code)"), (1.0, "Revised web (design note)")], strict=True),
    "llt_12": _p(f"{IRC24} cl. 509.3.2", [(0.0, "Cross-frame spacing (yg carries the load)"), (1.0, "1.2 × spacing")], strict=True),
    "yg_irc24": _p(f"{IRC24} Annex C", [(1.0, "IRC:24 Annex C (+ towards shear centre)"), (0.0, "IRC:SP:120 example (yt − t1/2 − α d')")], strict=True),
    "mcr_gross": _p(f"{IRC24} Annex C", [(0.0, "Effective section (cut-back flange)"), (1.0, "Gross steel section")], strict=True),
    "ltb_load_top": _p(f"{IRC24} Annex C", [(0.0, "Centroid (IRC:SP:120)"), (1.0, "Top flange (destabilising)")], strict=True),
    "sls_source": _p("IRC:22-2015 cl. 604.3", [(1.0, "Load cases of each location (M/Z per case)"), (0.0, "Rare combination rows")], strict=True),
    "sls_web": _p("IRC:22-2015 cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017)", [(0.0, "Same strip as ULS (web at yield)"), (1.0, "From the actual rare stresses (iterated)")], strict=True),
    "g_sls_wc": _p("IRC:6 Table B.4 (rare), IRC:SP:120 SLS table", [(1.2, "1.20 (surfacing)"), (1.0, "1.00")]),
    "temp_method": _p("IRC:22-2015 cl. 604.5, IRC:6 cl. 215.3 Fig. 16b", [(1.0, "Calculate from IRC:6 Fig. 16b"), (0.0, "Enter the stresses by hand (per location)")], strict=True),
    "psi_temp": _p("IRC:6 Table B.4 (rare), IRC:SP:120", [(0.6, "0.60 (live load leading)"), (1.0, "1.00 (full + full)")]),
    "psi_ll_temp": _p("IRC:6 Table B.4 (rare), IRC:SP:120", [(0.75, "0.75 (temperature leading)"), (1.0, "1.00 (full + full)")]),
    "precamber": _p(f"{IRC22} cl. 604.3.2", YES_NO, strict=True),
    # ---- Fatigue
    "detail_flange": _p(f"{IRC22} Tables 4-6 / {IRC24} Table 19", DETAILS),
    "detail_web_shear": _p(f"{IRC22} Tables 4-6 / {IRC24} Table 19", DETAILS),
    "gamma_mft": _p(f"{IRC22} Table 3", [(1.0, "1.00 good access, fail-safe"), (1.25, "1.25 good access, non-fail-safe"),
                                        (1.15, "1.15 poor access, fail-safe"), (1.35, "1.35 poor access, non-fail-safe")], strict=True),
    "gamma_fft": _p(f"{IRC24} cl. 511.4", [(1.0, "1.00"), (1.10, "1.10")]),
    # ---- Shear connectors
    "stud_dia": _p(f"{IRC22} Table 7", [(12.0, "12 mm"), (16.0, "16 mm"), (20.0, "20 mm"), (22.0, "22 mm"), (25.0, "25 mm")], strict=True),
    "stud_height": _p(f"{IRC22} Table 7", [(65.0, "65 mm (12 dia)"), (75.0, "75 mm (16, 20 dia)"), (100.0, "100 mm (20, 22, 25 dia)")]),
    "connector_dl_all_stages": _p(f"{IRC22} cl. 606.4", YES_NO, strict=True),
    "trans_bar_top": _p("IS 1786", BARS), "trans_bar_bot": _p("IS 1786", BARS),
    # ---- Welds
    "weld_top": _p(f"{IRC24} cl. 512.4 (size by plate thickness)", WELDS),
    "weld_bot": _p(f"{IRC24} cl. 512.4 (size by plate thickness)", WELDS),
    "stiff_weld": _p(f"{IRC24} cl. 512.4", WELDS),
    "br_gs_weld": _p(f"{IRC24} cl. 512.4", WELDS),
    "st_weld": _p(f"{IRC24} cl. 512.4", WELDS),
    # ---- HSFG bolts
    "bolt_d": _p("IS 3757 / IS 4000", [(16.0, "M16"), (20.0, "M20"), (22.0, "M22"), (24.0, "M24"), (27.0, "M27"), (30.0, "M30")]),
    "hole_clear": _p(f"{IRC24} cl. 512.5.4 / {IS800} Table 19", [(1.5, "1.5 mm"), (2.0, "2 mm (M16-M24)"), (3.0, "3 mm (above M24)")]),
    "slip_mu": _p(f"{IS800} Table 20", [(0.20, "0.20 clean mill scale"), (0.25, "0.25 hot-dip galvanised"), (0.33, "0.33 shot blast, red lead"),
                                       (0.35, "0.35 sand blasted"), (0.48, "0.48 shot/grit blasted"), (0.50, "0.50 sand blast + zinc spray"),
                                       (0.52, "0.52 shot blast + zinc spray")]),
    "slip_kh": _p(f"{IS800} cl. 10.4.3", [(1.0, "1.0 clearance holes"), (0.85, "0.85 oversized / short slots"), (0.7, "0.7 long slots")]),
    # ---- Bracing angles
    "br_fy": _p("IS 2062 Table 2", [(250.0, "E250 (250 MPa)"), (300.0, "E300"), (350.0, "E350"), (410.0, "E410"), (450.0, "E450")]),
    "br_fu": _p("IS 2062 Table 2", [(410.0, "E250 (410 MPa)"), (440.0, "E300"), (490.0, "E350"), (540.0, "E410"), (570.0, "E450")]),
    # ---- Seismic
    "st_Z": _p("IRC:6 Table 17 (zone factor)", [(0.10, "Zone II"), (0.16, "Zone III"), (0.24, "Zone IV"), (0.36, "Zone V")], strict=True),
    "st_I": _p("IRC:6 Table 19 (importance)", [(1.0, "1.0 normal bridges"), (1.2, "1.2 important bridges"), (1.5, "1.5")]),
}


def picks_for_ui() -> dict:
    """PICKS as plain JSON (lists, not tuples)."""
    return {k: {"source": p["source"], "strict": p["strict"], "options": [[v, lab] for v, lab in p["options"]]}
            for k, p in PICKS.items()}


# IRC:24-2010 Annex C, Table C.1: constants c1, c2, c3 for Mcr (Viraj v0.18: drop-down plus typed values).
# (label, K, c1, c2, c3). End-moment cases have no transverse load, so c2 (---) is taken as 0.
C123_SOURCE = "IRC:24-2010 Annex C, Table C.1"
_PSI = [("+1", (1.000, 1.000), (1.000, 1.113), (1.000, 1.144)), ("+3/4", (1.141, 0.998), (1.270, 1.565), (1.305, 2.283)),
        ("+1/2", (1.323, 0.992), (1.473, 1.556), (1.514, 2.271)), ("+1/4", (1.563, 0.977), (1.739, 1.531), (1.788, 2.235)),
        ("0", (1.879, 0.939), (2.092, 1.473), (2.150, 2.150)), ("-1/4", (2.281, 0.855), (2.538, 1.340), (2.609, 1.957)),
        ("-1/2", (2.704, 0.676), (3.009, 1.059), (3.093, 1.546)), ("-3/4", (2.927, 0.366), (3.009, 0.575), (3.093, 0.837)),
        ("-1", (2.752, 0.000), (3.063, 0.000), (3.149, 0.000))]
C123 = [(f"Simply supported, UDL (K = {k})", k, c1, c2, c3) for k, c1, c2, c3 in ((1.0, 1.132, 0.459, 0.525), (0.5, 0.972, 0.304, 0.980))] + \
       [(f"Fixed ends, UDL (K = {k})", k, c1, c2, c3) for k, c1, c2, c3 in ((1.0, 1.285, 1.562, 0.753), (0.5, 0.712, 0.652, 1.070))] + \
       [(f"Simply supported, central point load (K = {k})", k, c1, c2, c3) for k, c1, c2, c3 in ((1.0, 1.365, 0.553, 1.780), (0.5, 1.070, 0.432, 3.050))] + \
       [(f"Fixed ends, central point load (K = {k})", k, c1, c2, c3) for k, c1, c2, c3 in ((1.0, 1.565, 1.257, 2.640), (0.5, 0.938, 0.715, 4.800))] + \
       [(f"Simply supported, two point loads at L/4 (K = {k})", k, c1, c2, c3) for k, c1, c2, c3 in ((1.0, 1.046, 0.430, 1.120), (0.5, 1.010, 0.410, 1.390))] + \
       [(f"End moments, ψ = {psi} (K = {k})", k, c1, 0.0, c3) for psi, *rows in _PSI for k, (c1, c3) in zip((1.0, 0.7, 0.5), rows)]
