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
