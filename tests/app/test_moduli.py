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
