"""Viraj 2026-12-17: Mcr on the effective section (default) or on the gross steel section, both offered."""
import pytest

from scd.modules.checks.context import build_ctx
from scd.modules.checks.uls import steel_bending
from scd.project.model import Project


def _mid(p):
    p.checks.ltb_load_top = 1                 # values below were taken with the load on the top flange
    p.checks.L_LT, p.checks.llt_12 = 5104.0, 1   # and LLT = 1.2 x 5 104
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    return build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)


def test_default_is_effective_and_unchanged():
    p = Project.default()
    assert p.checks.mcr_gross == 0
    assert steel_bending(_mid(p))["Mcr"] / 1e6 == pytest.approx(43078.7, abs=0.5)


def test_gross_section_mcr_ignores_flange_cut_back():
    p = Project.default()
    for g in p.sections.values():
        g.grade = "E450"
    eff = steel_bending(_mid(p))["Mcr"]
    p.checks.mcr_gross = 1
    gross = steel_bending(_mid(p))["Mcr"]
    assert gross > eff * 1.2
    for g in p.sections.values():
        g.grade = "E350"
    gross350 = steel_bending(_mid(p))["Mcr"]
    assert gross == pytest.approx(gross350, rel=1e-9)      # elastic: independent of fy on the gross section


def _indore(p):
    from scd.modules.section_properties.geometry import Plate
    p.design.steel_grade = "E450"
    for n, g in p.sections.items():
        g.grade = "E450"
        g.top, g.bottom, g.web_d, g.web_t = [Plate(400, 25)], [Plate(600 if n == "Mid" else 400, 25)], 1950, 20
    c = p.checks
    c.L_LT, c.c1, c.c2, c.c3 = 6000, 1.132, 0.459, 0.525
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    return build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)


def test_yg_irc24_sign_is_default_for_load_at_centroid():
    """Viraj 2026-12-17: IRC:24 Annex C, yg positive when the load acts towards the shear centre (default);
    the IRC:SP:120 worked-example sign (yt - t1/2 - a d') stays as an option."""
    p = Project.default()
    assert p.checks.yg_irc24 == 1 and p.checks.ltb_load_top == 0
    b = steel_bending(_indore(p))
    assert b["ltb"]["yg"] == pytest.approx(412, abs=2)
    assert b["Mcr"] / 1e6 == pytest.approx(18002, rel=0.002) and b["Md_LT"] / 1e6 == pytest.approx(7527, rel=0.002)
    p.checks.yg_irc24 = 0
    b = steel_bending(_indore(p))
    assert b["ltb"]["yg"] == pytest.approx(-412, abs=2) and b["Md_LT"] / 1e6 == pytest.approx(8751, rel=0.002)


def test_llt_is_bare_bay_by_default_with_optional_1_2():
    """Viraj 2026-12-17: yg already carries the load height, so LLT = cross-frame bay by default; x1.2 is an option."""
    p = Project.default()
    assert p.checks.L_LT == pytest.approx(5104) and p.checks.llt_12 == 0
    _indore(p)
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    mk = lambda: build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)
    p.checks.L_LT = 5000
    b = steel_bending(mk())
    assert b["Md_LT"] / 1e6 == pytest.approx(8579, rel=0.003)
    p.checks.llt_12 = 1                                   # 1.2 x 5 000 = 6 000
    b = steel_bending(mk())
    assert b["Md_LT"] / 1e6 == pytest.approx(7527, rel=0.002)
