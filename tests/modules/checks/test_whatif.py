from scd.app.session import Session
from scd.modules.checks import whatif
from scd.modules.checks.runner import run_checks
from scd.modules.checks.splice import flange_plates


def _example():
    s = Session()
    s.open_example()
    return s.project


def test_plate_widths_follow_the_bolt_layout_and_match_the_design_note():
    p = _example()
    i = p.checks
    assert flange_plates(i, 1, "top", 20)["wo"] == 600 and flange_plates(i, 1, "top", 20)["wi"] == 280
    assert flange_plates(i, 2, "bot", 20)["wo"] == 710 and flange_plates(i, 2, "bot", 20)["wi"] == 335
    i.s2_bot_wo = 700.0                                            # typed width overrides
    assert flange_plates(i, 2, "bot", 20)["wo"] == 700


def test_web_splice_failure_is_explained_and_fixed_by_an_option():
    p = _example()
    rec = next(r for r in run_checks(p).results["splice"]["Splice II"] if r.verdict.value == "NOT OK")
    assert "corner bolt" in whatif.explain(rec)
    opts = whatif.options(p, "splice", "Splice II")
    best = opts[0]
    assert best["passes"] and best["id"].startswith("s2_web")
    assert whatif.apply(p, "splice", "Splice II", best["id"])
    assert not any(r.verdict.value == "NOT OK" for r in run_checks(p).results["splice"]["Splice II"])


def test_apply_all_takes_the_largest_step_of_each_input_once():
    """Viraj v0.17: one 'Apply all' next to the single Apply buttons."""
    p = _example()
    sec = next(l.section for l in p.forces.locations if l.name == "Mid span")
    t0, b0 = p.sections[sec].bottom[0].t, p.sections[sec].top[0].b
    done = whatif.apply_all(p, "uls_flexure", "Mid span", ["bot_t+5", "bot_t+10", "top_b+100"])
    assert "bot_t+10" in done and "bot_t+5" not in done              # +10 supersedes +5, never +15
    assert p.sections[sec].bottom[0].t == t0 + 10
    assert p.sections[sec].top[0].b == b0 + 100


def test_apply_all_touches_only_the_listed_changes():
    """Device QA v0.17.0: at Splice I the button also changed the bolt size, rows and cover plates."""
    p = _example()
    listed = {o["id"] for o in whatif.options(p, "splice", "Splice I")}
    bolt0 = p.checks.bolt_d
    done = whatif.apply_all(p, "splice", "Splice I")
    assert set(done) <= listed
    if "bolt_d+" not in listed:
        assert p.checks.bolt_d == bolt0
