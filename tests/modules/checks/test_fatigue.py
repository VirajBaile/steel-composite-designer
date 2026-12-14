"""Module 7 against IRC:SP:120 example 7.3 and PP83-PP84-A sheet 8A."""
import pytest

from scd.core.records import Verdict
from scd.modules.checks import fatigue, formulas as F


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_sp120_low_fatigue_limit():
    df = 1458e6 / 4.55e7
    assert df == pytest.approx(32.04, abs=0.01)
    assert 5e6 * (21.6 / df) ** 3 == pytest.approx(1.53e6, rel=5e-3)
    assert 1.0 * F.fatigue_normal_strength(92, 2e6) / 1.25 == pytest.approx(99.89, abs=0.01)


def test_mid_fatigue_uses_short_term_section(mid):
    recs = fatigue.run_fatigue(mid)
    n = rec(recs, "fat_normal")
    assert n.result == pytest.approx(3200.673238e6 / mid.short.Zbot, rel=1e-9)
    assert n.limit == pytest.approx(99.8906, rel=1e-5)        # Excel 8A H99
    assert n.verdict is Verdict.OK
    s = rec(recs, "fat_shear")
    assert s.limit == pytest.approx(88.4028, rel=1e-5)          # Excel 8A H117


def test_excel_stress_range_with_excel_modulus():
    # Excel 8A divides by the End section's long-term Zbot 7.20226e7 -> 44.44 MPa (known difference)
    assert 3200.673238e6 / 7.20226e7 == pytest.approx(44.4399, rel=1e-5)


def test_fatigue_range_from_two_rows(mid):
    from scd.modules.forces.model import ForceRow
    mid.loc.combos["Fatigue"] = [ForceRow("max", My=3000, Vz=200), ForceRow("min", My=-500, Vz=-100)]
    r = fatigue.ranges(mid)
    assert r["dM"] == 3500 and r["dV"] == 300


def test_no_fatigue_rows(end):
    end.loc.combos["Fatigue"] = []
    assert rec(fatigue.run_fatigue(end), "fat_none").verdict is Verdict.WARN
