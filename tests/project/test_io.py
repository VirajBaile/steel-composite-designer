import json
import pytest
from scd.project.io import ProjectFileError, load, save
from pathlib import Path

from scd.modules.design_data.model import DesignData
from scd.project.model import Project, ProjectInfo
from tests.fixtures.pp83_84a import MID, END, DECK

V1 = Path(__file__).parents[1] / "fixtures" / "pp83_84a_schema1.sbd"


def _pp83():
    return Project(info=ProjectInfo(project="Ahmedabad ROB-3", structure="PP83-PP84"),
                   sections={"End": END, "Mid": MID}, design=DesignData(), girder="inner")


def test_roundtrip(tmp_path):
    p = _pp83()
    f = tmp_path / "pp83.sbd"
    save(p, f)
    assert load(f) == p


def test_file_header(tmp_path):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    assert d["schema"] == 5 and d["app"] == "Steel Composite Designer"


def test_unknown_keys_ignored_and_missing_info_defaulted(tmp_path):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    d["something_new"] = 1
    d["sections"]["Mid"]["colour"] = "red"
    del d["info"]
    f.write_text(json.dumps(d))
    p = load(f)
    assert p.info == ProjectInfo() and p.sections["Mid"] == MID


def test_newer_schema_refused(tmp_path):
    f = tmp_path / "a.sbd"
    f.write_text(json.dumps({"schema": 99}))
    with pytest.raises(ProjectFileError, match="newer version"):
        load(f)


def test_bad_json_refused(tmp_path):
    f = tmp_path / "bad.sbd"
    f.write_text("{not json")
    with pytest.raises(ProjectFileError, match="bad.sbd"):
        load(f)


def test_default_project_has_end_and_mid():
    assert list(Project.default().sections) == ["End", "Mid"]


@pytest.mark.parametrize("patch", [{"m_short": None}, {"m_short": "abc"}, {"n_girders": True}])
def test_wrong_types_refused(tmp_path, patch):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    d["design"].update(patch)
    f.write_text(json.dumps(d))
    with pytest.raises(ProjectFileError):
        load(f)


def test_numeric_strings_converted(tmp_path):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    d["sections"]["Mid"]["web_d"] = "2275"
    f.write_text(json.dumps(d))
    assert load(f).sections["Mid"].web_d == 2275.0


def test_deck_and_ratios_come_from_design_data():
    p = _pp83()
    assert p.deck == DECK and (p.m_short, p.m_long) == (7.5, 15)
    p.girder = "outer"
    assert p.deck.b_eff == 2625


def test_schema1_file_migrates():
    p = load(V1)
    assert p.deck == DECK and (p.m_short, p.m_long) == (7.5, 15)
    assert p.design.span_eff == 57045 and p.design.spacing == 2250
    assert p.design.b_eff_override == 0  # 2250 equals the IRC:22 value, so no override


def test_schema1_nonstandard_deck_kept_as_override(tmp_path):
    d = json.loads(V1.read_text())
    d["deck"]["b_eff"], d["deck"]["fck"], d["span_eff"] = 1800, 40, 0
    f = tmp_path / "old.sbd"
    f.write_text(json.dumps(d))
    p = load(f)
    assert p.deck.b_eff == 1800 and p.design.concrete_grade == "M40"
    assert p.design.span_eff == DesignData().span_eff   # 0 meant "not given"


def test_bad_girder_position_refused(tmp_path):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    d["girder"] = "middle"
    f.write_text(json.dumps(d))
    with pytest.raises(ProjectFileError):
        load(f)


def test_check_inputs_round_trip(tmp_path):
    from scd.project import io as _io
    from scd.project.model import Project
    p = Project.default()
    p.checks.stud_dia = 22.0
    p.checks.studs_per_row = 4
    f = tmp_path / "c.sbd"
    _io.save(p, f)
    q = _io.load(f)
    assert q.checks.stud_dia == 22.0 and q.checks.studs_per_row == 4 and isinstance(q.checks.studs_per_row, int)


def test_layout_round_trips_and_old_files_get_the_drawing_layout(tmp_path):
    from scd.project.io import load, save
    from scd.project.model import Project
    p = Project.default()
    p.layout.splices = [15000.0, 30000.0]
    p.layout.alignment, p.layout.radius = "curved", 350000.0
    save(p, tmp_path / "a.sbd")
    q = load(tmp_path / "a.sbd")
    assert q.layout == p.layout
    import json
    d = json.loads((tmp_path / "a.sbd").read_text())
    d.pop("layout"); d["schema"] = 4
    d["sections"] = {"Support": d["sections"]["End"], "Centre": d["sections"]["Mid"]}
    for loc in d["forces"]["locations"]:
        loc["section"] = "Support"
    (tmp_path / "b.sbd").write_text(json.dumps(d))
    r = load(tmp_path / "b.sbd")
    assert [z.section for z in r.layout.zones] == ["Support", "Centre", "Support"]


def test_file_saved_before_grade_sync_takes_design_grade(tmp_path):
    """Viraj's Indore.sbd (2026-12-17): Materials E450, sections still E350 (saved before v0.19.1)."""
    from scd.project import io
    from scd.project.model import Project
    p = Project.default()
    p.design.steel_grade = "E450"                     # sections stay E350, as an older file
    f = tmp_path / "old.sbd"
    io.save(p, f)
    q = io.load(f)
    assert {g.grade for g in q.sections.values()} == {"E450"}


def test_sections_with_their_own_mixed_grades_are_kept(tmp_path):
    from scd.project import io
    from scd.project.model import Project
    p = Project.default()
    p.design.steel_grade = "E450"
    names = list(p.sections)
    p.sections[names[0]].grade = "E410"                # deliberately mixed: user's own choice
    f = tmp_path / "mixed.sbd"
    io.save(p, f)
    q = io.load(f)
    assert q.sections[names[0]].grade == "E410" and q.sections[names[1]].grade == "E350"


def test_file_from_before_v0194_moves_ltb_load_to_centroid(tmp_path):
    """Viraj 2026-12-17: Indore.sbd kept the old top-flange default (1) after the centroid became the default."""
    import json
    from scd.project import io
    from scd.project.model import Project
    p = Project.default()
    p.checks.ltb_load_top = 1
    f = tmp_path / "old.sbd"
    io.save(p, f)
    d = json.loads(f.read_text())
    d.pop("app_version", None)                         # files saved before v0.19.4 carry no app version
    f.write_text(json.dumps(d))
    assert io.load(f).checks.ltb_load_top == 0
    io.save(p, f)                                      # a new file keeps the user's own choice
    assert io.load(f).checks.ltb_load_top == 1
