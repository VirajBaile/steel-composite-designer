"""Excel sheet '2. Design Data', PP83-PP84 column, in app units (mm, MPa). Cell refs in comments."""
SHEET2 = {
    "clear_carriageway": 24500,          # H66
    "t_at_flange": 275,                  # Q59
    "b_eff_inner": 2250,                 # H86 (input in Excel)
    "b_eff_outer": 2625,                 # H85 (input in Excel)
    "area_inner": 495000,                # Q62
    "area_outer": 570000,                # Q75
    "t_avg_inner": 220,                  # Q63
    "t_avg_outer": 217.14285714285714,   # Q77
    "w_eq_inner_long": 150,              # H83
    "w_eq_inner_short": 300,             # H84
    "w_eq_outer_long": 175,              # H78
    "w_eq_outer_short": 350,             # H79
    "fck": 45,                           # H102
    "Ecm_table": 34000,                  # H103
    "fu": 490,                           # H116
    "fy1": 350, "fy2": 330, "fy3": 320,  # H119:J119
    "f_wd": 189.37088829419727,          # H139 (typed value; H136 shows fu = 330)
}
NOTES = {
    "b_eff_inner": "Excel: typed input. App: IRC:22 cl. 603.2.1 min(Lo/4, B).",
    "b_eff_outer": "Excel: typed input. App: IRC:22 cl. 603.2.1 min(Lo/8, B/2) + min(B0, Lo/8).",
    "f_wd": "Excel H136 shows fu = 330 but H139 = 410/(sqrt3 x 1.25). App uses weld fu 410 (known difference #6).",
}
