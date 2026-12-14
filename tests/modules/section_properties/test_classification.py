import pytest
from scd.core.records import Verdict
from scd.modules.section_properties.classification import (
    SectionClass, classify_outstand, classify_web, classify_section)
from scd.modules.section_properties.geometry import IGirder, Plate
from tests.fixtures.pp83_84a import MID


def test_web_slender_pp83():  # sheet 3A row 365: d/tw 113.75 > 126e = 109.67
    c, r = classify_web(2275, 20, 330)
    assert c is SectionClass.SLENDER
    assert r.result == pytest.approx(113.75)
    assert r.limit == pytest.approx(109.66892325208964)
    assert "Table 2" in r.clause


def test_web_limits_are_84_105_126_eps():
    eps_tw = 0.8703882797784892 * 20
    assert classify_web(84 * eps_tw, 20, 330)[0] is SectionClass.PLASTIC
    assert classify_web(105 * eps_tw, 20, 330)[0] is SectionClass.COMPACT
    assert classify_web(126 * eps_tw, 20, 330)[0] is SectionClass.SEMI_COMPACT


def test_top_flange_welded_semi_compact():  # 290/25 = 11.6; welded 13.6e = 11.837
    c, r = classify_outstand(290, 25, 330, "welded")
    assert c is SectionClass.SEMI_COMPACT
    assert r.limit == pytest.approx(13.6 * 0.8703882797784892)


def test_rolled_limits_differ():  # 11.6 vs rolled compact 10.5e = 9.14, semi 15.7e
    assert classify_outstand(290, 25, 330, "rolled")[0] is SectionClass.SEMI_COMPACT
    assert classify_outstand(200, 25, 330, "rolled")[0] is SectionClass.PLASTIC   # 8.0 < 8.18
    assert classify_outstand(200, 25, 330, "welded")[0] is SectionClass.COMPACT   # 8.0 > 7.31


def test_section_steel_only_is_slender():
    cls, recs = classify_section(MID, composite=False)
    assert cls is SectionClass.SLENDER
    assert {r.key for r in recs} >= {"class_top_flange", "class_web", "class_bottom_flange"}
    bf = next(r for r in recs if r.key == "class_bottom_flange")
    assert bf.verdict is Verdict.INFO


def test_composite_top_flange_is_class_1():
    _, recs = classify_section(MID, composite=True)
    tf = next(r for r in recs if r.key == "class_top_flange")
    assert "606.9" in tf.clause and "Plastic" in tf.note


def test_outstand_uses_bf_minus_tw_over_2():
    _, recs = classify_section(MID, composite=False)
    tf = next(r for r in recs if r.key == "class_top_flange")
    assert tf.values["b"][0] == pytest.approx(290)
    assert tf.result == pytest.approx(11.6)
