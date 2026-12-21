"""Design Data input fields: labels, display units and grouping (shared by GUI and report)."""

# name, label, display unit, factor (stored = shown x factor), decimals, maximum
GROUPS: list[tuple[str, list[tuple]]] = [
    ("Geometry", [
        ("span_total", "Total span", "m", 1000, 3, 500),
        ("span_eff", "Effective span (Lo)", "m", 1000, 3, 500),
        ("n_girders", "Number of longitudinal girders", "", 1, 0, 50),
        ("spacing", "Girder spacing c/c (B)", "m", 1000, 3, 20),
        ("cantilever", "Deck slab cantilever (B0)", "m", 1000, 3, 10),
        ("deck_width", "Total deck width", "m", 1000, 3, 200),
        ("bearing_to_ej", "Bearing to expansion joint", "m", 1000, 3, 10),
        ("bearing_to_end", "Bearing to girder end", "m", 1000, 3, 10),
        ("cb_width", "Crash barrier width", "m", 1000, 3, 5),
        ("cb_height", "Crash barrier height", "m", 1000, 3, 5),
        ("cb_area", "Crash barrier cross-section area", "m²", 1e6, 4, 10),
        ("n_cb", "Number of crash barriers", "", 1, 0, 10),
    ]),
    ("Deck slab", [
        ("slab_t", "Slab thickness", "mm", 1, 1, 1000),
        ("deck_sheet_t", "Deck sheet thickness", "mm", 1, 1, 500),
        ("haunch", "Haunch in section properties (0 = slab on flange)", "mm", 1, 1, 1000),
        ("b_eff_override", "Effective width override (0 = IRC:22)", "mm", 1, 1, 20000),
        ("wc_t", "Wearing coat thickness", "mm", 1, 1, 500),
        ("wc_density", "Wearing coat unit weight", "kN/m³", 1, 2, 100),
        ("overlay", "Future overlay", "kN/m²", 1, 2, 100),
        ("m_long", "Modular ratio, permanent loads", "", 1, 2, 100),
        ("m_short", "Modular ratio, transient loads", "", 1, 2, 100),
        ("construction", "Construction method", None, None, None, None),
    ]),
    ("Concrete", [
        ("concrete_grade", "Grade (IRC:112)", None, None, None, None),
        ("aggregate", "Aggregate (Ecm factor)", None, None, None, None),
        ("Ecm", "Modulus of elasticity Ecm", "MPa", 1, 0, 1e5),
        ("density_hard", "Density, hardened", "kN/m³", 1, 2, 100),
        ("density_wet", "Density, wet", "kN/m³", 1, 2, 100),
        ("alpha", "Thermal expansion coefficient (x 1e-6)", "/°C", 1e-6, 2, 100),
    ]),
    ("Structural steel (IS 2062)", [
        ("steel_grade", "Grade", None, None, None, None),
        ("Es", "Modulus of elasticity Es", "MPa", 1, 0, 1e6),
        ("G", "Shear modulus G", "MPa", 1, 0, 1e6),
        ("nu", "Poisson's ratio", "", 1, 3, 0.5),
        ("steel_density", "Density", "kN/m³", 1, 2, 200),
        ("web_method", "Slender web", None, None, None, None),
        ("web_stress", "Slender web stresses at ULS (Amendment 1)", None, None, None, None),
        ("web_r1", "Web class, stress ratio r1 (Table 2)", None, None, None, None),
    ]),
    ("Studs, rebar and welds", [
        ("stud_fu", "Stud ultimate strength", "MPa", 1, 0, 2000),
        ("stud_fy", "Stud yield stress", "MPa", 1, 0, 2000),
        ("stud_elongation", "Stud elongation", "%", 1, 1, 100),
        ("rebar_fy", "Reinforcement fy (HYSD)", "MPa", 1, 0, 2000),
        ("weld_fu", "Weld metal ultimate strength", "MPa", 1, 0, 2000),
        ("gamma_mw", "Weld partial safety factor γmw", "", 1, 2, 5),
    ]),
]
SPEC = {row[0]: row for _, rows in GROUPS for row in rows}
