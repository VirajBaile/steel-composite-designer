import pytest
from scd.modules.section_properties.geometry import Deck
from scd.modules.section_properties.stages import composite_props
from tests.fixtures.pp83_84a import MID, END, DECK

R = 1e-9


def test_mid_long_term_matches_sheet_3a():  # rows 192-202 (m)
    p = composite_props(MID, DECK, 15)
    assert p.A == pytest.approx(129250)
    assert p.I == pytest.approx(0.13893018135980822e12, rel=R)
    assert p.ybot == pytest.approx(1265.594777562863, rel=R)
    assert p.Zbot == pytest.approx(0.10977461650667047e9, rel=R)
    assert p.Ztop_girder == pytest.approx(0.12811648126110164e9, rel=R)
    assert p.ytop_deck == pytest.approx(1284.4052224371372, rel=R)
    assert p.Ztop_deck == pytest.approx(0.10816693901025298e9, rel=R)


def test_mid_short_term_matches_sheet_3a():  # rows 279-289
    p = composite_props(MID, DECK, 7.5)
    assert p.A == pytest.approx(159250)
    assert p.I == pytest.approx(0.17318665229673605e12, rel=R)
    assert p.Zbot == pytest.approx(0.11633285178991193e9, rel=R)
    assert p.Ztop_deck == pytest.approx(0.16318606218297185e9, rel=R)


def test_end_long_term_matches_sheet_3a():  # rows 221-231
    p = composite_props(END, DECK, 15)
    assert p.A == pytest.approx(110500)
    assert p.I == pytest.approx(0.10449124728978135e12, rel=R)
    assert p.Zbot == pytest.approx(0.07190305733403393e9, rel=R)


def test_haunch_lifts_slab():
    lo = composite_props(MID, DECK, 15)
    hi = composite_props(MID, Deck(b_eff=2250, t=200, haunch=75), 15)
    assert hi.I > lo.I and hi.ytop_deck > lo.ytop_deck


def test_invalid_deck_rejected():
    with pytest.raises(ValueError):
        composite_props(MID, Deck(b_eff=0, t=200), 15)
    with pytest.raises(ValueError):
        composite_props(MID, DECK, 0)
