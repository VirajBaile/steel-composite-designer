"""Plain-language help for each check input: what it is, where the code gives it, and its usual value.

Shown under each input in the app so the user does not have to open the code to find out what a parameter means.
Values quoted are from IRC:22-2015, IRC:24-2010, IRC:6-2017 and IS 800:2007 as noted; "typical" marks
design-office practice rather than a code value.
"""
from __future__ import annotations

HELP: dict[str, str] = {
    # partial factors
    "gamma_m0": "Partial safety factor for yielding of steel. IRC:22-2015 Table 1 / IRC:24 Table 1 (cl. 503.4): 1.10.",
    "gamma_c": "Partial safety factor for concrete. IRC:22-2015 Table 1: 1.50 (basic and seismic combinations).",
    "alpha_cc": "Factor for long-term effects on concrete strength. IRC:22-2015 Annex I: 0.67.",
    # web panels and LTB
    "stiffener_spacing": "Distance c between intermediate transverse web stiffeners; 0 if the web has none. Enters the shear "
                         "buckling coefficient Kv (IRC:24 cl. 509.4.2.2). Typical: 1.0 to 1.5 times the web depth.",
    "shear_revised_web": "0 = full web depth d (default): IRC:24 cl. 509.4.1, the IRC:SP:120 worked example and EN 1993-1-5 "
                         "cl. 5 (via EN 1994-2 cl. 6.2.2.3) all take the whole web for shear and shear buckling; the effective (revised) web of cl. 603.1.3(4) / "
                         "EN 1993-1-5 cl. 4 is for direct (bending) stresses only. 1 = revised web, as the Excel design note; with "
                         "the Amendment 1 web this gives a stockier web and so a higher, unconservative Vd.",
    "L_LT": "Distance between the cross frames that restrain the compression flange during construction (bare steel), "
            "IRC:24 cl. 509.3.1. 'Use the layout values' sets the largest cross-frame bay.",
    "llt_12": "IRC:24 cl. 509.3.2 takes LLT = 1.2 × the restraint spacing for a destabilising load. 0 = the spacing itself (default): "
              "the load height is already in Mcr through yg (IRC:24 Annex C), so the 1.2 would count it twice. 1 = 1.2 × the spacing.",
    "yg_irc24": "Sign of yg when the wet concrete load is at the centroid. 1 = IRC:24 Annex C, cl. C1.2: yg is positive when the "
                "load acts towards the shear centre (a centroid above the shear centre is destabilising), the default. 0 = the "
                "IRC:SP:120 worked example, yg = yt − t1/2 − α d', which is negative for a larger bottom flange and so raises Mcr.",
    "mcr_gross": "Section used for the elastic critical moment Mcr (IRC:24 Annex C, cl. C1.2): 0 = the effective steel section, "
                 "with a slender top flange cut back to 13.6 ε tf (IRC:22 Amendment 1 cl. 603.1.1), the default; 1 = the gross "
                 "steel section (full plates), as IS 800 Annex E and EN 1993-1-1 take Mcr. Slenderness then acts only through βb.",
    "ltb_load_top": "Where the wet concrete load acts for lateral-torsional buckling: 0 = at the centroid, as the IRC:SP:120 "
                    "worked example and the vetted Excel notes (the default); 1 = on the top flange, yg = distance from the "
                    "load point to the shear centre (IRC:24 Annex C; destabilising, more conservative).",
    "K_LT": "Effective length factor K in Mcr (IRC:24 Annex C, cl. C1.2): 1.0 when the ends are free to rotate about the weak "
            "axis (usual), 0.7 one end fixed, 0.5 both ends fixed against weak-axis rotation.",
    "Kw_LT": "Warping restraint factor Kw (IRC:24 Annex C, cl. C1.2): take 1.0 unless special warping restraint is provided "
             "at the lateral supports.",
    "c1": "Moment-gradient factor c1 (IRC:24 Table C.1). Uniform load, K = 1.0: 1.132; K = 0.5: 0.972. Central point load, "
          "K = 1.0: 1.365. Uniform moment: 1.0.",
    "c2": "Load-height factor c2 (IRC:24 Table C.1). Uniform load, K = 1.0: 0.459; K = 0.5: 0.304. Central point load, "
          "K = 1.0: 0.553.",
    "c3": "Mono-symmetry factor c3 (IRC:24 Table C.1). Uniform load, K = 1.0: 0.525; K = 0.5: 0.980. Central point load, "
          "K = 1.0: 1.780. Uniform moment: 1.0. Pick the loading case from the list or type your own values.",
    # serviceability
    "gamma_m_ser": "Partial factor on steel for the SLS stress limit fy/γm (IRC:22-2015 Table 1, serviceability): 1.00.",
    "conc_stress_factor": "Limit on concrete compressive stress at SLS as a fraction of fck: 0.48 fck under the rare "
                          "combination (IRC:112 cl. 12.2.1, as used by IRC:22).",
    "shrinkage_strain": "Differential shrinkage strain of the deck against the girder (IRC:22-2015 cl. 603.2 / IRC:112). "
                        "Typical 0.0002, as the design note.",
    "creep_factor": "Reduction of shrinkage stresses for creep. 0.5 is the usual allowance (long-term modular ratio); "
                    "set 1.0 to ignore creep.",
    "sls_source": "Load cases: the unfactored load cases of each location (Forces page) give the stresses as M/Z on "
                  "the section of each stage (steel, long term, short term), and the rare combinations are built here "
                  "(LL leading and thermal leading). Rare rows: the older way, the total rare moment split with the "
                  "permanent loads by stage.",
    "sls_web": "Same as ULS: the SLS stresses use the effective web of the ULS checks (web at yield). Actual: the strip "
               "is found again with IRC:22 Amendment 1 Fig. 4b from the actual web stresses of the rare combination "
               "(stage moments on the gross section, then iterated on the effective section).",
    "g_sls_dl": "Rare combination factor on steel girder and wet concrete (IRC:6 Table B.4): 1.0.",
    "g_sls_sidl": "Rare combination factor on SIDL (crash barrier, railing) (IRC:6 Table B.4): 1.0.",
    "g_sls_wc": "Rare combination factor on surfacing (IRC:6 Table B.4, IRC:SP:120 SLS table): 1.2.",
    "temp_method": "Calculate: the IRC:6 cl. 215.3 Fig. 16b temperature differences (rise and fall, T1 interpolated for "
                   "the slab depth and the wearing coat thickness) are worked out as in IRC:SP:120 sec. 5(A) "
                   "(IRC:22-2015 cl. 604.5). By hand: type the rise and fall stresses of each location on the SLS page "
                   "(or the Forces page); they enter the same combinations.",
    "psi_temp": "Rare combination with live load leading: full live load + this factor x temperature difference "
                "(IRC:6 Table B.4; IRC:SP:120 uses 0.6). Used when the temperature is calculated.",
    "psi_ll_temp": "Rare combination with temperature leading: full temperature difference + this factor x the "
                   "short-term (live load) share of the Rare row (IRC:6 Table B.4; IRC:SP:120 uses 0.75). The worse "
                   "of the two is taken at each level.",
    "extra_deck_top": "Any stress to add at the top of the deck from effects not in the force table (temperature "
                      "difference when entered by hand, or other effects), compression positive, MPa. Added in both "
                      "modes.",
    "extra_girder_top": "Added stress at the top of the steel girder from effects not in the force table, compression positive, MPa.",
    "extra_girder_bot": "Added stress at the bottom of the steel girder from effects not in the force table, compression positive, MPa.",
    "defl_ll": "Live-load (with impact) deflection from your analysis model; 0 lets the app estimate it. Limit "
               "span/800 (IRC:22-2015 cl. 604.3.2).",
    "defl_total": "Total deflection (DL + SIDL + LL + impact) from your analysis; 0 lets the app estimate it. Limit "
                  "span/600 (IRC:22-2015 cl. 604.3.2); camber per IRC:24 cl. 504.6 may offset permanent loads.",
    "precamber": "1 if the girder is precambered for permanent loads (then only live-load deflection is checked).",
    # fatigue
    "n_cycles": "Design number of stress cycles NSC over the fatigue life (IRC:22-2015 cl. 605). Strengths are "
                "scaled from 5 × 10⁶ cycles by Eq. 5.1 / 5.2.",
    "detail_flange": "Detail category (MPa) of the flange detail checked, IRC:22-2015 Tables 4 to 6 / IRC:24 fatigue "
                     "detail tables; 92 as the design note for continuous longitudinal welds.",
    "detail_web_shear": "Detail category for the shear stress range in the web (IRC:22-2015 Tables 4 to 6).",
    "gamma_mft": "Partial factor on fatigue strength (IRC:22-2015 Table 3): good access 1.00 fail-safe / 1.25 "
                 "non-fail-safe; poor access 1.15 / 1.35.",
    "gamma_fft": "Partial factor on fatigue loads (IRC:22-2015 cl. 605.1): 1.00.",
    # studs
    "stud_dia": "Headed stud diameter: 12, 16, 20, 22 or 25 mm (IRC:22-2015 Table 7).",
    "stud_height": "Overall stud height. Table 7 needs at least 100 mm for 20–25 mm studs (75 mm for 16 and for the "
                   "short 20 mm row); taller studs take the 100 mm value (note 5). Must reach 40 mm above the bottom "
                   "transverse bars (cl. 606.6).",
    "studs_per_row": "Number of studs across the flange in each row (n in SL = n Qu / VL).",
    "stud_pitch_trans": "Centre-to-centre spacing of studs across the flange. Clear edge distance to the flange edge "
                        "at least 25 mm (IRC:22-2015 cl. 606.9).",
    "stud_spacing_end": "Longitudinal pitch of stud rows in the end / Splice I zone. Max 600 mm, 3 × slab depth, 4 × stud "
                        "height (IRC:22-2015 cl. 606.6).",
    "stud_spacing_mid": "Longitudinal pitch of stud rows in the Splice II / mid-span zone (same limits).",
    "gamma_m_conn": "γm in H1 = As fy / γm, the force for full shear connection (IRC:22-2015 cl. 606.4.1 / SP:120 "
                    "C.6.4.1.1). The design note uses 1.25.",
    "connector_dl_all_stages": "1 = include the steel-stage (bare girder) shear in VL; 0 = only the shear acting on the "
                               "composite section, as IRC:22 strictly requires.",
    "trans_bar_top": "Diameter of the top transverse slab bars crossing the shear planes (cl. 606.10, Fig. 11).",
    "trans_spacing_top": "Spacing of the top transverse bars.",
    "trans_bar_bot": "Diameter of the bottom transverse slab bars. Only these count for the minimum transverse steel "
                     "(cl. 606.10).",
    "trans_spacing_bot": "Spacing of the bottom transverse bars.",
    # stiffeners
    "int_stiff_b": "Outstand of each intermediate stiffener plate from the web face. Limit 14 tq ε for a stiffener in "
                   "compression (IRC:24 cl. 509.7.2).",
    "int_stiff_t": "Thickness of the intermediate stiffener plate.",
    "stiff_weld": "Fillet weld size, intermediate stiffener to web (IRC:24 cl. 509.7.2.6 force tw²/(5 bs)).",
    "brg_stiff_b": "Outstand of each bearing stiffener plate from the web face (IRC:24 cl. 509.7.4).",
    "brg_stiff_t": "Thickness of the bearing stiffener plate.",
    "brg_stiff_pairs": "Number of pairs of bearing stiffeners over the bearing.",
    "bearing_length": "Stiff bearing length b1 over which the reaction is applied (bearing plate length).",
    "support_reaction": "ULS reaction at the bearing; 0 takes the largest ULS shear at the end location.",
    # welds
    "weld_top": "Fillet weld leg size, web to top flange (both sides). Minimum by thicker plate, IRC:24 cl. 512.4.4.",
    "weld_bot": "Fillet weld leg size, web to bottom flange (both sides).",
    # bolts
    "bolt_d": "HSFG bolt nominal diameter: M20, M24 or M30 are usual (IS 3757).",
    "bolt_fub": "Bolt grade: 8.8 (fub 800 MPa) or 10.9 (fub 1000 MPa), IS 3757 / IS 4000.",
    "hole_clear": "Hole diameter minus bolt diameter: 1.5 mm for M20–M24 clearance holes as the design note; IS 800 "
                  "Table 19 gives 2 mm (M20–M24) and 3 mm (M30).",
    "slip_mu": "Slip factor μf of the faying surfaces (IS 800 Table 20): 0.33 for clean mill scale, 0.48–0.52 for "
               "blasted surfaces; 0.35 as the design note.",
    "slip_ne": "Number of friction interfaces (2 for a double-cover splice).",
    "slip_kh": "Hole factor Kh: 1.0 for clearance holes, 0.85 oversized / short slotted (IS 800 cl. 10.4.3).",
    "gamma_mf_sls": "Partial factor for slip resistance at service: 1.10 (IS 800 Table 5); 1.25 at ultimate.",
    "gamma_mb": "Partial factor for bolts in bearing type: 1.25 (IRC:24 Table 1, cl. 503.4 / IS 800 Table 5).",
    "gamma_m1": "Partial factor for ultimate (rupture) strength of the net section: 1.25.",
    "bolt_nn": "Shear planes passing through the threads.",
    "bolt_ns": "Shear planes passing through the shank.",
    "packing_t": "Packing plate thickness under the cover plates; packing over 6 mm reduces bolt shear strength "
                 "(IS 800 cl. 10.3.3.3).",
    "bolt_margin": "Extra bolts over the calculated number, as the design note's factor 1.10.",
    "splice_e": "Edge distance from bolt centre to plate edge: at least 1.5 × hole diameter (IRC:24 cl. 512.5.4(b)).",
    "splice_p_long": "Pitch of bolts along the span: at least 2.5 d (IRC:24 cl. 512.5.4(c)).",
    # end cross girder
    "cg_c1": "c1 of the end cross girder (IRC:24 Table C.1, K = 1.0). Pick its loading from the list or type a value.",
    "cg_c2": "c2 of the end cross girder (IRC:24 Table C.1, K = 1.0).",
    "cg_c3": "c3 of the end cross girder (IRC:24 Table C.1, K = 1.0).",
    "cg_L_LT": "Unbraced length of the end cross girder's compression flange (IRC:24 cl. 509.3).",
    "gamma_g": "Load factor on permanent loads, basic combination: 1.35 (IRC:6 Table B.1).",
    "gamma_q": "Load factor on live / construction load: 1.50 (IRC:6 Table B.1).",
    "cg_js_b1": "Stiff bearing length under the jack.",
    # bracing
    "br_pz33": "Hourly mean wind pressure for Vb = 33 m/s at the deck height (IRC:6 Table 12).",
    "br_vb": "Basic wind speed at the site (IRC:6 Fig. 13 map).",
    "br_depth": "Exposed depth of the superstructure facing the wind (girder + deck + crash barrier).",
    "br_G": "Gust factor: 2.0 for spans up to 150 m (IRC:6 cl. 209.3.3).",
    "br_Cd": "Drag coefficient CD for the deck (IRC:6 cl. 209.3.3, by b/d of the superstructure).",
    "br_spacing": "Spacing of intermediate cross frames along the span.",
    "br_gamma_w": "Load factor on wind: 1.50 (IRC:6 Table B.1).",
    "br_gamma_r": "Load factor on the flange restraint force (2.5 % of flange force, IRC:24 cl. 509.3.4).",
    "br_centrifugal": "Centrifugal force per frame for curved decks (0 for straight).",
    "br_girder_spacing": "Centre-to-centre spacing of the girders the frame connects.",
    "br_frame_h": "Depth of the cross frame between the top and bottom chords.",
    "br_diagonals": "Number of diagonals sharing the horizontal force: 2 for an X frame, 1 for a single diagonal.",
    "br_angle_b": "Leg size of the equal angle used for the members (ISA).",
    "br_angle_t": "Angle thickness.",
    "br_fy": "Yield stress of the angle steel (IS 2062 E250: 250 MPa).",
    "br_fu": "Ultimate stress of the angle steel (IS 2062 E250: 410 MPa).",
    "br_gusset_t": "Gusset plate thickness.",
    "br_bolts": "Number of bolts in line at each end of the member.",
    # seismic stoppers
    "st_W": "Permanent load of the span (DL + SIDL) taken by the stoppers, kN.",
    "st_LL": "Live load considered in the transverse direction: 20 % of live load (IRC:6 cl. 219.5.2).",
    "st_Z": "Zone factor Z (IRC:6 Table 19): II 0.10, III 0.16, IV 0.24, V 0.36.",
    "st_I": "Importance factor I (IRC:6 Table 20): 1.2 normal bridges, 1.5 important bridges.",
    "st_Sa_g": "Spectral acceleration coefficient Sa/g (IRC:6 cl. 219.5.1, Fig. 15); 2.5 is the plateau value.",
    "st_gamma": "Load factor on the seismic force: 1.5 (IRC:6 Table B.1, seismic combination).",
    "st_n_long": "Number of longitudinal stoppers sharing the force.",
    "st_n_trans": "Number of transverse stoppers sharing the force.",
    "st_l_e": "Height above the base at which the seismic force acts on the longitudinal stopper (lever arm e).",
    "st_l_L": "Length of the stopper base along the girder (weld length 2b + 2L).",
    "st_t_e": "Height above the base at which the seismic force acts on the transverse stopper (lever arm e).",
    "st_t_L": "Length of the transverse stopper base.",
    "st_weld": "Fillet weld size, stopper base to the girder flange.",
}

