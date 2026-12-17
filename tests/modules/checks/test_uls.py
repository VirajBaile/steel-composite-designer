"""Modules 4 and 5 against PP83-PP84-A sheet 6A."""
import pytest

from scd.core.records import Verdict
from scd.modules.checks.inputs import CheckInputs
from scd.modules.checks import formulas as F, uls
from scd.modules.section_properties.stages import steel_rects

from tests.fixtures.pp83_84a import END


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def test_shear_formulas_match_excel_with_excel_depth(end):
    # Excel 6A takes Av on the revised web depth 2193.378 mm; the formulas reproduce its numbers
    d, tw, fyw = 2193.378, end.g.web_t, end.fy_web
    assert F.shear_plastic(d, tw, fyw) / 1.1 / 1e3 == pytest.approx(7598.09, rel=1e-5)
    pc = F.shear_post_critical(d, tw, fyw, end.inp.stiffener_spacing, end.Es, end.nu)
    assert pc["Vcr"] / 1.1 / 1e3 == pytest.approx(4488.15, rel=1e-5)


def test_shear_area_revised_web_option_matches_excel(end):
    assert CheckInputs().shear_revised_web == 0        # full web by default from 2026-12-16 (EN 1993-1-5 cl. 5)
    end.inp.shear_revised_web = 1                       # Excel design note: shear on the revised web
    s = uls.shear_strength(end)
    assert s["d"] == pytest.approx(2193.378, rel=1e-5)
    assert s["Vd"] / 1e3 == pytest.approx(4488.15, rel=1e-5)


def test_shear_area_full_web_option(end):
    # IRC:24 cl. 509.4.1.1: Av = d tw for a welded I-section; IRC:SP:120 example 7.2(B) uses the full web
    end.inp.shear_revised_web = 0
    s = uls.shear_strength(end)
    assert s["d"] == end.g.web_d == 2275
    assert s["Vd_p"] == pytest.approx(F.shear_plastic(2275, end.g.web_t, end.fy_web) / 1.1)
    assert s["Vd"] == pytest.approx(min(s["Vd_p"], s["Vd_cr"]))


def test_shear_checks_end(end):
    recs = uls.run_shear(end)
    r = rec(recs, "shear_uls")
    assert r.result == 2290 and r.limit == pytest.approx(uls.shear_strength(end)["Vd"] / 1e3) and r.verdict is Verdict.OK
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
    # Excel's closed-form Annex I.1 value; the app then limits the web per IRC:22 Fig. 4a (Viraj 2026-12-16)
    assert cs["fig4a"]["Mp_closed"] / 1e6 == pytest.approx(35988.4, rel=1e-5) and cs["Mp"] < cs["fig4a"]["Mp_closed"]


def test_high_shear_semi_compact_uses_elastic_moment(end):
    # IRC:22 cl. 603.3.3.3 (SP:120 C.3.3.3.3): Semi-Compact under high shear, Mdv = Ze fy / gm0
    assert uls.composite_class(end).label == "Semi-Compact"
    end.loc.combos["ULS"][0].Vz = 4000.0
    r = rec(uls.run_flexure(end), "flex_uls")
    Ze = min(end.short.Zbot, end.short.Ztop_girder)
    assert r.limit == pytest.approx(Ze * end.fy_min / 1.1 / 1e6)
    assert "Semi-Compact" in r.note and r.basis


def test_high_shear_plastic_reduction_capped():
    # Plastic/Compact: Mdv = Md - beta (Md - Mfd) <= 1.2 Ze fy / gm0
    h = uls.high_shear(Md=30000, Mfd=20000, V=4000, Vd=4500, Ze_fy_g=20000, semi=False)
    beta = (2 * 4000 / 4500 - 1) ** 2
    assert h["beta"] == pytest.approx(beta)
    assert h["Mdv"] == pytest.approx(min(30000 - beta * 10000, 24000))
    assert uls.high_shear(30000, 20000, 2000, 4500, 20000, False)["Mdv"] == 30000   # V <= 0.6 Vd


def test_hogging_is_a_warning(end):
    end.loc.combos["ULS"][0].My = -5000
    r = rec(uls.run_flexure(end), "flex_uls")
    assert r.verdict is Verdict.WARN


