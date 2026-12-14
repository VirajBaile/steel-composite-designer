from scd.core.records import Verdict
from scd.core.references import is_cited
from scd.modules.checks.runner import ORDER, run_checks
from tests.fixtures.pp83_84a_forces import project


def test_runs_every_module_for_every_location():
    r = run_checks(project())
    assert not r.errors
    for mk in ORDER:
        assert set(r.results[mk]) == {"End span", "Mid span"}
    assert any(x.key == "brg_bearing" for x in r.results["stiffeners"]["End span"])
    assert any(x.key == "defl_ll" for x in r.results["sls"]["Mid span"])


def test_every_check_cites_a_registered_clause():
    r = run_checks(project())
    for mk in ORDER:
        for recs in r.results[mk].values():
            for x in recs:
                if x.verdict in (Verdict.OK, Verdict.NOT_OK) or x.clause:
                    assert x.clause and (is_cited(x.clause) or x.clause.startswith(("IRC:22-2015", "IRC:24-2010"))), x.key


def test_pp83_findings():
    """Everything passes except the mid-span construction stage.

    Excel 6A row 547 checks the mid-span steel girder with the END construction moment (11507 kNm);
    its own Midas sheet gives 16841 kNm at MID (sheet 5 F178), which exceeds the revised steel
    section's LTB strength (known difference)."""
    r = run_checks(project())
    bad = [(s["module"], s["location"]) for s in r.summary() if s["verdict"] == "NOT OK"]
    assert bad == [("uls_flexure", "Mid span")]
    rec = next(x for x in r.results["uls_flexure"]["Mid span"] if x.key == "flex_construction")
    assert rec.result == 16841.2 or abs(rec.result - 16841.25) < 0.1


def test_default_project_runs_with_empty_forces():
    from scd.project.model import Project
    r = run_checks(Project.default())
    assert not r.errors
