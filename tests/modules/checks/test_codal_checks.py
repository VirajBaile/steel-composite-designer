"""Checks added in the v0.7.0 codal alignment (IRC:22-2015 via IRC:SP:120, IRC:24-2010, IRC:112-2020)."""
import math

import pytest

from scd.core.records import Verdict
from scd.modules.checks import connectors, fatigue, formulas as F, sls, stiffeners, welds
from scd.modules.checks.inputs import CheckInputs
from scd.modules.forces.model import ForceRow




def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_ltb_not_checked_below_lambda_04():
    # IRC:24 cl. 509.2.2(c): lambda_LT < 0.4 -> no LTB reduction
    r = F.ltb_strength(1.0, 1e7, 345, Mcr=1e7 * 345 / 0.39 ** 2, welded=True, gamma_m0=1.1)
    assert r["lam_LT"] == pytest.approx(0.39) and r["chi_LT"] == 1.0
    r = F.ltb_strength(1.0, 1e7, 345, Mcr=1e7 * 345 / 0.41 ** 2, welded=True, gamma_m0=1.1)
    assert r["chi_LT"] < 1.0


def test_web_thickness_cases(end):
    # IRC:24 cl. 509.6.1.1(b)(i): 3d >= c >= d -> d/tw <= 200 eps_w; cl. 509.6.1.2(b)(ii): c < 1.5d -> 345 eps_f
    recs = stiffeners.run_web_thickness(end)
    s, f = rec(recs, "web_thk_service"), rec(recs, "web_thk_flange")
    ew = math.sqrt(250 / end.fy_web)
    assert s.result == pytest.approx(2275 / 20) and s.limit == pytest.approx(200 * ew)
    assert f.limit == pytest.approx(345 * math.sqrt(250 / end.fy_top))
    end.inp.stiffener_spacing = 1900       # 0.74d <= c < d -> c/tw <= 200 eps_w
    s = rec(stiffeners.run_web_thickness(end), "web_thk_service")
    assert s.result == pytest.approx(1900 / 20)
    end.inp.stiffener_spacing = 0          # unstiffened, flange buckling with eps_f squared
    f = rec(stiffeners.run_web_thickness(end), "web_thk_flange")
    assert f.limit == pytest.approx(345 * 250 / end.fy_top)


def test_bearing_stiffener_net_of_web_capacity(end):
    # IRC:24 cl. 509.7.6: designed for the reaction less Fw; Fpsd = Aq fy / (0.8 gm0) (cl. 509.7.5.2)
    recs = stiffeners.run_bearing(end, 3000.0)
    Fw = rec(recs, "brg_web").result
    b = rec(recs, "brg_bearing")
    assert b.result == pytest.approx(3000.0 - Fw)
    assert b.limit == pytest.approx(2 * 2 * 250 * 25 * 330 / (0.8 * 1.1) / 1e3)
    assert rec(recs, "brg_buckling").result == 3000.0       # full reaction for buckling


def test_torsional_restraint_formula(end):
    t = rec(stiffeners.run_bearing(end, 2290.0), "brg_torsion")
    g = end.g
    assert t.result == pytest.approx(0.34 * 0.006 * g.depth ** 3 * g.t_top)    # LLT/ry = 43.7 <= 50
    assert t.verdict in (Verdict.OK, Verdict.WARN)                              # never NOT OK: end frame may restrain


def test_intermediate_stiffener_weld(end):
    w = rec(stiffeners.run_intermediate(end, {"Vcr": 4.8e6}), "stiff_int_weld")
    from scd.materials.is2062 import fy as fy_of
    bs = min(150, 14 * 12 * math.sqrt(250 / fy_of(end.g.grade, 12)))
    assert w.result == pytest.approx(20 ** 2 / (5 * bs))


def test_stud_detailing_and_edge_distance(end):
    recs = connectors._detailing(end)
    assert rec(recs, "conn_dia").limit == 2 * end.g.t_top
    assert rec(recs, "conn_hmin").result == 100.0
    e = (600 - 2 * 150 - 20) / 2
    assert rec(recs, "conn_edge_min").limit == pytest.approx(e)
    em = rec(recs, "conn_edge_max")
    assert em.result == pytest.approx(e) and em.verdict is Verdict.WARN   # 140 > 50 and flange alone Semi-Compact
    end.inp.stud_pitch_trans = 240
    assert rec(connectors._detailing(end), "conn_edge_max").verdict is Verdict.OK


def test_minimum_transverse_reinforcement(end):
    recs = connectors.run_connectors(end)
    m = rec(recs, "conn_trans_min")
    VL = rec(recs, "conn_sl1").values["VL"][0]
    assert m.result == pytest.approx(2.5 * VL / end.rebar_fy)


def test_frequent_stress_range(end):
    end.loc.combos["Frequent"] = [ForceRow("F1", My=9000.0, Vz=1000.0), ForceRow("F2", My=6000.0)]
    recs = sls.run_sls(end)
    r = rec(recs, "sls_freq_girder_bot")
    live = [end.stresses("Frequent", x)["girder_bot"] - sls._perm(end, "Frequent", x)["girder_bot"]
            for x in end.rows("Frequent")]
    assert r.result == pytest.approx(max(live + [0]) - min(live + [0]))
    assert r.limit == pytest.approx(1.5 * end.fy_bot)


def test_quasi_permanent_concrete_is_warning_above_036fck(end):
    end.loc.combos["Quasi"] = [ForceRow("Q", My=60000.0)]
    q = rec(sls.run_sls(end), "sls_quasi")
    assert q.limit == pytest.approx(0.36 * end.fck)
    assert q.verdict is (Verdict.WARN if q.result > q.limit else Verdict.OK)


def test_fatigue_shear_limit_and_mu_r(end):
    recs = fatigue.run_fatigue(end)
    lim = rec(recs, "fat_limit_shear")
    assert lim.limit == pytest.approx(1.5 * end.fy_web / math.sqrt(3))
    sh = rec(recs, "fat_shear")
    assert sh.values["μr"][0] == pytest.approx(1.0)     # 20 mm web


def test_fillet_minimum_size():
    assert [welds.min_fillet(t) for t in (10, 16, 25, 40)] == [3, 5, 6, 10]


def test_weld_records_have_minimum_size(end):
    recs = welds.run_welds(end)
    assert rec(recs, "weld_top_min").result == 6.0      # 25 mm top flange
