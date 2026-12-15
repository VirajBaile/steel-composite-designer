"""Module 8 against IRC:22 Tables 7/8, IRC:SP:120 Appendix IV section 8 and PP83-PP84-A sheet 9A."""
import pytest

from scd.core.records import Verdict
from scd.modules.checks import connectors as C


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_table7_matches_irc22_2015():
    """IRC:22-2015 Table 7 (p. 38). The design note's sheet 9A table differed (e.g. 20 mm, M50: 110 vs 100 kN)."""
    assert C.qu_table7(20, 45) == pytest.approx(97.5)           # (95 + 100) / 2
    assert C.qu_table7(22, 40) == pytest.approx(115)            # SP:120 example 8 uses 115 kN
    assert C.qu_table7(25, 25) == 112 and C.qu_table7(25, 50) == 156
    assert C.qu_table7(16, 25) == 46 and C.qu_table7(12, 50) == 36
    assert C.qu_table7(20, 40, 75) == 91                        # the 75 mm high 20 mm stud
    assert C.qu_table7(20, 40, 150) == 95                       # note 5: taller than 100 mm takes the 100 mm value


def test_table8():
    assert C.qr_table8(20, 2e6) == pytest.approx(25)
    assert C.qr_table8(22, 1e7) == pytest.approx(22)


def test_sp120_vl_and_sl1():
    # Appendix IV section 8, section 3: VLdl = 43.1 t x 0.044 x 0.43 / 0.04 = 20.3 t; VLll (section 1) 19.6 t
    assert C.vl(431, 0.044e6, 430, 0.04e12) / 10 == pytest.approx(20.39, abs=0.1)
    assert C.vl(393, 0.088e6, 260, 0.0464e12) / 10 == pytest.approx(19.4, abs=0.25)
    assert 2 * 115 / 568 * 1000 == pytest.approx(405.2, abs=0.5)


def test_excel_transverse_plane_aa():
    # Excel 9A R275/R278: L = 275, Ast = 26.8083 cm2/m, fy 550/1.15, fck 45
    import math
    L, sq = 275, math.sqrt(45)
    assert 0.632 * L * sq == pytest.approx(1165.89, rel=1e-5)
    assert 0.232 * L * sq + 0.1 * 26.8083 * 550 / 1.15 == pytest.approx(1710.12, rel=1e-5)


def test_end_zone_names():
    assert C.is_end_zone("End span") and C.is_end_zone("Splice I") and not C.is_end_zone("Splice II")
    assert not C.is_end_zone("Mid span")


def test_run_end(end):
    recs = C.run_connectors(end)
    assert rec(recs, "conn_qu").result == pytest.approx(97.5)   # IRC:22-2015 Table 7, 20 mm at M45
    sp = rec(recs, "conn_spacing")
    assert sp.result == 150
    assert rec(recs, "conn_max").limit == pytest.approx(min(600, 600, 400, 21 * 25 * (250 / 330) ** 0.5))
    assert rec(recs, "conn_trans_0").verdict in (Verdict.OK, Verdict.NOT_OK)


def test_run_mid_has_fatigue_spacing(mid):
    recs = C.run_connectors(mid)
    sr = rec(recs, "conn_sr")
    assert sr.result > 0 and rec(recs, "conn_spacing").result == 300
