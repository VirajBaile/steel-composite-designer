from scd.core.records import Verdict
from scd.core.references import is_cited
from scd.modules.checks.runner import ORDER, run_checks
from tests.fixtures.pp83_84a_forces import project


def test_runs_every_module_for_every_location():
    r = run_checks(project())
    assert not r.errors
    for mk in ORDER[:7]:
        assert set(r.results[mk]) == {"End span", "Mid span"}
    for mk in ("splice", "tension_flange"):
        assert r.results[mk] == {}          # no location named 'Splice' in this project
    assert set(r.results["cross_girder"]) == {"End cross girder"}
    assert set(r.results["bracing"]) == {"Intermediate cross frame"}
    assert set(r.results["seismic_stopper"]) == {"Longitudinal stoppers", "Transverse stoppers"}
    assert any(x.key == "brg_bearing" for x in r.results["stiffeners"]["End span"])
    assert any(x.key == "defl_ll" for x in r.results["sls"]["Mid span"])


def test_every_check_cites_a_registered_clause():
    r = run_checks(project())
    for mk in ORDER:
        for recs in r.results[mk].values():
            for x in recs:
                assert is_cited(x.clause), (x.key, x.clause)


def test_pp83_findings():
    """Everything passes except the mid-span construction stage and the seismic stoppers (limit state with γ = 1.5
    on the seismic force; the design note works in permissible stresses, known differences 41-42).

    Excel 6A row 547 checks the mid-span steel girder with the END construction moment (11507 kNm);
    its own Midas sheet gives 16841 kNm at MID (sheet 5 F178), which exceeds the revised steel
    section's strength: 1.02 with lambda_LT < 0.4 (IRC:24 cl. 509.2.2(c)) (known difference 11)."""
    r = run_checks(project())
    bad = [(s["module"], s["location"]) for s in r.summary() if s["verdict"] == "NOT OK"]
    assert bad == [("uls_flexure", "Mid span"), ("seismic_stopper", "Longitudinal stoppers"),
                   ("seismic_stopper", "Transverse stoppers")]
    rec = next(x for x in r.results["uls_flexure"]["Mid span"] if x.key == "flex_construction")
    assert rec.result == 16841.2 or abs(rec.result - 16841.25) < 0.1


def test_default_project_runs_with_empty_forces():
    from scd.project.model import Project
    r = run_checks(Project.default())
    assert not r.errors
