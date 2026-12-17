"""Every design-check step cites a registered clause and says why it applies (v0.7.0 codal alignment)."""
from scd.core.references import is_cited
from scd.modules.checks.runner import run_checks

from tests.fixtures.pp83_84a_forces import example_project, project


def _records():
    p = example_project(project())
    p.forces.locations[0].combos["Frequent"] = list(p.forces.locations[0].combos["Rare"])
    p.forces.locations[0].combos["Quasi"] = list(p.forces.locations[0].combos["Rare"][:1])
    r = run_checks(p)
    return [(m, loc, rec) for m, locs in r.results.items() for loc, recs in locs.items() for rec in recs]


def test_every_check_step_has_a_registered_clause():
    bad = [(m, loc, rec.key, rec.clause) for m, loc, rec in _records() if not is_cited(rec.clause)]
    assert bad == []


def test_every_check_step_has_a_justification():
    bad = [(m, loc, rec.key) for m, loc, rec in _records() if len(rec.basis) < 40]
    assert bad == []


def test_empty_and_hogging_records_also_cite_and_justify():
    from scd.project.model import Project
    p = example_project(project())
    loc = p.forces.locations[0]
    loc.combos["ULS"][0].My = -5000
    loc.combos["Rare"] = []
    loc.cases = {k: type(x)(x.name) for k, x in loc.cases.items()}
    loc.combos["Fatigue"] = []
    r = run_checks(p)
    recs = [x for locs in r.results.values() for x in locs.get(loc.name, [])]
    keys = {x.key for x in recs}
    assert {"sls_none", "fat_none", "flex_uls"} <= keys
    for x in recs:
        assert is_cited(x.clause) and len(x.basis) >= 40, x.key
