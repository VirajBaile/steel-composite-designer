import json
import pytest
from scd.project.io import ProjectFileError, load, save
from scd.project.model import Project, ProjectInfo
from tests.fixtures.pp83_84a import MID, END, DECK


def _pp83():
    return Project(info=ProjectInfo(project="Ahmedabad ROB-3", structure="PP83-PP84"),
                   sections={"End": END, "Mid": MID}, deck=DECK, m_short=7.5, m_long=15,
                   span_eff=57045, girder_spacing=2250)


def test_roundtrip(tmp_path):
    p = _pp83()
    f = tmp_path / "pp83.sbd"
    save(p, f)
    assert load(f) == p


def test_file_header(tmp_path):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    assert d["schema"] == 1 and d["app"] == "Steel Composite Designer"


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
    f.write_text(json.dumps({"schema": 2}))
    with pytest.raises(ProjectFileError, match="newer version"):
        load(f)


def test_bad_json_refused(tmp_path):
    f = tmp_path / "bad.sbd"
    f.write_text("{not json")
    with pytest.raises(ProjectFileError, match="bad.sbd"):
        load(f)


def test_default_project_has_end_and_mid():
    assert list(Project.default().sections) == ["End", "Mid"]


@pytest.mark.parametrize("patch", [{"m_short": None}, {"m_short": "abc"}])
def test_wrong_types_refused(tmp_path, patch):
    f = tmp_path / "a.sbd"
    save(_pp83(), f)
    d = json.loads(f.read_text())
    d.update(patch)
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
