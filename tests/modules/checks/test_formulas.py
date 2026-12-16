"""Formulas checked against the IRC:SP:120-2018 worked example and the PP83-PP84-A Excel note (sheet 6A)."""
import math

import pytest

from scd.modules.checks import formulas as F

T = 9.80665e6 / 0.981  # not used; SP:120 uses 1 t = 10 kN


def test_shear_sp120():
    vp = F.shear_plastic(1700, 12, 330) / 1.1
    assert vp / 1e4 == pytest.approx(353.3, abs=0.2)        # t
    s = F.shear_post_critical(1700, 12, 330, 1300, 200000, 0.3)
    assert s["Kv"] == pytest.approx(13.15, abs=0.01)
    assert s["tau_cre"] == pytest.approx(118.4, abs=0.2)
    # the handbook prints lam_w = 1.189; sqrt(330 / (sqrt(3) x 118.4)) = 1.268, and tau_b is the same 118.4 either way
    assert s["tau_b"] == pytest.approx(118.38, abs=0.1)
    assert s["Vcr"] / 1.1 / 1e4 == pytest.approx(219.5, abs=0.2)


def test_shear_excel_end():
    assert F.shear_plastic(2193.378, 20, 330) / 1e3 == pytest.approx(8357.89, rel=1e-5)
    s = F.shear_post_critical(2193.378, 20, 330, 3000, 200000, 0.3)
    assert s["Kv"] == pytest.approx(7.48818, rel=1e-5)
    assert s["tau_b"] == pytest.approx(112.542, rel=1e-5)
    assert s["Vcr"] / 1.1 / 1e3 == pytest.approx(4488.15, rel=1e-5)
    mc = F.flange_mfr(600, 25, 330, 2469.93e3, 1.1)
    mt = F.flange_mfr(800, 25, 330, 335.436e3, 1.1)
    assert mc == pytest.approx(2.16172e7, rel=1e-4) and mt == pytest.approx(4.11211e7, rel=1e-4)
    tf = F.tension_field(2193.378, 20, 330, 3000, s["tau_b"], mc, mt)
    assert tf["phi_deg"] == pytest.approx(25.9854, rel=1e-5)
    assert tf["wtf"] == pytest.approx(929.541, rel=1e-4)
    assert tf["fv"] == pytest.approx(164.658, rel=1e-4)
    assert tf["Vtf"] / 1.1 / 1e3 == pytest.approx(5585.5, rel=1e-4)


def test_ltb_sp120():
    # SP:120 7.2(A): c1 1.052, c2 0.382, c3 0.753, K 0.75; Mcr = 2511.4 tm (1 t = 9.81 kN in the handbook's 102 factor)
    # The handbook's Mcr (2511.4 tm) cannot be reproduced from its printed inputs (known difference);
    # the slenderness steps from its Mcr onward are checked here.
    r = F.ltb_strength(0.77, 0.0282e9, 330, 2511.4 * 1e7, True, 1.1)     # handbook takes 1 tm = 1e7 Nmm here
    assert r["lam_LT"] == pytest.approx(0.54, abs=0.01)
    assert r["phi_LT"] == pytest.approx(0.729, abs=0.01)
    assert r["chi_LT"] == pytest.approx(0.82, abs=0.01)


def test_mcr_excel_end():
    # Excel 6A works in t and m with E x 102; 8987.04 tm x 9.80665 x (102 / 101.97) = 88157 kNm
    m = F.mcr_general(200000, 77000, 1.51813e9, 1.55898e15, 1.31407e7, 6000, 1, 1, 1.132, 0.459, 0.525,
                      -323.905, -450.989)
    assert m / 1e6 == pytest.approx(88157, rel=1e-3)


def test_ltb_excel_props_end():
    p = F.i_girder_ltb_props(600, 25, 800, 25, 2193.378, 20, 1248.77)
    assert p["alpha"] == pytest.approx(0.703297, rel=1e-5)
    assert p["yg"] / 1000 == pytest.approx(-0.323905, rel=1e-4)
    assert p["beta_f"] == pytest.approx(0.296703, rel=1e-5)
    assert p["yj"] / 1000 == pytest.approx(-0.450989, rel=1e-5)
    assert p["It"] / 1e12 == pytest.approx(1.31407e-05, rel=1e-4)
    assert p["Iy"] / 1e12 == pytest.approx(0.00151813, rel=1e-4)
    assert p["Iw"] / 1e18 == pytest.approx(0.00155898, rel=1e-4)


def test_ltb_chi_never_exceeds_one():
    # Excel 6A gives chi_LT = 1.0545 by a bracket slip; the code formula gives 0.870 (known difference)
    r = F.ltb_strength(0.951687, 58087500, 330, 0.450544 ** -2 * 0.951687 * 58087500 * 330, True, 1.1)
    assert r["chi_LT"] == pytest.approx(0.8703, abs=0.001)


