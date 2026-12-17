"""Clause coverage of modules 1 to 5 (Viraj, 2026-12-16): every essential IRC:22-2015 provision is either checked
or stated, never silently skipped. Section sizes are inputs; these tests are about the clauses, not about passing."""
import dataclasses

import pytest

from scd.core.records import Verdict
from scd.modules.checks import uls
from scd.modules.design_data.calcs import run_design_data
from scd.modules.design_data.layout import Layout
from scd.modules.design_data.model import DesignData
from scd.modules.checks.context import build_ctx
from scd.modules.checks.inputs import CheckInputs


def ctx_for(p, name):
    loc = next(l for l in p.forces.locations if l.name == name)
    return build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, CheckInputs())


def rec(recs, key):
    return next(r for r in recs if r.key == key)


def keys(recs):
    return {r.key for r in recs}


# ---------------------------------------------------------------- Module 1: design data
def test_modular_ratio_short_term_cl_604_3():
    """IRC:22 cl. 604.3: m = Es/Ecm >= 7.5 for short-term loads."""
    r = rec(run_design_data(DesignData(), 600).records, "m_short_code")
    assert r.limit == pytest.approx(7.5)                  # Es/Ecm = 200000/34000 = 5.88 -> 7.5
    assert r.verdict is Verdict.OK and "604.3" in r.clause
    r = rec(run_design_data(DesignData(m_short=6.0), 600).records, "m_short_code")
    assert r.verdict is Verdict.WARN


def test_modular_ratio_long_term_cl_604_3():
    """IRC:22 cl. 604.3: m = Es/(Kc Ecm) >= 15 for permanent loads, Kc = 0.5."""
    r = rec(run_design_data(DesignData(Ecm=10000.0), 600).records, "m_long_code")
    assert r.limit == pytest.approx(40.0)                 # 200000/(0.5 x 10000)
    assert r.verdict is Verdict.WARN                      # typed 15 < 40
    assert rec(run_design_data(DesignData(), 600).records, "m_long_code").verdict is Verdict.OK


def test_minimum_concrete_grade_m25_annex_iii_2():
    assert rec(run_design_data(DesignData(), 600).records, "concrete_min").verdict is Verdict.OK
    r = rec(run_design_data(DesignData(concrete_grade="M20", Ecm=29000.0), 600).records, "concrete_min")
    assert r.verdict is Verdict.NOT_OK and "III.2" in r.clause


def test_ecm_aggregate_factor_table_iii_1():
    """Table III.1 note: Ecm x 0.9 limestone, 0.7 sandstone, 1.2 basalt (1.0 quartzite/granite)."""
    r = rec(run_design_data(DesignData(aggregate="basalt"), 600).records, "Ecm_aggregate")
    assert r.result == pytest.approx(34000 * 1.2)
    assert "differs" in r.note                            # typed Ecm 34 000 is not the basalt value
    r = rec(run_design_data(DesignData(), 600).records, "Ecm_aggregate")
    assert r.result == pytest.approx(34000) and "differs" not in r.note


def test_new_text_fields_validate():
    assert DesignData(construction="propped").validate() == []
    assert DesignData(construction="shored").validate()
    assert DesignData(aggregate="chalk").validate()


def test_construction_method_is_stated():
    r = rec(run_design_data(DesignData(), 600).records, "construction_method")
    assert "604.1.1" in r.clause and "Un-propped" in r.note


def test_continuous_effective_spans_cl_603_2_2():
    """IRC:22 cl. 603.2.2: Lo = 0.8 L1 outer span, 0.7 L2 inner span, 0.25 (L1 + L2) over a support."""
    lay = Layout(span_type="continuous", spans=[40000.0, 50000.0, 40000.0])
    assert lay.effective_spans() == [("Span 1", 32000.0), ("Support 2", 22500.0), ("Span 2", 35000.0),
                                     ("Support 3", 22500.0), ("Span 3", 32000.0)]
    r = rec(run_design_data(DesignData(), 600, lay).records, "lo_continuous")
    assert "603.2.2" in r.clause and "35.000" in r.note
    assert "lo_continuous" not in keys(run_design_data(DesignData(), 600, Layout()).records)


# ---------------------------------------------------------------- Modules 4 and 5
def test_propped_construction_skips_steel_stage(proj):
    """IRC:22 cl. 601.1 / 604.1.1: with props the steel girder is not stressed by the wet concrete; every
    permanent load acts on the composite section (long-term)."""
    un = ctx_for(proj, "Mid span")
    row = un.rows("ULS")[0]
    s_un = un.split("ULS", row)
    proj.design = dataclasses.replace(proj.design, construction="propped")
    pr = ctx_for(proj, "Mid span")
    s_pr = pr.split("ULS", row)
    assert s_pr["steel"] == 0 and s_pr["long"] == pytest.approx(s_un["long"] + s_un["steel"])
    for recs in (uls.run_flexure(pr), uls.run_shear(pr)):
        c = [r for r in recs if r.key in ("flex_construction", "shear_construction")]
        assert c and all(r.verdict is Verdict.INFO and "propped" in r.note.lower() for r in c)


