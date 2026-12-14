import pytest
from scd.gui.main_window import MainWindow
from scd.project.io import save
from scd.project.model import Project, ProjectInfo
from tests.fixtures.pp83_84a import MID, END, DECK


@pytest.fixture
def pp83_file(tmp_path):
    f = tmp_path / "pp83.sbd"
    save(Project(info=ProjectInfo(project="Ahmedabad ROB-3"), sections={"End": END, "Mid": MID}, deck=DECK), f)
    return f


def test_opens_with_default_project(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    assert list(w.project.sections) == ["End", "Mid"]
    assert "Steel Composite Designer" in w.windowTitle()


def test_zero_web_thickness_shows_error_and_keeps_last_valid(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_section("Mid")
    before = w.project.sections["Mid"].web_t
    w.section_form.web_t.setValue(0)
    assert "Web thickness" in w.statusBar().currentMessage()
    assert w.project.sections["Mid"].web_t == before


def test_valid_edit_updates_project_and_marks_dirty(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_section("Mid")
    w.section_form.web_t.setValue(22)
    assert w.project.sections["Mid"].web_t == 22
    assert w.windowTitle().endswith("*")


def test_open_run_shows_revised_area(qtbot, pp83_file):
    w = MainWindow()
    qtbot.addWidget(w)
    w.open_project(pp83_file)
    w.run_calcs()
    assert w.results_view.tabs.count() == 2
    assert w.results_view.cell_text("Mid", "revised", "Area", "Steel only") == "97,618"


def test_export_pdf(qtbot, pp83_file, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    w.open_project(pp83_file)
    out = tmp_path / "note.pdf"
    w.export_pdf(out)
    assert out.stat().st_size > 10_000


def test_save_roundtrip(qtbot, pp83_file, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    w.open_project(pp83_file)
    out = tmp_path / "copy.sbd"
    w.save_project(out)
    assert not w.windowTitle().endswith("*")
    assert out.exists()
