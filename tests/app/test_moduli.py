"""Section properties page: Zp and Ze, gross and effective, live (Viraj 2026-12-21)."""
import pytest

from scd.app.session import Session
from scd.modules.section_properties.geometry import Plate


def _indore():
    s = Session()
    p = s.project
    p.design.steel_grade = "E450"
    for n, g in p.sections.items():
        g.grade = "E450"
        g.top, g.bottom, g.web_d, g.web_t = [Plate(400, 25)], [Plate(600 if n == "Mid" else 400, 25)], 1950, 20
    return s


def test_moduli_gross_and_effective_for_slender_web():
    m = _indore().state()["moduli"]
    end, mid = m["End"], m["Mid"]
    # gross symmetric I: Zp = 2 b tf (d+tf)/2 ... checked numerically; End matches Viraj's Excel (Ze 3.1E7, Zp 3.8E7)
    assert end["gross"]["Zp"] == pytest.approx(3.87625e7, rel=1e-6)
    assert end["gross"]["Ze"] == pytest.approx(3.1862e7, rel=1e-4)
    assert end["effective"]["Zp"] == pytest.approx(3.788e7, rel=1e-3)
    assert end["effective"]["Ze"] == pytest.approx(3.090e7, rel=1e-3)
    assert end["effective"]["beta"] == pytest.approx(0.816, abs=1e-3)
    assert mid["effective"]["Ze"] == pytest.approx(3.072e7, rel=1e-3) and mid["gross"]["Ze"] == pytest.approx(3.375e7, rel=1e-3)
    assert mid["hole"] and mid["semi"]
    assert mid["short"]["Ze"] > mid["effective"]["Ze"]


def test_moduli_do_not_need_run_and_keep_results():
    s = _indore()
    st = s.state()
    assert st["results"] is None and st["moduli"]["End"]["gross"]["A"] == pytest.approx(59000)


def test_sp120_web_method_reproduces_viraj_excel_r3():
    """'Steel Composite I Girders Design - R3' sheet 3: web area 0.0384296 m2 (28.5 mm of web left out, 126 e tw),
    I 0.0317/0.036 m4, Ztop 0.031/0.033, Zbot 0.032/0.039 m3 (End/Mid)."""
    s = _indore()
    s.project.design.web_method = "sp120"
    m = s.state()["moduli"]
    for n, I, zt, zb in (("End", 3.17e10, 3.1e7, 3.2e7), ("Mid", 3.6e10, 3.3e7, 3.9e7)):
        e = m[n]["effective"]
        assert m[n]["hole"][1] == pytest.approx(1950 - 38429.6 / 20, abs=0.1)
        assert e["I"] == pytest.approx(I, rel=0.01)
        assert e["Ztop"] == pytest.approx(zt, rel=0.02) and e["Zbot"] == pytest.approx(zb, rel=0.02)


def test_web_stress_switch_yield_default_and_actual_option():
    """Viraj 2026-12-21: Amendment 1 at yield by default (238 mm at Mid); actual stresses as a switch; SLS option."""
    from scd.modules.checks.context import build_ctx
    from scd.modules.checks.sls import sls_web_ctx
    s = _indore()
    p = s.project
    assert p.design.web_stress == "yield" and p.checks.sls_web == 0
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    c = build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)
    assert c.web_ratio == 1.0 and c.hole[1] == pytest.approx(238.4, abs=0.2)
    assert sls_web_ctx(c) == (c, None)                       # option off: SLS uses the ULS strip
    end = next(l for l in p.forces.locations if l.name == "End span")
    p.design.web_stress = "actual"
    ce = build_ctx(end, p.forces, p.sections[end.section], p.deck, p.design, p.checks)
    assert 0 < ce.web_ratio < 1
    p.checks.sls_web = 1
    c2, rec = sls_web_ctx(build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks))
    assert rec is not None and rec.key == "sls_web_actual" and "fcw" in rec.values


def test_actual_stress_switch_page_results_and_checks_agree():
    """Device QA v0.21.1: with 'actual stresses' the Section properties page, Results/PDF and the ULS check at the
    governing (non-splice) location must use the same web strip."""
    from scd.modules.checks.context import build_ctx
    s = _indore()
    p = s.project
    p.design.web_stress = "actual"
    for loc in p.forces.locations:                       # lower the construction moments so fcw < fyw
        for r in loc.combos.get("Construction", []):
            r.My *= 0.45
    m = s.state()["moduli"]["Mid"]
    rep = next(x for x in s.run()["sections"] if x["label"] == "Mid")
    mid = next(l for l in p.forces.locations if l.name == m["location"])
    c = build_ctx(mid, p.forces, p.sections["Mid"], p.deck, p.design, p.checks)
    assert mid.role != "splice" and c.web_ratio < 1
    assert m["hole"][1] == pytest.approx(c.hole[1]) and rep["hole"][1] == pytest.approx(c.hole[1])


def test_original_and_revised_columns_data():
    """v0.21.5 (Viraj 2026-12-21): original and revised properties side by side on Section properties."""
    m = _indore().state()["moduli"]
    for n in ("End", "Mid"):
        x = m[n]
        assert x["revised"] is True                      # slender web at E450
        assert x["short_gross"]["A"] > x["short"]["A"]   # gross composite keeps the whole web
        assert x["long_gross"]["I"] > x["long"]["I"]
        assert x["plates_eff"]["Aw"] == pytest.approx(x["effective"]["A"] - x["plates_eff"]["At"] - x["plates"]["Ab"])
    s = Session()                                        # default E350 section with a stocky web: no revision
    for g in s.project.sections.values():
        g.web_d, g.web_t = 1000, 20
    assert not any(v["revised"] for v in s.state()["moduli"].values())
