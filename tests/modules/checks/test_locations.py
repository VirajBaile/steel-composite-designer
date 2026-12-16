"""Which checks run where (Viraj, 2026-12-16): flexure and shear only at End and Mid; studs at all four."""
from scd.modules.checks.runner import run_checks
from scd.modules.forces.model import Location, forces_from_dict
from scd.project.model import Project


def test_roles_from_names_and_override():
    assert Location("End span", "End").role == "end"
    assert Location("Mid span", "Mid").role == "mid"
    assert Location("Splice II", "Mid").role == "splice"
    assert Location("Quarter span", "Mid").role == "other"
    assert Location("Section A", "Mid", kind="splice").role == "splice"


def test_checks_run_only_where_they_apply():
    r = run_checks(Project.default())
    at = lambda mk: set(r.results[mk])
    assert at("uls_flexure") == at("uls_shear") == {"End span", "Mid span"}
    assert at("shear_studs") == {"End span", "Splice I", "Splice II", "Mid span"}
    assert at("splice") == at("tension_flange") == {"Splice I", "Splice II"}
    assert at("sls") == at("welds") == at("stiffeners") == {"End span", "Mid span"}
    assert r.roles["Splice I"] == "splice"


def test_kind_round_trips():
    p = Project.default()
    p.forces.locations[0].kind = "mid"
    f = forces_from_dict(p.forces.to_dict())
    assert f.locations[0].kind == "mid"
