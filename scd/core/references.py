"""Register of code references printed by the app and the report.

Every clause the app shows is taken from here, so each one is checked once against the code text.
`checked` says where the clause number was confirmed (book bank: C:\\Viraj\\PROJECTS\\Steel Composite
Designer\\Steel Bridge Book Bank). IRC:22-2015 itself is not in the book bank (only its scanned
amendments), so IRC:22 clause numbers are confirmed through IRC:SP:120-2018, which quotes them.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Ref:
    code: str
    clause: str
    title: str
    checked: str

    @property
    def text(self) -> str:
        return f"{self.code} {self.clause}"


REFS: dict[str, Ref] = {
    # IRC:22-2015 Composite construction (clause numbers as quoted in IRC:SP:120-2018)
    "composite_section": Ref("IRC:22-2015", "cl. 603.1", "Composite section for positive moment: steel + transformed slab",
                             "IRC:SP:120 C.3.1, p.15"),
    "class_composite_flange": Ref("IRC:22-2015", "cl. 603.1.3(1)", "Compression flange restrained by the slab is Class 1",
                                  "IRC:SP:120 C.3.1.3, p.17"),
    "connector_spacing": Ref("IRC:22-2015", "cl. 606.9", "Limiting spacing of shear connectors", "IRC:SP:120 C.6.9, p.32"),
    "classification": Ref("IRC:22-2015", "cl. 603.1.4, Fig. 5, Table 2", "Classification of cross-sections",
                          "IRC:SP:120 C.3.1.2-C.3.1.4, pp.16-18; worked example p.60"),
    "slender_web": Ref("IRC:22-2015", "cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017)", "Effective section of a slender web",
                       "IRC:SP:120 C.3.1.3(4), p.18"),
    "eff_width": Ref("IRC:22-2015", "cl. 603.2.1", "Effective width of slab, simply supported girder",
                     "IRC:SP:120 C.3.2.1, p.18"),
    "modular_ratio": Ref("IRC:22-2015", "cl. 604.3", "Modular ratio for short-term and long-term loading",
                         "IRC:SP:120 C.4.3, p.24"),
    # Clause coverage, modules 1-5 (v0.15.0; checked against the IRC:22-2015 text in the book bank)
    "modular_ratio_code": Ref("IRC:22-2015", "cl. 604.3", "m = Es/Ecm ≥ 7.5 (short term); Es/(Kc Ecm) ≥ 15, Kc = 0.5 (long term)",
                              "IRC:22-2015 p.23"),
    "concrete_min": Ref("IRC:22-2015", "Annex III.2", "Structural concrete of minimum grade M25", "IRC:22-2015 p.84"),
    "ecm_aggregate": Ref("IRC:22-2015", "Table III.1 note", "Ecm × 0.9 limestone, 0.7 sandstone, 1.2 basalt",
                         "IRC:22-2015 p.85 (IRC:112 Table 6.5)"),
    "construction_method": Ref("IRC:22-2015", "cl. 601.1, 604.1.1", "Propped or un-propped construction", "IRC:22-2015 pp.9, 22"),
    "eff_span_continuous": Ref("IRC:22-2015", "cl. 603.2.2, Fig. 6b", "Lo = 0.8 L1, 0.7 L2, 0.25 (L1 + L2) for continuous girders",
                               "IRC:22-2015 pp.16-17"),
    "hybrid": Ref("IRC:22-2015", "cl. 603.4, Annex I.4", "Hybrid sections: flange stress reduction factor Rh", "IRC:22-2015 pp.22, 74"),
    "partial_shear": Ref("IRC:22-2015", "Annex I.1.2", "Bending moment with partial shear interaction", "IRC:22-2015 p.71"),
    "slender_amd1": Ref("IRC:22-2015", "cl. 603.1.1 (Amendment No. 1, 2017)",
                        "Class 4: deduct the compression width beyond the semi-compact limit, design as Semi-Compact",
                        "Indian Highways Aug 2017, p.36"),
    "scope_ss": Ref("IRC:22-2015", "cl. 600.1, 603.1, Annex I.3", "Continuous girders: hogging moments, cracking and redistribution",
                    "IRC:22-2015 pp.2, 11, 72"),
    # IRC:SP:120-2018 Explanatory handbook to IRC:22
    "slender_web_amd1": Ref("IRC:22-2015", "cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017)", "Effective width of a slender web", "Indian Highways Aug 2017, p.38"),
    "web_revision": Ref("IRC:SP:120-2018", "Annexure 2", "Calculation of effective width of web",
                        "IRC:SP:120 pp.93-95"),
    # IRC:24-2010 Steel road bridges
    "class_steel": Ref("IRC:24-2010", "cl. 503.7, Table 2", "Limiting width-to-thickness ratios (steel stage)",
                       "IRC:24 p.32"),
    "fillet_weld": Ref("IRC:24-2010", "cl. 512.4.5.1.1", "Design strength of a shop fillet weld", "IRC:24 p.135"),
    # Materials
    "concrete": Ref("IRC:112-2020", "Table 6.5", "Strength and deformation characteristics of concrete",
                    "IRC:112 (device copy)"),
    "steel": Ref("IS 2062:2011", "Table 2", "Mechanical properties of structural steel", "IS 2062 p.4"),
    # Not a code clause: values worked out from the inputs
    # Design checks (Modules 4 to 10)
    "partial_factors": Ref("IRC:22-2015", "cl. 601.4, Table 1", "Partial safety factors for materials", "IRC:SP:120 p.77"),
    "vertical_shear": Ref("IRC:22-2015", "cl. 603.3.3.2", "Design against vertical shear", "IRC:SP:120 C.3.3.3.2, p.21"),
    "shear_bending": Ref("IRC:22-2015", "cl. 603.3.3.3", "Reduction of bending strength under high shear", "IRC:SP:120 C.3.3.3.3, p.22"),
    "lateral_buckling": Ref("IRC:22-2015", "cl. 603.3.3.1", "Lateral buckling in the construction stage", "IRC:SP:120 C.3.3.3.1, p.21"),
    "web_fig4a": Ref("IRC:22-2015", "cl. 603.1.3(3), Fig. 4a", "Class 3 web with Class 1/2 flanges as an effective Class 2 section", "Amendment No. 1, 2017"),
    "plastic_moment": Ref("IRC:22-2015", "Annex I.1.1, Table I.1", "Plastic moment of resistance, full shear connection",
                          "IRC:SP:120 C.I.1.1, p.47; worked example 7.2(C)"),
    "semi_compact_mp": Ref("IRC:22-2015", "Annex I.2", "Composite section with semi-compact steel section",
                           "IRC:SP:120 C.I.2, p.49"),
    "sls_stress": Ref("IRC:22-2015", "cl. 604.3.1", "Limiting stresses for serviceability", "IRC:SP:120 C.4.3.1, p.24"),
    "sls_stages": Ref("IRC:22-2015", "cl. 604.3", "Stresses worked out stage by stage with the relevant modular ratio",
                      "IRC:SP:120 C.4.3, p.24"),
    "shrinkage": Ref("IRC:SP:120-2018", "Appendix IV, section 5(B)", "Primary effect of differential shrinkage (SLS only)",
                     "IRC:SP:120 p.65"),
    "temp_gradient": Ref("IRC:6-2017", "cl. 215.3, Fig. 16b", "Temperature differences across steel and composite sections", "IRC:SP:120 Appendix sec. 5(A)"),
    "temperature": Ref("IRC:22-2015", "cl. 604.5", "Temperature effect", "IRC:SP:120 C.4.5, p.25"),
    "deflection": Ref("IRC:22-2015", "cl. 604.3.2", "Limit of deflection and camber", "IRC:SP:120 C.4.3.2, p.25"),
    "fatigue_strength": Ref("IRC:22-2015", "cl. 605.3, Table 3", "Fatigue strength and partial factors", "IRC:SP:120 C.5.3, p.27"),
    "fatigue_assess": Ref("IRC:22-2015", "cl. 605.4", "Fatigue assessment: ffd = μr ff/γmft, τfd = μr τf/γmft",
                          "IRC:SP:120 C.5.4, p.28"),
    "connector_static": Ref("IRC:22-2015", "cl. 606.3.1, Table 7", "Ultimate static strength of shear connectors", "IRC:SP:120 C.6.3.1, p.30"),
    "connector_fatigue": Ref("IRC:22-2015", "cl. 606.3.2, Table 8", "Fatigue strength of shear connectors", "IRC:SP:120 C.6.3.2, p.30"),
    "connector_uls": Ref("IRC:22-2015", "cl. 606.4.1", "Connectors for the ultimate longitudinal shear", "IRC:SP:120 C.6.4.1, p.31"),
    "connector_full": Ref("IRC:22-2015", "cl. 606.4.1.1", "Full shear connection", "IRC:SP:120 C.6.4.1.1, p.31"),
    "connector_sls": Ref("IRC:22-2015", "cl. 606.4.2", "Connectors for fatigue (serviceability)", "IRC:SP:120 C.6.4.2, p.31"),
    "transverse_shear": Ref("IRC:22-2015", "cl. 606.10", "Transverse shear check", "IRC:SP:120 C.6.10, p.33"),
    "ltb_mcr": Ref("IRC:24-2010", "Annex C, cl. C1.2, Table C.1", "Elastic critical moment", "IRC:24 p.177"),
    "ltb_strength": Ref("IRC:24-2010", "cl. 509.2.2", "Laterally unsupported beams", "IRC:24 p.86"),
    "bending_steel": Ref("IRC:24-2010", "cl. 509.2.1.2", "Design bending strength, low shear", "IRC:24 p.84"),
    "shear_steel": Ref("IRC:24-2010", "cl. 509.4", "Shear strength: plastic, post-critical, tension field", "IRC:24 p.89"),
    "int_stiffener": Ref("IRC:24-2010", "cl. 509.7.2.4", "Minimum intermediate transverse stiffeners", "IRC:24 p.103"),
    "stiff_outstand": Ref("IRC:24-2010", "cl. 509.7.1.2", "Outstand of web stiffeners", "IRC:24 p.102"),
    "stiff_buckling": Ref("IRC:24-2010", "cl. 509.7.1.5", "Buckling check on stiffeners", "IRC:24 p.102"),
    "int_stiff_buckling": Ref("IRC:24-2010", "cl. 509.7.2.5", "Buckling check on intermediate transverse stiffeners",
                              "IRC:24 p.104"),
    "bearing_stiffener": Ref("IRC:24-2010", "cl. 509.7.5", "Load carrying stiffeners: buckling and bearing", "IRC:24 pp.106-107"),
    "compression": Ref("IRC:24-2010", "cl. 507.1.2.1", "Design compressive stress fcd, buckling class c", "IRC:24 p.50"),
    "web_crippling": Ref("IRC:24-2010", "cl. 509.7.4", "Local capacity of the web, Fw", "IRC:24 p.106"),
    "weld_shear_flow": Ref("IRC:24-2010", "cl. 512.4.5", "Fillet welds: design strength", "IRC:24 p.135"),
    # Added in v0.7.0: codal alignment audit
    "low_fatigue": Ref("IRC:22-2015", "cl. 605.2", "Fatigue design: elastic stresses; low fatigue f ≤ 27/γmft",
                       "IRC:SP:120 C.5.2, p.27, eqns (1), (2)"),
    "fatigue_limits": Ref("IRC:22-2015", "cl. 605.4", "Stress limitations: range ≤ 1.5 fy (normal), 1.5 fy/√3 (shear)",
                          "IRC:SP:120 C.5.4, p.28"),
    "class_composite": Ref("IRC:22-2015", "cl. 603.1.3", "Classification of the composite section",
                           "IRC:SP:120 C.3.1.3, p.17"),
    "conc_stress": Ref("IRC:112-2020", "cl. 12.2.1", "Compressive stress in concrete: 0.48 fck rare, 0.36 fck quasi-permanent",
                       "IRC:112-2020 cl. 12.2.1, p.100"),
    "connector_detailing": Ref("IRC:22-2015", "cl. 606.6, Fig. 8", "Detailing of shear connectors",
                               "IRC:SP:120 C.6.6, pp.31-32"),
    "transverse_reinf": Ref("IRC:22-2015", "cl. 606.11", "Transverse reinforcement", "IRC:SP:120 C.6.11, p.33"),
    "web_thk_service": Ref("IRC:24-2010", "cl. 509.6.1.1", "Minimum web thickness, serviceability", "IRC:24 pp.97-98"),
    "web_thk_flange": Ref("IRC:24-2010", "cl. 509.6.1.2", "Minimum web thickness, compression flange buckling",
                          "IRC:24 p.99"),
    "stiff_spacing": Ref("IRC:24-2010", "cl. 509.7.2.2", "Spacing of intermediate stiffeners (to cl. 509.6.1)",
                         "IRC:24 p.104"),
    "end_panel": Ref("IRC:24-2010", "cl. 509.5", "End panels and anchor forces of tension fields", "IRC:24 pp.94-97"),
    "stiff_connection": Ref("IRC:24-2010", "cl. 509.7.2.6", "Connection of intermediate stiffeners to the web",
                            "IRC:24 p.105"),
    "bearing_design": Ref("IRC:24-2010", "cl. 509.7.6", "Bearing stiffeners: reaction less the local web capacity",
                          "IRC:24 p.107"),
    "torsional_stiffener": Ref("IRC:24-2010", "cl. 509.7.9", "Torsional stiffeners at supports", "IRC:24 pp.107-108"),
    "eff_length_stiff": Ref("IRC:24-2010", "cl. 509.7.1.5", "Effective length of stiffeners, 0.7 L", "IRC:24 p.103"),
    "weld_size": Ref("IRC:24-2010", "cl. 512.4.4.1", "Fillet weld leg length (minimum to IS 9595)", "IRC:24 p.132"),
    "weld_strength": Ref("IRC:24-2010", "cl. 512.4.3.2", "Fillet weld strength on the effective throat", "IRC:24 p.132"),
    "shear_area": Ref("IRC:24-2010", "cl. 509.4.1.1", "Shear area of a welded I-section, Av = d tw", "IRC:24 p.89"),
    "high_shear_steel": Ref("IRC:24-2010", "cl. 509.2.1.3, 510.2", "Bending strength under high shear (V > 0.6 Vd)",
                            "IRC:24 pp.84, 111"),
    "ltb_length": Ref("IRC:24-2010", "cl. 509.3.1", "Effective length for lateral torsional buckling", "IRC:24 pp.85-87"),
    "axial_bending": Ref("IRC:24-2010", "cl. 510.3", "Combined axial force and bending moment", "IRC:24 p.112"),
    "hogging": Ref("IRC:22-2015", "Annex I.3", "Moment of resistance under negative (hogging) moment", "IRC:SP:120 C.I.3, p.50"),
    "fatigue_load": Ref("IRC:22-2015", "cl. 605.1", "Fatigue: stress ranges from the fatigue load", "IRC:SP:120 C.5.1, p.26"),
    # Added in v0.8.0: Modules 11 to 15
    "flange_splice": Ref("IRC:24-2010", "cl. 512.5.2(b)", "Flange splices: area, 1.10 x flange force or 0.80 x weaker flange capacity",
                         "IRC:24 pp.139-140"),
    "web_splice": Ref("IRC:24-2010", "cl. 512.5.2(c)", "Web splice: shear, web moment and eccentricity of the shear",
                      "IRC:24 p.140"),
    "splice_flange_509": Ref("IRC:24-2010", "cl. 509.6.3.3", "Flange splices: load in the element plus 5 percent",
                             "IRC:24 p.100"),
    "bolt_holes": Ref("IRC:24-2010", "cl. 512.5.4(a)", "Bolt hole diameter d + 1.5 mm", "IRC:24 p.141"),
    "bolt_edge": Ref("IRC:24-2010", "cl. 512.5.4(b)", "Edge distance: min 1.5 do, max 40 + 4t (corrosive)", "IRC:24 p.142"),
    "bolt_pitch": Ref("IRC:24-2010", "cl. 512.5.4(c)", "Pitch: min 2.5 d; max 32t or 300; along the stress 12t/16t or 200",
                      "IRC:24 pp.142-143"),
    "bolt_shear": Ref("IRC:24-2010", "cl. 512.5.5.3", "Shear capacity of a bolt Vdsb = fub (nn Anb + ns Asb)/(√3 γmb)",
                      "IRC:24 p.144"),
    "bolt_bearing": Ref("IRC:24-2010", "cl. 512.5.5.4", "Bearing capacity of a bolt Vdpb = 2.5 kb d t fu/γmb", "IRC:24 p.145"),
    "bolt_area": Ref("IRC:24-2010", "cl. 512.5.5.1", "Effective areas of bolts (Anb = 353 mm2 for M24)", "IRC:24 p.144"),
    "long_joint": Ref("IRC:24-2010", "cl. 512.5.8", "Long joints βlj = 1.075 - lj/(200 d), 0.75 to 1.0", "IRC:24 p.148"),
    "large_grip": Ref("IRC:24-2010", "cl. 512.5.9", "Large grip lengths βlg = 8d/(3d + lg); packing βpk", "IRC:24 pp.148-149"),
    "hsfg": Ref("IRC:24-2010", "cl. 512.6", "HSFG bolts: slip at service, bearing capacity after slip", "IRC:24 p.149"),
    "hsfg_slip": Ref("IS 800:2007", "cl. 10.4.3, Table 20", "Slip resistance Vnsf = μf ne Kh Fo, Fo = 0.7 fub Anb",
                     "Design note (IS 800 not in book bank)"),
    "bolt_factors": Ref("IRC:24-2010", "cl. 503.4, Table 1", "Partial safety factors γmf, γmb = 1.25", "IRC:24 p.30"),
    "holes_tension": Ref("IRC:24-2010", "cl. 509.2.1.4", "Holes in the tension zone: Anf/Agf ≥ (fy/fu)(γm1/γm0)/0.9",
                         "IRC:24 pp.84-85"),
    "tension_yield": Ref("IRC:24-2010", "cl. 506.1.1", "Tension: yielding of the gross section Tdg = Ag fy/γm0", "IRC:24 p.40"),
    "tension_rupture": Ref("IRC:24-2010", "cl. 506.1.2", "Tension: rupture of the net section (plates; angles α An fu/γm1)",
                           "IRC:24 pp.40-42"),
    "restraint_force": Ref("IRC:24-2010", "cl. 509.3.4", "Lateral restraints: 2.5 % of the maximum compression flange force",
                           "IRC:24 p.87"),
    "lateral_bracing": Ref("IRC:24-2010", "cl. 508.11.4", "Lateral bracing for 2.5 % of the compression flange force",
                           "IRC:24 p.76"),
    "compression_design": Ref("IRC:24-2010", "cl. 507.1.2", "Compression members: fcd and buckling class (Table 10)",
                              "IRC:24 pp.47-49"),
    "slenderness": Ref("IRC:24-2010", "cl. 507.2", "Effective length of compression members", "IRC:24 p.50"),
    "wind_load": Ref("IRC:6-2017", "cl. 209.3", "Wind on the superstructure F = Pz A G CD", "Design note (IRC:6 not in book bank)"),
    "load_factors": Ref("IRC:6-2017", "Annex B, Table B.1", "Partial safety factors for loads (ULS)",
                        "Design note (IRC:6 not in book bank)"),
    "seismic_coeff": Ref("IRC:6-2017", "cl. 219.5.1", "Horizontal seismic coefficient Ah = (Z/2)(Sa/g) I",
                         "Design note (IRC:6 not in book bank)"),
    "seismic_restrainer": Ref("IRC:6-2017", "cl. 219.10", "Seismic restrainers (stoppers) for the superstructure",
                              "Design note (IRC:6 not in book bank)"),
    "weld_combined": Ref("IRC:24-2010", "cl. 512.4.8.1", "Fillet welds: combined normal and shear stress", "IRC:24 p.138"),
    "geometry": Ref("Geometry", "", "From the input dimensions", "-"),
}

SEP = "; "


def cite(*keys: str) -> str:
    """Reference text for one or more register keys, e.g. cite("eff_width")."""
    return SEP.join(REFS[k].text.strip() for k in keys)


_TEXTS = {r.text.strip() for r in REFS.values()}


def is_cited(clause: str) -> bool:
    return bool(clause) and all(part in _TEXTS for part in clause.split(SEP))


def used_codes(clauses: Iterable[str]) -> list[str]:
    """Codes cited, in order of first use; 'Geometry' left out."""
    out: list[str] = []
    for c in clauses:
        for part in c.split(SEP):
            ref = next((r for r in REFS.values() if r.text.strip() == part), None)
            if ref and ref.code != "Geometry" and ref.code not in out:
                out.append(ref.code)
    return out


def refs_in(clauses: Iterable[str]) -> list[Ref]:
    """Distinct register entries cited, in order of first use."""
    out: list[Ref] = []
    for c in clauses:
        for part in c.split(SEP):
            ref = next((r for r in REFS.values() if r.text.strip() == part), None)
            if ref and ref.code != "Geometry" and ref not in out:
                out.append(ref)
    return out
