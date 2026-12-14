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
    "slender_web": Ref("IRC:22-2015", "cl. 603.1.3(4), Fig. 4b", "Effective section of a slender web",
                       "IRC:SP:120 C.3.1.3(4), p.18"),
    "eff_width": Ref("IRC:22-2015", "cl. 603.2.1", "Effective width of slab, simply supported girder",
                     "IRC:SP:120 C.3.2.1, p.18"),
    "modular_ratio": Ref("IRC:22-2015", "cl. 604.3", "Modular ratio for short-term and long-term loading",
                         "IRC:SP:120 C.4.3, p.24"),
    # IRC:SP:120-2018 Explanatory handbook to IRC:22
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
    "plastic_moment": Ref("IRC:22-2015", "Annex I.1.1, Table I.1", "Plastic moment of resistance, full shear connection",
                          "IRC:SP:120 C.I.1.1, p.47; worked example 7.2(C)"),
    "semi_compact_mp": Ref("IRC:22-2015", "Annex I.2", "Composite section with semi-compact steel section",
                           "IRC:SP:120 C.I.2, p.49"),
    "sls_stress": Ref("IRC:22-2015", "cl. 604.3.1", "Limiting stresses for serviceability", "IRC:SP:120 C.4.3.1, p.24"),
    "sls_stages": Ref("IRC:22-2015", "cl. 604.3", "Stresses worked out stage by stage with the relevant modular ratio",
                      "IRC:SP:120 C.4.3, p.24"),
    "shrinkage": Ref("IRC:SP:120-2018", "Appendix IV, section 5(B)", "Primary effect of differential shrinkage (SLS only)",
                     "IRC:SP:120 p.65"),
    "temperature": Ref("IRC:22-2015", "cl. 604.5", "Temperature effect", "IRC:SP:120 C.4.5, p.25"),
    "deflection": Ref("IRC:22-2015", "cl. 604.3.2", "Limit of deflection and camber", "IRC:SP:120 C.4.3.2, p.25"),
    "fatigue_exempt": Ref("IRC:22-2015", "cl. 605.2", "Low fatigue: assessment not required", "IRC:SP:120 worked example 7.3, p.81"),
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
