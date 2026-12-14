"""Modules 4 and 5 against PP83-PP84-A sheet 6A."""
import pytest

from scd.core.records import Verdict
from scd.modules.checks import formulas as F, uls
from scd.modules.section_properties.stages import steel_rects

from tests.fixtures.pp83_84a import END


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_shear_end_matches_excel(end):
    s = uls.shear_strength(end)
    assert s["d"] == pytest.approx(2193.378, rel=1e-5)
    assert s["Vd_p"] / 1e3 == pytest.approx(7598.09, rel=1e-5)
    assert s["Vd_cr"] / 1e3 == pytest.approx(4488.15, rel=1e-5)
    assert s["Vd"] / 1e3 == pytest.approx(4488.15, rel=1e-5)


def test_shear_checks_end(end):
    recs = uls.run_shear(end)
    r = rec(recs, "shear_uls")
    assert r.result == 2290 and r.limit == pytest.approx(4488.15, rel=1e-5) and r.verdict is Verdict.OK
    c = rec(recs, "shear_construction")
    assert c.result == pytest.approx(1172.1, rel=1e-6)


def test_steel_md_gross_matches_excel():
    # Excel uses the gross End section: Ze 5.52811e7 -> Md = beta_b Zp fy / gm0 = Ze fy / gm0 = 15783.1 kNm.
    # Its Zp (58087500, sheet 3A U145) leaves out the bottom flange; the true gross Zp is 65815625.
    # For a Semi-Compact section beta_b Zp = Ze, so Md is unaffected (known difference).
    Zp = F.plastic_modulus(steel_rects(END, None))
    assert Zp == pytest.approx(65815625, rel=1e-6)
    # Excel H207 = MIN(bb Zp fy/gm0, bb Ze fy/gm0): bb is applied to Ze too and the 1.2 is dropped,
    # so Excel gives 15783.1 where the code (509.2.1.2) gives bb Zp fy/gm0 = Ze fy/gm0 = 16584.3 (known difference)
    bb = 5.52811e7 / 58087500
    assert min(bb * 58087500, bb * 5.52811e7) * 330 / 1.1 / 1e6 == pytest.approx(15783.1, rel=1e-5)
    assert 5.52811e7 * 330 / 1.1 / 1e6 == pytest.approx(16584.3, rel=1e-5)


def test_steel_md_revised_end(end):
    sb = uls.steel_bending(end)
    # app: revised section (ineffective web removed), Ze = Ztop = 5.17667e7 (Excel H234)
    assert sb["Ze"] == pytest.approx(5.17667e7, rel=1e-5)
    assert sb["Md"] / 1e6 == pytest.approx(5.17667e7 * 330 / 1.1 / 1e6, rel=1e-5)
    assert sb["chi_LT"] <= 1.0


def test_construction_check_end(end):
    recs = uls.run_flexure(end)
    r = rec(recs, "flex_construction")
    assert r.result == pytest.approx(11507.4, rel=1e-5)
    assert r.verdict is Verdict.OK


def test_composite_mp_end_matches_excel(end):
    cs = uls.composite_strength(end)
    assert cs["case"] == 3
    assert cs["xu"] == pytest.approx(843.689, rel=1e-5)
    assert cs["Mp"] / 1e6 == pytest.approx(27819.9, rel=1e-5)
    r = rec(uls.run_flexure(end), "flex_uls")
    assert r.result == 20982 and r.limit == pytest.approx(27819.9, rel=1e-5) and r.verdict is Verdict.OK


def test_composite_mp_mid_matches_excel_with_fy330(mid):
    mid.fy_top = mid.fy_web = mid.fy_bot = 330.0     # Excel uses one fy = 330; app takes 320 for the 50 mm plate
    cs = uls.composite_strength(mid)
    assert cs["xu"] == pytest.approx(1312.44, rel=1e-5)
    assert cs["Mp"] / 1e6 == pytest.approx(35988.4, rel=1e-5)


def test_high_shear_reduces_md(end):
    end.loc.combos["ULS"][0].Vz = 4000.0
    r = rec(uls.run_flexure(end), "flex_uls")
    assert r.limit < 27819.9 and "β" in r.note


def test_hogging_is_a_warning(end):
    end.loc.combos["ULS"][0].My = -5000
    r = rec(uls.run_flexure(end), "flex_uls")
    assert r.verdict is Verdict.WARN
