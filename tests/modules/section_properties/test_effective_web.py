import pytest
from scd.modules.section_properties.effective_web import effective_web_hole, ineffective_strip
from scd.modules.section_properties.geometry import IGirder, Plate
from scd.modules.section_properties.stages import steel_props, composite_props
from tests.fixtures.pp83_84a import MID, END, DECK, HOLE_MID


def test_hole_pp83_mid():  # sheet 3A rows 403-409
    s, L = effective_web_hole(MID, ytop_steel=1442.411838790932)
    assert L == pytest.approx(81.62153495820679, rel=1e-9)
    assert s == pytest.approx(534.3161215330902, rel=1e-9)


def test_hole_pp83_end():  # row 408 end column: start 450.92 mm
    s, _ = effective_web_hole(END, ytop_steel=steel_props(END).ytop_girder)
    assert s == pytest.approx(450.92281458814587, rel=1e-9)


def test_sp120_worked_example():  # IRC:SP:120 p.95: d 1700, limit 1316, yt 1030.3, tf 20
    s, L = ineffective_strip(d=1700, tw=12, fy=330, ytop_steel=1030.3, t_top=20)
    assert L == pytest.approx(384, abs=0.1)
    assert s == pytest.approx(250.5, abs=0.1)


def test_no_hole_when_web_not_slender():
    g = IGirder([Plate(600, 25)], 1500, 20, [Plate(800, 25)])
    assert effective_web_hole(g, 800) is None


def test_revised_mid_steel():  # rows 450-458
    p = steel_props(MID, web_hole=HOLE_MID)
    assert p.A == pytest.approx(97617.56930083586, rel=1e-9)
    assert p.I == pytest.approx(82846571029.43802, rel=1e-9)
    assert p.Zbot == pytest.approx(92721102.23020671, rel=1e-9)


def test_revised_mid_composite():  # summary rows 724-731
    assert composite_props(MID, DECK, 15, HOLE_MID).I == pytest.approx(0.1385415312312786e12, rel=1e-9)
    assert composite_props(MID, DECK, 7.5, HOLE_MID).Ztop_deck == pytest.approx(0.16266464949089668e9, rel=1e-9)


@pytest.mark.parametrize("tw,grade", [(12, "E350"), (25, "E410"), (16, "E250")])
def test_web_exactly_at_limit_class_and_hole_agree(tw, grade):
    from scd.materials.is2062 import epsilon, fy
    from scd.modules.section_properties.classification import classify_web, SectionClass
    f = fy(grade, tw)
    d = 126 * epsilon(f) * tw
    g = IGirder([Plate(600, 25)], d, tw, [Plate(800, 25)], grade=grade)
    cls, _ = classify_web(d, tw, f)
    hole = effective_web_hole(g, d / 2)
    assert (cls is SectionClass.SLENDER) == (hole is not None)
