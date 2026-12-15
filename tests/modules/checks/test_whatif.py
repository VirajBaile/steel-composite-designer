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
