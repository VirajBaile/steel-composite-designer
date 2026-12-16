"""Module 6 against PP83-PP84-A sheet 7A."""
import pytest

from scd.core.records import Verdict
from scd.modules.checks import sls


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_stage_stresses_mid_match_excel(mid):
    # Excel 7A rows 182-186, Mid: SW 63.57 + deck 102.16 (steel), SIDL+WC 19.30 (m 15), LL 44.68 (m 7.5)
    r = mid.rows("Rare")[0]
    s = mid.stresses("Rare", r)
    assert s["girder_top"] == pytest.approx(63.5717 + 102.161 + 19.3022 + 44.6787, rel=2e-4)
    assert s["girder_bot"] == pytest.approx(-(38.9987 + 62.6718 + 22.2897 + 76.845), rel=2e-4)
    # slab top: Excel G183 divides the live-load stress by m = 15 instead of 7.5 (known difference),
    # so the app's live-load part is twice Excel's 3.66808
    assert s["deck_top"] == pytest.approx(1.52279 + 2 * 3.66808, rel=2e-4)


def test_shrinkage_formula_matches_excel_with_excel_area(end):
    # Excel 7A G119:G136 uses Ac = 0.495 m2 (slab + deck sheet) and e from the average thickness 237.5 mm.
    end.deck.t = 200.0
    sh = sls.shrinkage_stresses(end)
    assert sh["st"] == pytest.approx(3.4)                       # 0.0002 x 34000 x 0.5
    assert sh["A"] == pytest.approx(108867.6, rel=1e-5)         # long-term composite area
    F, A, e = 1683e3, 108867.6, 1077.1 - 237.5 / 2
    assert F / A + F * e / end.long.Ztop_girder == pytest.approx(29.0251, rel=2e-3)
    assert F / A - F * e / end.long.Zbot == pytest.approx(-6.93526, rel=5e-3)


def test_sls_checks_mid(mid):
    mid.inp.temp_method = 0                                  # the Excel note adds no temperature difference
    recs = sls.run_sls(mid, deflection=True)
    top = rec(recs, "sls_girder_top")
    sh = sls.shrinkage_stresses(mid)
    assert top.result == pytest.approx(229.714 + sh["girder_top"], rel=2e-4)
    assert top.limit == 330.0 and top.verdict is Verdict.OK
    assert rec(recs, "sls_girder_bot").limit == 330.0       # two 25 mm plates as entered (Excel: 320)
    assert rec(recs, "sls_concrete").limit == pytest.approx(21.6)
    assert rec(recs, "defl_ll").limit == pytest.approx(58174 / 800)
    assert rec(recs, "defl_total").verdict in (Verdict.WARN, Verdict.OK)


def test_deflection_override(mid):
    mid.inp.defl_ll = 63.0
    mid.inp.defl_total = 327.0
    recs = sls.run_sls(mid, deflection=True)
    assert rec(recs, "defl_ll").result == 63.0 and rec(recs, "defl_ll").verdict is Verdict.OK
    t = rec(recs, "defl_total")
    assert t.verdict is Verdict.WARN and "precamber" in t.note


def test_no_rare_rows_warns(end):
    end.loc.combos["Rare"] = []
    recs = sls.run_sls(end)
    assert rec(recs, "sls_none").verdict is Verdict.WARN


def test_calculated_temperature_adds_the_worse_case(mid):
    mid.inp.temp_method = 0
    base = rec(sls.run_sls(mid), "sls_girder_top").result
    mid.inp.temp_method = 1
    t = [sls.temperature_stresses(mid, c)["girder_top"] for c in ("heating", "reverse")]
    mid.inp.psi_temp = mid.inp.psi_ll_temp = 1.0                       # full + full
    assert rec(sls.run_sls(mid), "sls_girder_top").result == pytest.approx(max(abs(base + x) for x in t), rel=1e-6)


def test_temperature_combination_factors_are_inputs(mid):
    """Viraj 2026-12-16: SP:120 factors (LL + 0.6 T, or T + 0.75 LL) as inputs."""
    mid.inp.temp_method = 1
    full = rec(sls.run_sls(mid), "sls_girder_top").result
    mid.inp.psi_temp = mid.inp.psi_ll_temp = 1.0
    assert rec(sls.run_sls(mid), "sls_girder_top").result >= full - 1e-9      # full + full is never less severe


def test_temperature_never_relieves_a_level(mid):
    """Device QA v0.17.4: a rare combination without temperature is also checked."""
    mid.inp.temp_method = 0
    no_t = {k: rec(sls.run_sls(mid), f"sls_{k}").result for k in ("girder_top", "girder_bot")}
    mid.inp.temp_method = 1
    recs = sls.run_sls(mid)
    for k in no_t:
        assert rec(recs, f"sls_{k}").result >= no_t[k] - 1e-9
    assert "Governing rare combination" in rec(recs, "sls_girder_bot").note
