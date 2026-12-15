"""Module 1 Design Data against Excel sheet '2. Design Data' (PP83-PP84 column)."""
import math

import pytest

from scd.core.records import Verdict
from scd.modules.design_data.model import DesignData
from scd.modules.design_data.calcs import effective_width, run_design_data

PP83 = DesignData()  # defaults are the PP83-PP84 values


def test_defaults_are_pp83():
    d = PP83
    assert (d.span_total, d.span_eff, d.n_girders, d.spacing) == (59074, 58174, 11, 2250)
    assert (d.cantilever, d.deck_width, d.slab_t, d.deck_sheet_t) == (1500, 25500, 200, 75)
    assert (d.concrete_grade, d.steel_grade, d.m_long, d.m_short) == ("M45", "E350", 15, 7.5)


def test_irc22_effective_width_inner_and_outer():
    assert effective_width(57045, 2250, 1500, "inner") == pytest.approx(2250)
    assert effective_width(57045, 2250, 1500, "outer") == pytest.approx(2625)
    # SP:120 worked example: Lo 30 m, B1 3 m, B0 1.5 m -> 3.0 m
    assert effective_width(30000, 3000, 1500, "outer") == pytest.approx(3000)
    # short span governs: Lo/4
    assert effective_width(8000, 2250, 1500, "inner") == pytest.approx(2000)


def test_sheet2_derived_values():
    r = run_design_data(PP83, bf_top=600)
    v = r.values
    assert v["clear_carriageway"] == pytest.approx(24500)
    assert v["t_at_flange"] == pytest.approx(275)
    assert v["b_eff_inner"] == pytest.approx(2250) and v["b_eff_outer"] == pytest.approx(2625)
    assert v["area_inner"] == pytest.approx(495000) and v["area_outer"] == pytest.approx(570000)
    assert v["t_avg_inner"] == pytest.approx(220) and v["t_avg_outer"] == pytest.approx(217.142857, rel=1e-6)
    assert v["w_eq_inner_long"] == pytest.approx(150) and v["w_eq_inner_short"] == pytest.approx(300)
    assert v["w_eq_outer_long"] == pytest.approx(175) and v["w_eq_outer_short"] == pytest.approx(350)
    assert (v["fu"], v["fy1"], v["fy2"], v["fy3"]) == (490, 350, 330, 320)
    assert v["fck"] == 45 and v["Ecm_table"] == 34000
    assert v["Es_Ecm"] == pytest.approx(200000 / 34000)


def test_weld_strength_from_inputs():
    d = DesignData(weld_fu=410, gamma_mw=1.25)
    r = run_design_data(d, bf_top=600)
    assert r.values["f_wd"] == pytest.approx(410 / math.sqrt(3) / 1.25)  # = 189.37 in Excel


def test_weld_strength_uses_weaker_of_weld_and_parent():  # IRC:24 cl. 512.4.5.1.1
    r = run_design_data(DesignData(steel_grade="E250", weld_fu=490), bf_top=600)
    assert r.values["f_wd"] == pytest.approx(410 / math.sqrt(3) / 1.25)


def test_deck_width_check_ok_and_not_ok():
    rec = {x.key: x for x in run_design_data(PP83, 600).records}["deck_width_check"]
    assert rec.verdict == Verdict.OK
    bad = DesignData(deck_width=26000)
    rec = {x.key: x for x in run_design_data(bad, 600).records}["deck_width_check"]
    assert rec.verdict == Verdict.NOT_OK


def test_deck_for_girder_uses_irc22_or_override():
    d = DesignData()
    deck = d.deck("inner")
    assert (deck.b_eff, deck.t, deck.haunch, deck.fck, deck.Ecm) == (2250, 200, 0, 45, 34000)
    assert d.deck("outer").b_eff == pytest.approx(2625)
    assert DesignData(b_eff_override=2000).deck("outer").b_eff == 2000


@pytest.mark.parametrize("patch,msg", [
    ({"n_girders": 1}, "at least 2"),
    ({"span_eff": 0}, "Effective span"),
    ({"span_eff": 60000}, "cannot exceed the total span"),
    ({"concrete_grade": "M42"}, "concrete grade"),
    ({"steel_grade": "E999"}, "steel grade"),
    ({"m_short": 0}, "Modular ratio"),
    ({"slab_t": float("nan")}, "finite"),
    ({"gamma_mw": 0}, "safety factor"),
])
def test_validation_messages(patch, msg):
    errs = DesignData(**patch).validate()
    assert any(msg.lower() in e.lower() for e in errs), errs


def test_defaults_validate_clean():
    assert DesignData().validate() == []
