"""Basis of design as a flow chart: the order in which the girder is designed, lane by lane.

Each box opens its check page in the app; each clause chip opens the clause in the side window. The clauses of a box
are the ones its module cites plus the clauses of the basis items of its topic (scd.modules.checks.basis)."""
from __future__ import annotations

from functools import lru_cache

from scd.modules.checks.basis import BASIS

# (lane title, [(key, module, title, page, topics, extra clauses, one line on what is checked)])
LANES = (
    ("1 · Inputs", (
        ("design_data", "design_data", "Design data", "dd:geometry", ("General",),
         ("IRC:22-2015 cl. 601.4, Table 1", "IRC:22-2015 cl. 603.2.1", "IS 2062:2011 Table 2"),
         "Materials, partial factors, deck and girder layout"),
        ("section_properties", "section_properties", "Section properties and classification", "sec", ("Section",),
         ("IRC:22-2015 cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017)", "IRC:22-2015 cl. 603.1.4, Fig. 5, Table 2", "IRC:22-2015 cl. 604.3"),
         "Effective width, modular ratios, class, revised web"),
        ("forces", "forces", "Design forces", "forces", ("Forces",),
         ("IRC:6-2017 Table B.3", "IRC:22-2015 cl. 603.1"),
         "Combinations per location, construction stage, permanent loads by stage"),
    )),
    ("2 · Construction stage: bare steel girder", (
        ("uls_flexure_construction", "uls_flexure", "Flexure and lateral-torsional buckling", "chk:uls_flexure", (),
         ("IRC:22-2015 cl. 603.3.3.1", "IRC:24-2010 cl. 509.2.1.2", "IRC:24-2010 cl. 509.2.2",
          "IRC:24-2010 Annex C, Table C.1", "IRC:24-2010 cl. 509.3.1"),
         "Steel girder alone carries wet concrete; top flange unrestrained between cross frames"),
        ("uls_shear_construction", "uls_shear", "Shear on the steel girder", "chk:uls_shear", (),
         ("IRC:22-2015 cl. 603.3.3.2", "IRC:24-2010 cl. 509.4"),
         "Vd of the web against the construction shear"),
    )),
    ("3 · Service stage: ultimate limit state", (
        ("uls_flexure", "uls_flexure", "Composite flexure", "chk:uls_flexure", ("ULS flexure",),
         ("IRC:22-2015 Annex I.1.1, Table I.1", "IRC:22-2015 cl. 603.4, Annex I.4"),
         "Plastic moment of the composite section, NA case of Table I.1"),
        ("uls_shear", "uls_shear", "Vertical shear", "chk:uls_shear", ("ULS shear",),
         ("IRC:22-2015 cl. 603.3.3.2", "IRC:24-2010 cl. 509.4.1.1", "IRC:24-2010 cl. 509.4.2.2"),
         "Plastic shear and shear buckling of the web"),
        ("shear_studs", "shear_studs", "Shear connectors", "chk:shear_studs", ("Shear connectors",), (),
         "Stud strength, spacing, longitudinal and transverse shear"),
        ("fatigue", "fatigue", "Fatigue", "chk:fatigue", ("Fatigue",), (), "Stress ranges against the detail categories"),
    )),
    ("4 · Serviceability", (
        ("sls", "sls", "Stresses and deflection", "chk:sls", ("SLS",), ("IRC:6-2017 cl. 215.3, Fig. 16b",),
         "Stage-wise stresses incl. shrinkage and temperature; deflection and camber"),
    )),
    ("5 · Girder details", (
        ("stiffeners", "stiffeners", "Web stiffeners", "chk:stiffeners", ("Stiffeners",), (), "Intermediate, bearing and jacking stiffeners"),
        ("welds", "welds", "Web-flange welds", "chk:welds", ("Welds",), (), "Shear flow on the fillet welds"),
        ("splice", "splice", "Splices", "chk:splice", ("Splices",), (), "HSFG bolts, cover plates, slip and bearing"),
        ("tension_flange", "tension_flange", "Tension flange at splice", "chk:tension_flange", ("Tension flange",), (),
         "Net section of the flange at the bolt holes"),
    )),
    ("6 · Bridge components", (
        ("cross_girder", "cross_girder", "End cross girder", "chk:cross_girder", ("End cross girder",), (), "Service and jacking"),
        ("bracing", "bracing", "Cross frame bracing", "chk:bracing", ("Bracing",), (), "Restraint force, members, wind"),
        ("seismic_stopper", "seismic_stopper", "Seismic stoppers", "chk:seismic_stopper", ("Seismic stoppers",), (),
         "Steel plate arrestors, longitudinal and transverse"),
    )),
)


@lru_cache(maxsize=1)
def _flow() -> tuple:
    from scd.knowledge.codes import chips
    from scd.modules import checks
    from scd.modules.design_data import MODULE as DD
    from scd.modules.forces import MODULE as FO
    from scd.modules.section_properties import MODULE as SP
    codes = {m.key: m.codes for m in (DD, SP, FO) + tuple(checks.MODULES)}
    lanes = []
    for title, steps in LANES:
        out = []
        for key, mod, name, page, topics, extra, what in steps:
            cl = list(extra) + ([] if key.endswith("_construction") else list(codes.get(mod, ()))) \
                + [b.clause for b in BASIS if b.topic in topics]
            seen, cites = set(), []
            for c in cl:
                for ch in chips(c):
                    if ch["id"] not in seen:
                        seen.add(ch["id"])
                        cites.append(ch)
            out.append({"key": key, "module": mod, "title": name, "page": page, "what": what, "cites": cites[:9],
                        "topics": list(topics)})
        lanes.append({"title": title, "steps": out})
    return tuple(lanes)


def design_flow() -> list[dict]:
    import copy
    return copy.deepcopy(list(_flow()))
