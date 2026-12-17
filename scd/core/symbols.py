"""Plain descriptions of the symbols used in the design checks, in IRC:22 / IRC:24 / IRC:SP:120 notation.

Printed beside each input in the vertical (worked-example) layout of the report and the Results pages.
A symbol that is not listed is printed on its own.
"""
from __future__ import annotations

DESC: dict[str, str] = {
    # section and deck
    "A": "Cross-sectional area", "Ag": "Gross area", "An": "Net area", "Anet": "Net area at the bolt holes",
    "As": "Cross-sectional area of steel beam", "Af": "Area of top steel flange", "Agf": "Gross area of the tension flange",
    "Anf": "Net area of the tension flange", "Aef": "Effective area of the tension flange", "Ac": "Area of concrete",
    "Aq": "Area of the stiffener", "Asp": "Area of splice plates", "Ast": "Area of transverse reinforcement",
    "Ast provided": "Transverse reinforcement provided", "beff": "Effective width of concrete slab",
    "bf": "Width of top steel flange", "b": "Width", "b1": "Stiff bearing length", "bs": "Outstand of the stiffener",
    "ds": "Overall depth of concrete slab", "dc": "Distance between centroids of slab and steel beam",
    "d": "Depth of web", "D": "Overall depth", "tf": "Thickness of flange", "tw": "Thickness of web",
    "t": "Thickness", "tp": "Thickness of plate", "tq": "Thickness of stiffener", "h": "Height", "hp": "Depth of web splice plate",
    "I": "Second moment of area", "I short": "Second moment of area, short-term composite", "Iy": "Second moment of area about the minor axis",
    "Iw": "Warping constant", "It": "St Venant torsion constant", "Is": "Second moment of area of the stiffener",
    "Is provided": "Second moment of area of the stiffener provided", "Is required": "Second moment of area required",
    "Z": "Elastic section modulus", "Ze": "Elastic section modulus", "Zp": "Plastic section modulus", "Zbot": "Elastic modulus at the bottom fibre",
    "Y": "Distance of the neutral axis from the bottom", "Y short": "Neutral axis, short-term composite",
    "r": "Radius of gyration", "r min": "Least radius of gyration",
    # materials and factors
    "fy": "Yield stress of steel", "fyw": "Yield stress of web", "fyq": "Yield stress of stiffener", "fu": "Ultimate tensile stress",
    "fub": "Ultimate tensile stress of bolt", "fck": "Characteristic cube strength of concrete", "Ec": "Modulus of elasticity of concrete",
    "αcc": "Coefficient for long-term effects on concrete", "γc": "Material factor of safety for concrete",
    "γm": "Material factor of safety for structural steel", "γm0": "Partial safety factor against yielding",
    "γm1": "Partial safety factor against ultimate stress", "γmf": "Partial safety factor for slip resistance",
    "γmw": "Partial safety factor for welds", "γmft": "Partial safety factor for fatigue strength",
    "γfft": "Partial safety factor for fatigue loads", "γm,ser": "Partial safety factor at serviceability",
    "γ": "Load factor", "γw": "Load factor on wind", "γr": "Load factor on restraint force",
    "η": "Factor for effective strength of concrete", "λ": "Factor for depth of compressive stress block",
    "ε": "Yield stress ratio √(250/fy)", "εf": "Yield stress ratio of flange", "εw": "Yield stress ratio of web",
    "a": "Ratio of design strengths of steel and concrete",
    # flexure
    "xu": "Depth of plastic neutral axis from top of slab", "Mp": "Plastic moment of resistance",
    "M": "Design bending moment", "Md": "Design bending strength", "Mdv": "Design bending strength under high shear",
    "Mfd": "Plastic moment of the flanges alone", "Md,LT": "Design bending strength with lateral torsional buckling",
    "Mcr": "Elastic critical moment", "βb": "Section factor (1 for Plastic/Compact, Ze/Zp for Semi-Compact)",
    "LLT": "Effective length for lateral torsional buckling", "K": "Effective length factor", "c1": "Moment-shape coefficient C1",
    "c2": "Load-position coefficient C2", "c3": "Mono-symmetry coefficient C3", "yg": "Load level from the shear centre",
    "yj": "Mono-symmetry parameter", "βf": "Flange ratio Ifc/(Ifc + Ift)", "λLT": "Non-dimensional slenderness",
    "αLT": "Imperfection factor", "φLT": "LTB parameter", "χLT": "Bending stress reduction factor", "fbd": "Design bending compressive stress",
    # shear
    "V": "Design shear force", "Vd": "Design shear strength", "0.6 Vd": "High shear limit", "Vp/γm0": "Plastic shear strength",
    "Vcr": "Shear buckling strength", "Vcr/γm0": "Shear buckling strength", "Kv": "Shear buckling coefficient",
    "c": "Stiffener spacing", "c/d": "Panel aspect ratio", "τcr,e": "Elastic critical shear stress", "λw": "Web slenderness for shear",
    "τb": "Shear buckling stress", "τ": "Shear stress", "V/Vd": "Shear ratio", "Mfr,c": "Reduced plastic moment, compression flange",
    "Mfr,t": "Reduced plastic moment, tension flange", "φ": "Inclination of the tension field", "fv": "Tension field yield strength",
    "sc": "Anchorage length, compression flange", "st": "Anchorage length, tension flange", "wtf": "Width of the tension field",
    # SLS, fatigue
    "σc": "Compressive stress in concrete", "fb": "Bending stress in steel", "δ total": "Total deflection", "δLL": "Live load deflection",
    "L": "Span", "f": "Stress range", "ff": "Fatigue stress range", "ffn": "Fatigue strength at 5 × 10⁶ cycles",
    "τf": "Fatigue shear stress range", "τfn": "Fatigue shear strength at 5 × 10⁶ cycles", "NSC": "Number of stress cycles",
    "μr": "Thickness correction factor",
    # connectors
    "Qr": "Ultimate strength of one connector", "VL": "Longitudinal shear per unit length", "VR": "Longitudinal shear resistance",
    "Vr": "Fatigue strength of one connector", "s": "Spacing", "s provided": "Spacing provided", "dia": "Stud diameter",
    "n": "Number", "ΣQu": "Total connector strength",
    # bolts, splices
    "bolt d": "Bolt diameter", "do": "Hole diameter", "Anb": "Net tensile area of bolt", "Fo": "Minimum bolt tension (proof load)",
    "μf": "Slip factor", "ne": "Number of effective interfaces", "Kh": "Hole factor", "Vdsb": "Bearing-type shear strength of bolt",
    "Vdpb": "Bearing strength of plate", "kb": "Bearing factor", "e": "End or edge distance", "p along": "Pitch along the force",
    "p across": "Gauge across the force", "lj": "Length of joint", "lg": "Grip length", "βlj": "Long joint factor",
    "βlg": "Large grip factor", "βpk": "Packing factor", "F": "Design force", "Fd": "Design force for the splice",
    "Σr²": "Polar sum of bolt distances", "Mw total": "Moment on the web bolt group",
    # welds, stiffeners
    "fwd": "Design strength of weld", "q": "Shear stress in weld", "tt": "Effective throat", "Lw": "Effective weld length",
    "Fw": "Bearing capacity of the web", "Fx": "Reaction or concentrated load", "KL": "Effective length", "KL/r": "Slenderness ratio",
    "fcd": "Design compressive stress", "αs": "Imperfection factor",
    # bracing, stoppers
    "Pz": "Hourly mean wind pressure", "G": "Gust factor", "CD": "Drag coefficient", "H": "Height", "W": "Seismic weight",
    "Ah": "Horizontal seismic coefficient", "Sa/g": "Spectral acceleration coefficient", "θ": "Angle of the diagonal",
}


