import pytest
from scd.gui.main_window import MainWindow
from scd.project.io import save
from scd.project.model import Project, ProjectInfo
from tests.fixtures.pp83_84a import MID, END


@pytest.fixture
def pp83_file(tmp_path):
    f = tmp_path / "pp83.sbd"
    save(Project(info=ProjectInfo(project="Ahmedabad ROB-3"), sections={"End": END, "Mid": MID}), f)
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


def test_export_after_edit_uses_current_inputs(qtbot, pp83_file, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    w.open_project(pp83_file)
    w.run_calcs()
    w.show_section("Mid")
    w.section_form.web_t.setValue(30)
    w.export_pdf(tmp_path / "n.pdf")
    mid = next(r for r in w.reports if r.label == "Mid")
    assert mid.girder.web_t == 30


def test_run_refused_while_form_invalid(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_section("Mid")
    w.section_form.web_t.setValue(0)
    w.run_calcs()
    assert w.reports == []
    assert "Mid" in w.statusBar().currentMessage()


def test_bad_types_in_file_do_not_crash(qtbot, pp83_file, monkeypatch):
    import json
    d = json.loads(pp83_file.read_text())
    d["design"]["m_short"] = None
    pp83_file.write_text(json.dumps(d))
    warned = []
    monkeypatch.setattr("scd.gui.main_window.QMessageBox.warning", lambda *a: warned.append(a[2]))
    w = MainWindow()
    qtbot.addWidget(w)
    before = w.project
    w.open_project(pp83_file)
    assert warned and w.project is before


def test_export_to_locked_path_shows_error(qtbot, tmp_path, monkeypatch):
    warned = []
    monkeypatch.setattr("scd.gui.main_window.QMessageBox.warning", lambda *a: warned.append(a[2]))
    w = MainWindow()
    qtbot.addWidget(w)
    w.export_pdf(tmp_path / "no_such_dir" / "x.pdf")
    w.save_project(tmp_path / "no_such_dir" / "x.sbd")
    assert len(warned) == 2


def test_design_data_form_shows_pp83_and_derived_values(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_design_data()
    f = w.design_form
    assert f.widgets["span_eff"].value() == pytest.approx(57.045)   # shown in m
    assert f.widgets["slab_t"].value() == 200                        # shown in mm
    assert f.derived_text("b_eff_inner") == "2,250 mm"
    assert f.derived_text("b_eff_outer") == "2,625 mm"


def test_design_data_edit_updates_deck_and_clears_results(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.run_calcs()
    w.show_design_data()
    w.design_form.widgets["slab_t"].setValue(250)
    assert w.project.deck.t == 250 and w.reports == []
    assert w.windowTitle().endswith("*")


def test_girder_position_switches_effective_width(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_design_data()
    w.design_form.girder.setCurrentText("Outer")
    assert w.project.girder == "outer" and w.project.deck.b_eff == pytest.approx(2625)


def test_concrete_grade_fills_table_ecm(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_design_data()
    w.design_form.widgets["concrete_grade"].setCurrentText("M40")
    assert w.project.design.concrete_grade == "M40" and w.project.design.Ecm == 33000


def test_invalid_design_data_blocks_run(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show_design_data()
    w.design_form.widgets["span_eff"].setValue(70)   # longer than the total span
    assert "total span" in w.statusBar().currentMessage()
    assert not w.run_calcs()
    assert w.project.design.span_eff == 57045


def test_invalid_design_data_in_file_blocks_run(qtbot, pp83_file):
    import json
    d = json.loads(pp83_file.read_text())
    d["design"]["span_eff"] = 90000
    pp83_file.write_text(json.dumps(d))
    w = MainWindow()
    qtbot.addWidget(w)
    w.open_project(pp83_file)
    assert not w.run_calcs()
    assert "total span" in w.statusBar().currentMessage()