def test_composite_mp_sp120_case2():
    r = F.composite_mp(As=44792.3, Af=10000, beff=3000, ds=220, bf=500, tf=20, tw=12, dc=1198.7,
                       fy=330, fck=40, gamma_m=1.1, gamma_c=1.5, alpha_cc=0.67)
    assert r["case"] == 2
    assert r["a"] == pytest.approx(20.99, abs=0.01)
    assert r["xu"] == pytest.approx(233.35, abs=0.05)
    assert r["Mp"] / 1e7 == pytest.approx(1584, abs=1.0)                # tm (1 t = 10 kN)


@pytest.mark.parametrize("As,yt,xu,mp", [(78867.6, 1248.77, 843.689, 27819.9), (97617.6, 1456.5, 1312.44, 35988.4)])
def test_composite_mp_excel_case3(As, yt, xu, mp):
    r = F.composite_mp(As=As, Af=15000, beff=2250, ds=200, bf=600, tf=25, tw=20, dc=yt + 100,
                       fy=330, fck=45, gamma_m=1.1, gamma_c=1.5, alpha_cc=0.67)
    assert r["case"] == 3
    assert r["xu"] == pytest.approx(xu, rel=1e-5)
    assert r["Mp"] / 1e6 == pytest.approx(mp, rel=1e-5)


def test_fcd_sp120_bearing_stiffener():
    assert F.fcd(350, 1190 / 59.5, 200000, 0.49, 1.1) == pytest.approx(307, abs=1)


def test_fatigue_strengths():
    assert F.fatigue_normal_strength(92, 2e6) == pytest.approx(124.863, rel=1e-5)
    assert F.fatigue_shear_strength(92, 2e6) == pytest.approx(110.503, rel=1e-5)
    assert F.mu_r(20) == 1.0 and F.mu_r(25) == 1.0 and F.mu_r(50) == pytest.approx((0.5) ** 0.25)


def test_plastic_modulus_rectangle():
    from scd.modules.section_properties.properties import Rect
    assert F.plastic_modulus([Rect("r", 10, 100, 50)]) == pytest.approx(10 * 100 ** 2 / 4)


def _mp_inputs(name):
    from scd.project.model import Project
    from scd.modules.section_properties.stages import steel_rects
    p = Project.default()
    g = p.sections[name]
    return g, steel_rects(g), p


def test_rect_plastic_moment_reproduces_the_sp120_closed_form():
    from scd.modules.checks import formulas as F
    from scd.materials.is2062 import fy as fy_of
    for name in ("End", "Mid"):
        g, rects, p = _mp_inputs(name)
        from scd.modules.section_properties.stages import steel_props
        sp = steel_props(g)
        As, Af = sp.A, sum(x.b * x.t for x in g.top)
        fy = min(fy_of(g.grade, t) for t in (g.t_top, g.t_bottom, g.web_t))
        dc = sp.ytop_girder + 200 / 2
        ref = F.composite_mp(As=As, Af=Af, beff=2250, ds=200, bf=g.top[0].b, tf=g.t_top, tw=g.web_t, dc=dc,
                             fy=fy, fck=45, gamma_m=1.1, gamma_c=1.5, alpha_cc=0.67)
        r = F.composite_mp_rects(rects, g.depth, beff=2250, ds=200, haunch=0, fy=fy, fck=45, gamma_m=1.1,
                                 gamma_c=1.5, alpha_cc=0.67)
        assert r["Mp"] == pytest.approx(ref["Mp"], rel=1e-6) and r["xu"] == pytest.approx(ref["xu"], rel=1e-6)


def test_fig4a_effective_class2_web_reduces_mid_mp():
    """IRC:22 cl. 603.1.3(3), Fig. 4a: compression web replaced by 20 e tw next to the flange and 20 e tw next to
    the plastic NA (Viraj 2026-12-16). Independent QA estimate for Mid: about 32,256 kNm against 35,973 without."""
    from scd.modules.checks import formulas as F
    from scd.materials.is2062 import fy as fy_of, epsilon
    g, rects, p = _mp_inputs("Mid")
    fy = min(fy_of(g.grade, t) for t in (g.t_top, g.t_bottom, g.web_t))
    kw = dict(beff=2250, ds=200, haunch=0, fy=fy, fck=45, gamma_m=1.1, gamma_c=1.5, alpha_cc=0.67)
    full = F.composite_mp_rects(rects, g.depth, **kw)
    red = F.composite_mp_rects(rects, g.depth, fig4a=(20 * epsilon(fy_of(g.grade, g.web_t)) * g.web_t, g.t_bottom, g.web_d), **kw)
    assert red["Mp"] < full["Mp"] and red["Mp"] / 1e6 == pytest.approx(32256, rel=0.03)
    assert red["removed"] > 0