BY_MODULE: dict[str, dict[str, str]] = {
    "shear_studs": {"d": "Diameter of stud", "h": "Height of stud", "n": "Number of studs in a row", "e": "Clear edge distance",
                    "pitch": "Transverse pitch of studs", "Y": "Distance from the neutral axis to the centroid of the transformed concrete",
                    "I": "Moment of inertia of the composite section", "s": "Longitudinal spacing of studs"},
    "splice": {"d": "Bolt diameter", "n": "Number of bolts", "e": "Edge distance", "t": "Thickness of the thinner plate",
               "c": "Clear gap, web face to inner cover plate", "L": "Length of the cover plate"},
    "bracing": {"d": "Bolt diameter", "n": "Number of bolts", "L": "Length of member", "h": "Depth of the cross frame"},
    "seismic_stopper": {"d": "Clear depth of web", "e": "Lever arm of the load", "n": "Number of stoppers",
                        "Z": "Zone factor (IRC:6 Table 19)", "I": "Importance factor (IRC:6 Table 20)",
                        "Sa/g": "Spectral acceleration coefficient", "Ah": "Horizontal seismic coefficient",
                        "W": "Seismic weight of the superstructure", "LL transverse": "Live load considered in the transverse direction",
                        "Fh long": "Longitudinal seismic force", "Fh trans": "Transverse seismic force", "Fh": "Seismic force on the span", "γ": "Load factor, seismic combination",
                        "stoppers": "Number of stoppers", "D": "Overall depth of stopper", "Mdv": "Design bending strength reduced for high shear"},
    "welds": {"s": "Weld size (leg)", "I": "Moment of inertia of the section"},
    "sls": {"h": "Depth of deck slab", "T1": "Temperature difference at the top of the slab (IRC:6 Fig. 16b)",
            "h1": "Depth h1 = 0.6 h", "h2": "Depth h2", "α ×10⁶": "Coefficient of thermal expansion",
            "tsurf": "Thickness of wearing coat (surfacing)", "b": "Slab width restrained",
            "F": "Restraining force", "M": "Restraining moment about the neutral axis",
            "σdt": "Stress at top of deck slab", "σdb": "Stress at bottom of deck slab",
            "σgt": "Stress at top of steel girder", "σgb": "Stress at bottom of steel girder",
            "Msteel": "Moment, steel girder dead load", "Mwet": "Moment, wet concrete", "Msidl": "Moment, SIDL",
            "Mwc": "Moment, wearing coat", "Mll": "Moment, live load incl. impact",
            "mshort": "Modular ratio, short term", "mlong": "Modular ratio, long term",
            "γDL": "Rare factor on dead load", "γSIDL": "Rare factor on SIDL", "γWC": "Rare factor on wearing coat",
            "ψT": "Temperature factor, live load leading", "ψLL": "Live load factor, thermal leading",
            "εsh": "Differential shrinkage strain", "kc": "Creep factor", "Ac": "Area of deck slab",
            "e": "Eccentricity of slab centroid from the neutral axis", "fb": "Bending stress, worst rare combination",
            "τb": "Shear stress in the web", "σc": "Compressive stress in the deck slab",
            "δsteel": "Deflection, steel girder dead load", "δwet": "Deflection, wet concrete", "δsidl": "Deflection, SIDL",
            "δwc": "Deflection, wearing coat", "δll": "Deflection, live load incl. impact", "δtotal": "Total deflection", "δpc": "Precamber (permanent-load deflection)", "δres": "Residual deflection after precamber",
            "δLL": "Deflection under live load and impact", "Precamber": "Precamber for the permanent loads",
            "L": "Span (effective)"},
}


def describe(sym: str, module: str = "") -> str:
    return BY_MODULE.get(module, {}).get(sym) or DESC.get(sym, "")
