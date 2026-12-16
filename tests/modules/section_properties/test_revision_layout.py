"""Excel-style layout of Module 2: classification table, revised web working, component tables."""
import pytest
from scd.modules.section_properties.classification import classification_table
from scd.modules.section_properties.effective_web import web_revision
from scd.modules.section_properties.properties import component_rows
from scd.modules.section_properties.runner import run_section_calcs
from scd.modules.section_properties.stages import steel_props
from tests.fixtures.pp83_84a import MID, END, DECK


# --- classification table (sheet 3A "Section Classification for Mid Span Section") ---

def _row(t, element, case):
    return next(r for r in t.rows if r.element == element and r.case == case)


def test_table_top_flange_limits_fy330():
    t = classification_table(MID)
    assert _row(t, "Top flange", "Rolled section").limits == pytest.approx((8.18, 9.14, 13.67), abs=0.01)
    assert _row(t, "Top flange", "Welded section").limits == pytest.approx((7.31, 8.18, 11.84), abs=0.01)


def test_table_mid_bottom_flange_uses_its_own_fy():
    # Entered as two 25 mm plates -> fy 330 per plate (QA 2026-12-16); Excel took the 50 mm stack at 320 (8.31/9.28/13.88)
    t = classification_table(MID)
    assert _row(t, "Bottom flange", "Rolled section").limits == pytest.approx((8.18, 9.14, 13.67), abs=0.01)


def test_table_web_and_internal_rows():
    t = classification_table(MID)
    assert _row(t, "Web", "Neutral axis at mid-depth").limits == pytest.approx((73.11, 91.39, 109.67), abs=0.01)
    internal = _row(t, "Top flange", "Internal element, bending")
    assert internal.limits == pytest.approx((25.50, 29.16, 36.56), abs=0.01)
    assert not internal.applies
    assert _row(t, "Top flange", "Internal element, axial").limits is None


def test_table_summary_mid():
    s = {r.element: r for r in classification_table(MID).summary}
    assert s["Top flange"].ratio == pytest.approx(290 / 25)
    assert (s["Top flange"].steel, s["Top flange"].composite) == ("Semi-Compact", "Plastic")
    assert s["Web"].ratio == pytest.approx(113.75)
    assert (s["Web"].steel, s["Web"].composite) == ("Slender", "Slender")
    assert s["Bottom flange"].fy == 330 and s["Bottom flange"].steel == "-"     # two 25 mm plates (Excel: 320)
    assert classification_table(MID).overall == ("Slender", "Slender")


# --- revised web width (sheet 3A rows 395-420) ---

def test_web_revision_mid_matches_excel():
    r = web_revision(MID, steel_props(MID).ytop_girder, method="sp120")
    assert r.limit_ratio == pytest.approx(109.67, abs=0.01)
    assert r.limit_depth == pytest.approx(2193.378, abs=0.001)
    assert r.excess == pytest.approx(81.62, abs=0.01)
    assert r.dc == pytest.approx(1335.8, abs=0.1)
    assert r.start == pytest.approx(534.3, abs=0.1)
    assert r.end == pytest.approx(615.9, abs=0.1)
    assert r.comp_web == pytest.approx(1417.4, abs=0.1)   # Excel diagram 1.417
    assert r.lower_eff == pytest.approx(801.5, abs=0.1)   # 0.6 dc, Excel 0.801
    assert r.below_na == pytest.approx(857.6, abs=0.1)    # Excel 0.858
    assert r.d_revised == pytest.approx(2193.378, abs=0.001)


def test_web_revision_end_matches_excel():
    r = web_revision(END, steel_props(END).ytop_girder, method="sp120")
    assert (r.dc, r.start, r.end) == pytest.approx((1127.3, 450.9, 532.5), abs=0.1)
    assert (r.comp_web, r.below_na) == pytest.approx((1208.9, 1066.1), abs=0.1)


def test_web_revision_none_when_not_slender():
    from scd.modules.section_properties.geometry import IGirder, Plate
    assert web_revision(IGirder([Plate(600, 25)], 1500, 20, [Plate(800, 25)]), 800, method="sp120") is None


# --- component tables ---

@pytest.mark.parametrize("i", [0, 1, 2])
def test_components_add_up_to_stage(i):
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    st = rep.revised[i]
    rows = st.components
    assert sum(r.A for r in rows) == pytest.approx(st.props.A, rel=1e-12)
    assert sum(r.Ay for r in rows) / st.props.A == pytest.approx(st.props.yna, rel=1e-12)
    assert sum(r.I_total for r in rows) == pytest.approx(st.props.I, rel=1e-12)


def test_revised_mid_steel_component_names_and_values():  # Excel: bw1 534 x 20, A 1.1E+04 at y 2058
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    rows = {r.name: r for r in rep.revised[0].components}
    assert list(rows) == ["Top flange 1", "Web above hole", "Web below hole", "Bottom flange 1", "Bottom flange 2"]
    w1 = rows["Web above hole"]
    assert (w1.b, w1.h) == pytest.approx((20, 534.3), abs=0.1)
    assert w1.y == pytest.approx(2058, abs=1)
    assert rows["Top flange 1"].y == pytest.approx(2337.5)


def test_composite_components_have_deck_row():
    rep = run_section_calcs("End", END, DECK, 7.5, 15, method="sp120")
    deck = rep.original[1].components[-1]
    assert deck.name == "Deck slab / m" and deck.b == pytest.approx(300)


def test_report_carries_web_revision_and_table():
    rep = run_section_calcs("End", END, DECK, 7.5, 15, method="sp120")
    assert rep.web_rev.start == pytest.approx(450.9, abs=0.1)
    assert rep.class_table.overall[0] == "Slender"


def test_slender_web_is_a_warning_not_a_failure():
    from scd.core.records import Verdict
    recs = {r.key: r for r in run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120").records}
    w = recs["class_web"]
    assert w.verdict is Verdict.WARN and w.verdict.value == "WARNING"
    assert "603.1.3(4)" in w.note and "Annexure 2" in w.note and "non-effective" in w.note
    assert all(r.verdict is not Verdict.NOT_OK for r in recs.values())
