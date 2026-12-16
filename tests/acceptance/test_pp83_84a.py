"""Acceptance: every revised value in sheet 3A summary (rows 724-731) vs the app."""
from pathlib import Path

from scd.modules.section_properties.qa import qa_rows
from scd.modules.section_properties.runner import run_section_calcs
from scd.project.io import load
from tests.fixtures.pp83_84a_reference import STAGES, reference_mm

SBD = Path(__file__).parents[1] / "fixtures" / "pp83_84a.sbd"
# Known Excel errors (docs/known-differences.md #5): End, m=7.5 uses the mid-span depth.
KNOWN = {("End", "Composite m=7.5", k) for k in
         ("I", "ybot", "ytop_girder", "ytop_deck", "Zbot", "Ztop_girder", "Ztop_deck")}


def _rows():
    p = load(SBD)
    out = []
    for name, g in p.sections.items():
        rep = run_section_calcs(name, g, p.deck, p.m_short, p.m_long, method="sp120")
        out += qa_rows(rep, {s: reference_mm(name, s) for s in STAGES})
    return out


def test_all_summary_values_match_except_known_excel_errors():
    rows = _rows()
    assert len(rows) == 2 * (6 + 8 + 8)
    mismatched = {(r.section, r.stage, r.item) for r in rows if r.status(tol_pct=1e-4) != "MATCH"}
    assert mismatched == KNOWN
