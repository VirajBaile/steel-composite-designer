import pytest
from scd.modules.section_properties.geometry import IGirder, Plate
from scd.modules.section_properties.stages import steel_props, steel_rects
from tests.fixtures.pp83_84a import MID, END

R = 1e-9


def test_mid_steel_matches_sheet_3a():  # rows 116-124
    p = steel_props(MID)
    assert p.A == pytest.approx(99250)
    assert p.I == pytest.approx(84024962249.42276, rel=R)
    assert p.ybot == pytest.approx(907.5881612090681, rel=R)
    assert p.ytop_girder == pytest.approx(1442.411838790932, rel=R)
    assert p.Ztop_girder == pytest.approx(58253100.80639294, rel=R)
    assert p.Zbot == pytest.approx(92580496.13327551, rel=R)
    assert p.ytop_deck is None and p.Ztop_deck is None


def test_end_steel():  # rows 140-148
    # Sheet 3A A and NA match (80500 mm2, ybot 1091.07 mm). Its I (6.8213e10) measures the
    # lever arms from the MID section's NA (cells I140:I146 use 907.588), which is an Excel
    # error; the correct parallel-axis value is 6.5503e10. See docs/known-differences.md.
    p = steel_props(END)
    assert p.A == pytest.approx(80500)
    assert p.ybot == pytest.approx(1091.0714285714287, rel=R)
    assert p.I == pytest.approx(65502853422.61905, rel=R)


def test_depth_and_plate_order():
    assert MID.depth == 2350
    names = [r.name for r in steel_rects(MID)]
    assert names == ["Top flange 1", "Web", "Bottom flange 1", "Bottom flange 2"]
    bf2 = steel_rects(MID)[-1]
    assert bf2.yc == pytest.approx(12.5)  # outermost bottom plate


def test_web_hole_splits_web():
    rects = steel_rects(MID, web_hole=(534.3161215330902, 81.62153495820679))
    names = [r.name for r in rects]
    assert "Web above hole" in names and "Web below hole" in names and "Web" not in names


def test_zero_web_thickness_is_rejected():
    g = IGirder([Plate(600, 25)], 2275, 0, [Plate(800, 25)])
    assert any("web" in m.lower() for m in g.validate())
    with pytest.raises(ValueError):
        steel_props(g)


def test_missing_flange_is_rejected():
    assert IGirder([], 2275, 20, [Plate(800, 25)]).validate()


def test_nan_plate_rejected():
    g = IGirder([Plate(float("nan"), 25)], 2275, 20, [Plate(800, 25)])
    assert g.validate()