_SPLICE = {"tp": "Cover / splice plate thickness.",
           "wo": "Outer cover plate width. Leave 0 to take it from the bolts: wo = 2 wi + tw + 2c. Type a width only to override.",
           "wi": "Width of each of the two inner plates, one each side of the web. Leave 0 to take it from the bolts: wi = (nt/2 - 1) pt + 2e.",
           "nl": "Rows of bolts along the span on each side of the joint.",
           "nt": "Bolts across the flange in each row, both inner plates together (even number: half on each side of the web).",
           "pt": "Pitch of bolts across the flange (gauge); at least 2.5 d (IRC:24 cl. 512.5.4(c)).",
           "nc": "Columns of bolts on each side of the joint in the web splice.",
           "nr": "Rows of bolts down the web splice.",
           "p": "Bolt pitch in the web splice; at least 2.5 d, at most 16 t or 200 mm (IRC:24 cl. 512.5.4(c)).",
           "e": "Edge distance in the web splice plates; at least 1.5 × hole diameter."}
for _k in (1, 2):
    for _part in ("top", "bot", "web"):
        for _f, _t in _SPLICE.items():
            HELP.setdefault(f"s{_k}_{_part}_{_f}", _t)


HELP.setdefault("br_type", "1 = X frame with gussets bolted to the connection stiffener (default), 2 = X frame with gussets "
                "welded to it, 3 = K (V) frame, diagonals meeting at the bottom chord mid-point. Varies by project.")
HELP.setdefault("br_cs_b", "Outstand of the full-depth connection stiffener at each cross frame, each side of the web; "
                "it is welded to the web and both flanges (IRC:24 cl. 509.7.2).")
HELP.setdefault("br_gs_bolts", "Bolts joining each gusset to the connection stiffener (lap joint, one shear plane). Used for frame types 1 and 3.")
HELP.setdefault("br_gs_weld", "Fillet weld size joining each gusset to the connection stiffener, one weld each face. Used for frame type 2.")
HELP.setdefault("br_gs_L", "Length of each fillet weld along the gusset (frame type 2).")
HELP.setdefault("br_cs_t", "Thickness of the connection stiffener at the cross frame.")
HELP.setdefault("splice_web_gap", "Clear gap from the web face to the edge of each inner flange plate, for the web-flange weld "
                "and fit-up. 10 mm with a 20 mm web reproduces the design note widths (600 and 710 mm).")


def help_for(name: str) -> str:
    return HELP.get(name, "")
