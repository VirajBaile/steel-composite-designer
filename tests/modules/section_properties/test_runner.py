import pytest
from scd.core.module import ModuleStatus
from scd.modules.section_properties import MODULE
from scd.modules.section_properties.classification import SectionClass
from scd.modules.section_properties.geometry import IGirder, Plate
from scd.modules.section_properties.runner import run_section_calcs
from tests.fixtures.pp83_84a import MID, END, DECK
from tests.fixtures.pp83_84a_reference import reference_mm


def test_module_info():
    assert MODULE.name == "Section Properties" and MODULE.status in ModuleStatus


def test_stage_names():
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    assert [s.name for s in rep.original] == ["Steel only", "Composite m=7.5", "Composite m=15"]


def test_mid_slender_then_revised():
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    assert rep.cls_original is SectionClass.SLENDER
    assert rep.cls is SectionClass.SEMI_COMPACT
    assert rep.hole == pytest.approx((534.3161215330902, 81.62153495820679))
    assert rep.revised[0].props.A == pytest.approx(97617.56930083586)


@pytest.mark.parametrize("stage_i,stage", [(0, "Steel only"), (1, "Composite m=7.5"), (2, "Composite m=15")])
def test_mid_revised_matches_summary(stage_i, stage):
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    ref = reference_mm("Mid", stage)
    p = rep.revised[stage_i].props
    for k, v in ref.items():
        if v is not None:
            assert getattr(p, k) == pytest.approx(v, rel=1e-9), k


def test_end_long_term_revised_matches_summary():
    rep = run_section_calcs("End", END, DECK, 7.5, 15, method="sp120")
    assert rep.revised[2].props.Zbot == pytest.approx(0.0720225578233356e9, rel=1e-9)
    assert rep.revised[0].props.I == pytest.approx(0.06464489613104316e12, rel=1e-9)


def test_non_slender_revised_equals_original():
    g = IGirder([Plate(600, 25)], 1500, 20, [Plate(800, 25)])
    rep = run_section_calcs("X", g, DECK, 7.5, 15, method="sp120")
    assert rep.hole is None
    assert [s.props for s in rep.revised] == [s.props for s in rep.original]


def test_records_include_classification_and_hole():
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    keys = [r.key for r in rep.records]
    assert "class_web" in keys and "effective_web" in keys


def test_end_short_term_uses_end_depth():
    # Sheet 3A rows 606-608 place the End m=7.5 section on the MID depth (2350 mm): its
    # ybot + ytop = 1674.1 + 675.9 = 2350. The End girder is 2325 mm deep. See known-differences #5.
    rep = run_section_calcs("End", END, DECK, 7.5, 15, method="sp120")
    p = rep.revised[1].props
    assert p.ybot + p.ytop_girder == pytest.approx(2325)
    assert p.I == pytest.approx(126835636212.9138, rel=1e-9)