def test_flexure_checks_every_uls_row_not_only_the_largest_moment(end):
    """QA v0.13.10: a second ULS row with a little less moment but high shear governs (IRC:22 cl. 603.3.3.3)."""
    from scd.modules.forces.model import ForceRow
    r0 = end.loc.combos["ULS"][0]
    base = rec(uls.run_flexure(end), "flex_uls")
    end.loc.combos["ULS"].append(ForceRow(name="high shear", My=r0.My * 0.95, Vz=4000.0))
    r = rec(uls.run_flexure(end), "flex_uls")
    assert "high shear" in r.title and r.result / r.limit > base.result / base.limit


def test_construction_checks_every_row(mid):
    end = mid
    from scd.modules.forces.model import ForceRow
    rows = end.loc.combos.setdefault("Construction", [])
    c1, c2 = ForceRow(name="c1", My=9000.0, Vz=100.0), ForceRow(name="c2", My=8800.0, Vz=4400.0)
    ratio = lambda: (lambda r: r.result / r.limit)(rec(uls.run_flexure(end), "flex_construction"))
    rows[:] = [c1]; a = ratio()
    rows[:] = [c2]; b = ratio()
    rows[:] = [c1, c2]
    assert ratio() == pytest.approx(max(a, b))


def test_unused_force_components_are_flagged(end):
    """QA v0.13.10: N, Mx, Vy, Mz entered but not used by the ULS checks must be flagged, not silently ignored."""
    assert not [r for r in uls.run_flexure(end) + uls.run_shear(end) if r.key == "unused_forces"]
    end.loc.combos["ULS"][0].N = 500.0
    end.loc.combos["ULS"][0].Mz = 120.0
    for recs in (uls.run_flexure(end), uls.run_shear(end)):
        w = [r for r in recs if r.key == "unused_forces"]
        assert len(w) == 1 and w[0].verdict is Verdict.WARN and "N" in w[0].note and "Mz" in w[0].note and "510.3" in w[0].clause + w[0].basis


def test_mid_composite_mp_uses_fig4a_by_default():
    """Viraj 2026-12-16: Mid composite Mp with the Fig. 4a web limit. Independent QA got 32,256 kNm with fy 320; with
    the bottom flange as two 25 mm plates (fy 330) it is 32,803 kNm."""
    from scd.project.model import Project
    from scd.modules.checks.context import build_ctx
    p = Project.default()
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    ctx = build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, p.checks)
    cs = uls.composite_strength(ctx)
    assert "fig4a" in cs and cs["Mp"] / 1e6 == pytest.approx(32803, rel=0.002)
    r = rec(uls.run_flexure(ctx), "plastic_mp")
    assert "Fig. 4a" in r.clause and r.result == pytest.approx(cs["Mp"] / 1e6)


def test_ltb_load_at_centroid_by_default():
    """Viraj 2026-12-17 (Indore, vetted): wet concrete at the centroid by default (IRC:SP:120, his Excel);
    ltb_load_top = 1 puts it on the top flange (IRC:24 Annex C, yg = load point to shear centre)."""
    from scd.project.model import Project
    from scd.modules.checks.context import build_ctx
    from scd.modules.checks import formulas as F
    p = Project.default()
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    g = p.sections[loc.section]
    assert p.checks.ltb_load_top == 0
    p.checks.ltb_load_top = 1
    ctx = build_ctx(loc, p.forces, g, p.deck, p.design, p.checks)
    sb = uls.steel_bending(ctx)
    q = F.i_girder_ltb_props(g.top[0].b, g.t_top, g.bottom[0].b, g.t_bottom, g.web_d, g.web_t, ctx.steel.ytop_girder)
    assert sb["ltb"]["yg"] == pytest.approx(q["alpha"] * q["dprime"] + g.t_top / 2)
    p.checks.ltb_load_top = 0
    ctx0 = build_ctx(loc, p.forces, g, p.deck, p.design, p.checks)
    sb0 = uls.steel_bending(ctx0)
    assert sb0["ltb"]["yg"] == pytest.approx(-q["yg"]) and sb0["Mcr"] > sb["Mcr"]   # IRC:24 sign (yg_irc24 = 1)
