"""Modules 9 and 10 against IRC:24 and PP83-PP84-A sheets 10A/11A."""
import math

import pytest

from scd.core.records import Verdict
from scd.modules.checks import stiffeners as S, uls, welds as W


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_minimum_is_matches_excel(end):
    # Excel 10A H170: c/d = 1.368 < sqrt2 -> Is = 1.5 d3 tw3 / c2 with Excel's revised d = 2193.38 and tw... uses tq
    d, tw, c = 2275, 20, 3000
    end.inp.int_stiff_b, end.inp.int_stiff_t = 170, 16
    r = rec(S.run_intermediate(end, uls.shear_strength(end)), "stiff_int_is")
    assert r.result == pytest.approx(1.5 * d ** 3 * tw ** 3 / c ** 2)
    assert r.limit == pytest.approx(16 * (2 * 170 + 20) ** 3 / 12)
    assert r.verdict is Verdict.OK


def test_outstand_matches_excel(end):
    end.inp.int_stiff_b, end.inp.int_stiff_t = 170, 16
    r = rec(S.run_intermediate(end, uls.shear_strength(end)), "stiff_int_outstand")
    # Excel 10A H153 = 278.524 uses fy 330; a 16 mm E350 plate has fy 350 (IS 2062), so the app gives 20 x 16 x 0.845
    assert 20 * 16 * math.sqrt(250 / 330) == pytest.approx(278.524, rel=1e-4)
    assert r.limit == pytest.approx(20 * 16 * math.sqrt(250 / 350), rel=1e-6)


def test_intermediate_buckling_no_force_when_v_below_vcr(end):
    r = rec(S.run_intermediate(end, uls.shear_strength(end)), "stiff_int_buckling")
    assert r.result == 0 and r.verdict is Verdict.OK


def test_bearing(end):
    recs = S.run_bearing(end, 2290.0)
    fw = rec(recs, "brg_web")
    assert fw.result == pytest.approx((300 + 2.5 * 25) * 20 * 330 / 1.1 / 1e3)
    b = rec(recs, "brg_bearing")
    assert b.limit == pytest.approx(2 * 2 * 250 * 25 * 330 / (0.8 * 1.1) / 1e3)
    assert rec(recs, "brg_buckling").verdict is Verdict.OK


def test_weld_strength_and_flow(end):
    recs = W.run_welds(end)
    top = rec(recs, "weld_top")
    fwd = 410 / (math.sqrt(3) * 1.25)
    assert top.limit == pytest.approx(2 * 0.7 * 8 * fwd)
    # steel-stage share alone: V Ay / I with the steel section
    q = W._first_moments(end)["steel"]
    assert q["top"] == pytest.approx(600 * 25 * (end.steel.ytop_girder - 12.5))
    assert top.verdict is Verdict.OK
