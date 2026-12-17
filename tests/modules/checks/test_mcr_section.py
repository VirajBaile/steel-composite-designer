"""Viraj 2026-12-17: Mcr on the effective section (default) or on the gross steel section, both offered."""
import pytest

from scd.modules.checks.context import build_ctx
from scd.modules.checks.uls import steel_bending
from scd.project.model import Project


def _mid(p):
    p.checks.ltb_load_top = 1                 # values below were taken with the load on the top flange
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
