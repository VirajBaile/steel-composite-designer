"""Modules 11 to 15 against the PP83-PP84-A design note (sheets 12A, 13A, 14, 15, 16)."""
import pytest

from tests.fixtures.pp83_84a_forces import example_project
from scd.core.references import is_cited
from scd.modules.checks.bolts import bolt_values, reductions
from scd.modules.checks.bracing import angle_props, forces as bracing_forces
from scd.modules.checks.context import build_ctx
from scd.modules.checks.cross_girder import cases, run_cross_girder
from scd.modules.checks.runner import run_checks
from scd.modules.checks.splice import run_splice, splice_set
from scd.modules.checks.stopper import seismic_force
from scd.modules.checks.tension_flange import net_flange


def _ctx(p, name):
    loc = next(l for l in p.forces.locations if l.name == name)
    return build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)


def test_hsfg_bolt_values_match_design_note():
    p = example_project()
    bv = bolt_values(p.checks, 24, 25, 40, 65, 490)
    assert bv["Fo"] == pytest.approx(247.005, rel=2e-3)      # 12A H169 (Anb 353 from the IRC:24 table)
    assert bv["Vdsf"] == pytest.approx(157.185, rel=2e-3)    # 12A H173
    assert bv["Vdsb"] == pytest.approx(371.93, rel=2e-3)     # 12A H210
    assert bv["do"] == 25.5


def test_long_joint_and_grip_reductions():
    r = reductions(24, 455, 65, 0)
    assert r["blj"] == pytest.approx(1.075 - 455 / 4800)
    assert r["blg"] == 1.0 and r["bpk"] == 1.0
    assert reductions(24, 300, 65, 0)["blj"] == 1.0          # lj ≤ 15 d
    assert reductions(24, 2000, 65, 0)["blj"] == 0.75        # floor
    assert reductions(24, 455, 65, 0, uniform=True)["blj"] == 1.0


def test_splice_plate_areas_match_design_note():
    p = example_project()
    recs = {r.key: r for r in run_splice(_ctx(p, "Splice I"), 1)}
    assert recs["sp_top_area"].result == pytest.approx(15750) and recs["sp_top_area"].limit == pytest.approx(18560)
    assert recs["sp_bottom_area"].result == pytest.approx(21000) and recs["sp_bottom_area"].limit == pytest.approx(23200)
    recs2 = {r.key: r for r in run_splice(_ctx(p, "Splice II"), 2)}
    assert recs2["sp_bottom_area"].limit == pytest.approx(44160)     # 12A H419
    assert recs2["sp_web_area"].limit == pytest.approx(60160)        # 12A H684


def test_splice_sets_follow_location_order():
    assert splice_set(0) == 1 and splice_set(1) == 2 and splice_set(3) == 2


def test_tension_flange_ratio_uses_fy_over_fu():
    p = example_project()
    n = net_flange(_ctx(p, "Splice I"), 1, "bottom")
    assert n["Anf"] == pytest.approx(20000 - 6 * 25.5 * 25)
    assert n["limit"] == pytest.approx(330 / 490 * 1.25 / 1.1 / 0.9)
    assert n["reduce"] and n["Aef"] == pytest.approx(n["Anf"] / n["limit"])


def test_cross_girder_matches_sheet_14():
    p = example_project()
    (_, Ms, Vs, _), (_, Mj, Vj, _) = cases(p.checks)
    assert (Ms, Vs) == (pytest.approx(626.1), pytest.approx(282.75))      # 14 C204, D204
    assert (Mj, Vj) == (pytest.approx(2246.55), pytest.approx(1739.85))   # 14 E204, F204
    recs = {r.key: r for r in run_cross_girder(p.checks, p.design, "E350")}
    assert recs["cg_vd"].result == pytest.approx(4623.22, rel=1e-4)      # 14 H192


def test_bracing_wind_and_angle():
    p = example_project()
    f = bracing_forces(p.checks, 15000, 330)
    assert f["wind"] == pytest.approx(103.881, rel=1e-4)                  # 15 H63
    assert f["restraint"] == pytest.approx(0.025 * 15000 * 330 / 1.1 / 1e3)
    a = angle_props(100, 10)
    assert a["A"] == 1900 and a["I"] == pytest.approx(1.77e6, rel=0.02)   # IS 808 ISA 100x100x10: 1903, 1.77e6


def test_seismic_force_matches_sheet_16():
    p = example_project()
    s = seismic_force(p.checks)
    assert s["Ah"] == pytest.approx(0.3)
    assert s["long"] == pytest.approx(6332.31, rel=1e-5) and s["trans"] == pytest.approx(6531.75, rel=1e-5)


def test_all_new_records_cite_and_justify():
    r = run_checks(example_project())
    assert not r.errors
    for mk in ("splice", "tension_flange", "cross_girder", "bracing", "seismic_stopper"):
        assert r.results[mk], mk
        for recs in r.results[mk].values():
            for x in recs:
                assert is_cited(x.clause), (mk, x.key, x.clause)
                assert len(x.basis) >= 40, (mk, x.key)
    assert set(r.results["splice"]) == {"Splice I", "Splice II"}
    assert r.components == ["End cross girder", "Intermediate cross frame", "Longitudinal stoppers", "Transverse stoppers"]