def test_hybrid_factor_and_shear_connection_are_stated(end):
    recs = uls.run_flexure(end)
    rh = rec(recs, "hybrid_rh")
    assert rh.result == 1.0 and "I.4" in rh.clause
    sc = rec(recs, "shear_connection")
    assert "I.1.2" in sc.clause and "606.4.1.1" in sc.note


def test_shear_buckling_note_67_epsilon(end):
    """Table 2 note c: webs with d/tw > 67 e are checked for shear buckling."""
    r = rec(uls.run_shear(end), "shear_buckling")
    assert "67ε" in r.note and "Table 2" in r.note


def test_slender_top_flange_width_deducted_amd1_603_1_1():
    """IRC:22 Amendment 1 (2017) cl. 603.1.1: a Class 4 element is designed as Semi-Compact after deducting the
    compression width beyond the semi-compact limit. Construction stage: a 900 x 25 top flange at Mid must not
    use its full width (device QA 2026-12-16: about 11 800 kNm, not 19 914)."""
    from scd.materials.is2062 import epsilon, fy
    from scd.modules.section_properties.geometry import Plate
    from scd.project.model import Project
    p = Project.default()
    loc = next(l for l in p.forces.locations if l.name == "Mid span")
    g = p.sections[loc.section]
    p.checks.ltb_load_top = 1                    # the device figure was taken with the load on the top flange
    p.checks.L_LT, p.checks.llt_12 = 5104.0, 1   # and LLT = 1.2 x 5 104
    mk = lambda: build_ctx(loc, p.forces, g, p.deck, p.design, p.checks)
    g.top = [Plate(900.0, 25.0)]
    ctx = mk()
    sb = uls.steel_bending(ctx)
    eps = epsilon(fy(g.grade, 25.0))
    assert sb["flange_trim"]["b_eff"] == pytest.approx(g.web_t + 2 * 13.6 * eps * 25.0)
    assert sb["Md_LT"] / 1e6 == pytest.approx(11800, rel=0.01)       # independent check on the device: ~11 800 kNm
    r = rec(uls.run_flexure(ctx), "steel_md")
    assert "603.1.1" in r.clause and "deduct" in r.note.lower()
    # a flange inside the semi-compact limit is not touched
    g.top = [Plate(600.0, 32.0)]
    assert uls.steel_bending(mk())["flange_trim"] is None


def test_continuous_and_curved_are_flagged_not_designed():
    """Device QA 2026-12-16: until hogging and curvature are designed, say so instead of designing as straight/simple."""
    lay = Layout(span_type="continuous", spans=[40000.0, 50000.0])
    w = rec(run_design_data(DesignData(), 600, lay).records, "not_designed")
    assert w.verdict is Verdict.WARN and "hogging" in w.note.lower()
    lay = Layout(alignment="curved", radius=300000.0)
    w = rec(run_design_data(DesignData(), 600, lay).records, "not_designed")
    assert w.verdict is Verdict.WARN and "curv" in w.note.lower()
    assert "not_designed" not in keys(run_design_data(DesignData(), 600, Layout()).records)


# ---------------------------------------------------------------- Table 2 web "generally": r1 switch (Viraj 2026-12-16)
def test_web_limits_with_r1():
    """IRC:24 Table 2: 84e/(1+r1) [>= 42e if r1 > 0]; 105e/(1+r1) if r1 < 0 else 105e/(1+1.5 r1) >= 42e;
    126e/(1+2 r2) >= 42e."""
    from scd.modules.section_properties.classification import web_limits
    assert web_limits(0.0, 0.0) == (84.0, 105.0, 126.0)
    assert web_limits(0.2, 0.2) == pytest.approx((84 / 1.2, 105 / 1.3, 126 / 1.4))
    assert web_limits(-0.2, -0.2) == pytest.approx((84 / 0.8, 105 / 0.8, 126 / 0.6))
    assert web_limits(2.0, 2.0) == (42.0, 42.0, 42.0)


def test_r1_default_is_axial_and_bending_is_an_option():
    from scd.modules.section_properties.classification import web_r1
    from scd.modules.section_properties.effective_web import effective_web_hole
    from scd.modules.section_properties.geometry import Plate
    from scd.modules.section_properties.stages import steel_props
    from scd.project.model import Project
    p = Project.default()
    assert p.design.web_r1 == "axial"
    assert DesignData(web_r1="bending").validate() == [] and DesignData(web_r1="x").validate()
    g = p.sections["Mid"]
    yt = steel_props(g).ytop_girder
    r1 = web_r1(g, "bending")
    Dc = yt - g.t_top
    assert r1 == pytest.approx((1 - (g.web_d - Dc) / Dc) / 2) and web_r1(g, "axial") == 0.0
    g.web_t = 21.0           # device QA: 21 mm web stops the web reduction with the mid-depth limits
    yt = steel_props(g).ytop_girder
    assert effective_web_hole(g, yt, "amd1", "axial") is None
    assert effective_web_hole(g, yt, "amd1", "bending") is not None


def test_not_designed_note_keeps_clause_case():
    lay = Layout(span_type="continuous", spans=[40000.0, 50000.0])
    w = rec(run_design_data(DesignData(), 600, lay).records, "not_designed")
    assert "Annex I.3" in w.note and w.note[0].isupper()
