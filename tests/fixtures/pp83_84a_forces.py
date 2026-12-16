"""Forces of PP83-PP84-A for the tests (the data lives in scd.modules.forces.pp83, the app's placeholder forces)."""
from scd.modules.forces.model import Forces
from scd.modules.forces.pp83 import (END, FATIGUE_END, FATIGUE_MID, FATIGUE_SPL1, FATIGUE_SPL2, MID, SPL1, SPL2,  # noqa: F401
                                     _loc, placeholder_forces)
from scd.project.model import Project


def project() -> Project:
    p = Project.default()
    p.design.web_method = "sp120"     # reproduces the Excel design note (IRC:SP:120 Annexure 2 web)
    p.checks.L_LT = 6000.0            # Excel LTB length
    p.checks.ltb_load_top = 0         # Excel / SP:120: load at the centroid
    p.checks.shear_revised_web = 1    # Excel: shear area on the revised web
    p.forces = Forces([_loc("End span", "End", END, FATIGUE_END), _loc("Mid span", "Mid", MID, FATIGUE_MID)])
    # Excel 7A rows 260/263: deflections taken from the Midas model (PP83-PP84 column)
    p.checks.defl_ll = 63.0
    p.checks.defl_total = 292.0
    return p


def example_project(base: Project | None = None) -> Project:
    """All four locations of the design note (sheet 5 columns END, SPLICE I, SPLICE II, MID)."""
    p = base or Project.default()
    p.forces = placeholder_forces()
    p.checks.defl_ll = 63.0
    p.checks.defl_total = 292.0
    return p
