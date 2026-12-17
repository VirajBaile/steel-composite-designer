"""Temperature difference stresses, IRC:6 cl. 215.3 Fig. 16b (via IRC:22 cl. 604.5), worked as IRC:SP:120 Appendix section 5(A)."""
import pytest

from scd.modules.checks.sls import t1_heating, t1_reverse, temperature_profile, temperature_stresses
from scd.modules.checks.runner import run_checks
from scd.project.model import Project


def test_t1_interpolates_between_the_fig16b_rows():
    assert t1_heating(200) == pytest.approx(18.0) and t1_heating(300) == pytest.approx(20.5)
    assert t1_heating(250) == pytest.approx(19.25)
    assert t1_reverse(200) == pytest.approx(4.4) and t1_reverse(300) == pytest.approx(6.8)


def test_t1_also_interpolates_on_the_wearing_coat_as_virajs_sheet():
    """Viraj's temperature sheet (2026-12-17): slab 0.22 m, wearing coat 84 mm -> +15.168 / -4.1456 °C."""
    assert t1_heating(220, 84) == pytest.approx(15.168)
    assert t1_reverse(220, 84) == pytest.approx(4.1456)
    assert t1_heating(300, 100) == pytest.approx(16.0) and t1_reverse(200, 100) == pytest.approx(3.5)
    assert t1_heating(220, 30) == pytest.approx(t1_heating(220, 50))          # held at the table rows outside


def test_profile_shapes_follow_fig16b():
    h = 250.0
    heat, cool = temperature_profile(h, "heating"), temperature_profile(h, "reverse")
    assert heat(0) == pytest.approx(19.25) and heat(0.6 * h) == pytest.approx(4.0)
    assert heat(0.6 * h + 400) == pytest.approx(0.0) and heat(0.6 * h + 200) == pytest.approx(2.0)   # h2 below h1
    assert cool(0) == pytest.approx(-t1_reverse(h)) and cool(0.6 * h) == pytest.approx(0.0) and cool(h) == pytest.approx(0.0)
    assert cool(h + 400) == pytest.approx(-8.0) and cool(h + 2000) == pytest.approx(-8.0)


def test_profile_points_match_virajs_table():
    from scd.modules.checks.sls import profile_points
    pts = profile_points(220, 84)
    flat = lambda ps: [v for p in ps for v in p]
    assert flat(pts["heating"]) == pytest.approx(flat([(0, 15.168), (132, 4.0), (532, 0.0)]))
    assert flat(pts["reverse"]) == pytest.approx(flat([(0, -4.1456), (132, 0.0), (220, 0.0), (620, -8.0)]))


def _ctx():
    from scd.modules.checks.context import build_ctx
    p = Project.default()
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    return build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)


def test_released_stresses_are_self_equilibrated():
    for case in ("heating", "reverse"):
        t = temperature_stresses(_ctx(), case)
        assert abs(t["F_check"]) < 1e-6 * abs(t["F"]) + 1.0       # no net force left after the release (N)
        assert abs(t["M_check"]) < 1e-3 * abs(t["M"])              # no net moment left (strip integration)


def test_heating_compresses_the_deck_top():
    t = temperature_stresses(_ctx(), "heating")
    assert t["deck_top"] > 0                                       # compression positive
    assert "deck_bot" in t


def test_calculated_temperature_enters_the_sls_checks_by_default():
    p = Project.default()
    assert p.checks.temp_method == 1
    recs = run_checks(p).results["sls"]["Mid span"]
    keys = {r.key for r in recs}
    assert {"sls_temp_heating", "sls_temp_reverse"} <= keys
    p.checks.temp_method = 0                                       # by hand: the typed stresses only, as before
    keys0 = {r.key for r in run_checks(p).results["sls"]["Mid span"]}
    assert "sls_temp_heating" not in keys0
