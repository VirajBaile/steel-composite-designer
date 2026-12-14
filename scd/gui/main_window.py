"""Main window: project tree, editors, results and file handling."""
from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QDoubleSpinBox, QFileDialog, QFormLayout, QInputDialog, QLineEdit,
                               QMainWindow, QMessageBox, QSplitter, QStackedWidget, QTreeWidget,
                               QTreeWidgetItem, QWidget)

from scd import APP_NAME, __version__
from scd.modules.section_properties.geometry import Deck
from scd.modules.section_properties.runner import SectionReport, run_section_calcs
from scd.project.io import ProjectFileError, load, save
from scd.project.model import Project, ProjectInfo

from .results_view import ResultsView
from .section_form import SectionForm

INFO, SECTION, DECK, RESULTS = "info", "section", "deck", "results"


class InfoForm(QWidget):
    def __init__(self, on_change):
        super().__init__()
        self.fields = {k: QLineEdit() for k in ("client", "project", "structure", "designed_by",
                                                "checked_by", "logo_path")}
        form = QFormLayout(self)
        for k, w in self.fields.items():
            form.addRow(k.replace("_", " ").capitalize(), w)
            w.editingFinished.connect(on_change)
        self.fields["logo_path"].setPlaceholderText("Optional: path to a PNG or JPG logo")

    def set_info(self, info: ProjectInfo) -> None:
        for k, w in self.fields.items():
            w.setText(getattr(info, k))

    def info(self) -> ProjectInfo:
        return ProjectInfo(**{k: w.text().strip() for k, w in self.fields.items()})


class DeckForm(QWidget):
    def __init__(self, on_change):
        super().__init__()
        def spin(suffix, maximum=1e6, dec=1):
            s = QDoubleSpinBox()
            s.setRange(0, maximum)
            s.setDecimals(dec)
            s.setSuffix(suffix)
            s.setKeyboardTracking(False)
            s.valueChanged.connect(on_change)
            return s
        self.b_eff, self.t, self.haunch = spin(" mm"), spin(" mm"), spin(" mm")
        self.fck, self.Ecm = spin(" MPa", 200), spin(" MPa", 1e5, 0)
        self.m_short, self.m_long = spin("", 100, 2), spin("", 100, 2)
        self.span, self.spacing = spin(" mm"), spin(" mm")
        form = QFormLayout(self)
        for label, w in (("Effective span", self.span), ("Girder spacing", self.spacing),
                         ("Effective deck width", self.b_eff), ("Deck thickness", self.t),
                         ("Haunch / deck sheet (0 = slab on flange)", self.haunch),
                         ("Concrete fck", self.fck), ("Concrete Ecm", self.Ecm),
                         ("Modular ratio, transient loads", self.m_short),
                         ("Modular ratio, permanent loads", self.m_long)):
            form.addRow(label, w)

    def load(self, p: Project) -> None:
        ws = (self.b_eff, self.t, self.haunch, self.fck, self.Ecm, self.m_short, self.m_long, self.span, self.spacing)
        for w in ws:
            w.blockSignals(True)
        d = p.deck
        for w, v in zip(ws, (d.b_eff, d.t, d.haunch, d.fck, d.Ecm, p.m_short, p.m_long, p.span_eff, p.girder_spacing)):
            w.setValue(v)
        for w in ws:
            w.blockSignals(False)


class MainWindow(QMainWindow):
    def __init__(self, project: Project | None = None):
        super().__init__()
        self.project = project or Project.default()
        self.path: Path | None = None
        self.dirty = False
        self.reports: list[SectionReport] = []
        self.current_section: str | None = None
        self.invalid: dict[str, str] = {}   # form name -> first error

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.currentItemChanged.connect(self._tree_changed)
        self.stack = QStackedWidget()
        self.info_form = InfoForm(self._info_changed)
        self.section_form = SectionForm()
        self.deck_form = DeckForm(self._deck_changed)
        self.results_view = ResultsView()
        for w in (self.info_form, self.section_form, self.deck_form, self.results_view):
            self.stack.addWidget(w)
        self.section_form.changed.connect(self._section_changed)
        self.section_form.invalid.connect(self._section_invalid)

        split = QSplitter()
        split.addWidget(self.tree)
        split.addWidget(self.stack)
        split.setStretchFactor(1, 4)
        self.setCentralWidget(split)
        self._menus()
        self.resize(1200, 780)
        self._load_into_ui()

    # ----- menus
    def _menus(self):
        m = self.menuBar().addMenu("&File")
        for text, key, fn in (("&New", QKeySequence.New, self.new_project),
                              ("&Open...", QKeySequence.Open, self._open_dialog),
                              ("&Save", QKeySequence.Save, self._save),
                              ("Save &As...", QKeySequence.SaveAs, self._save_as),
                              ("Export &PDF...", "Ctrl+P", self._export_dialog)):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(fn)
            m.addAction(a)
        self.recent_menu = m.addMenu("Recent files")
        m.addSeparator()
        m.addAction("E&xit", self.close)
        s = self.menuBar().addMenu("&Sections")
        s.addAction("Add section...", self._add_section)
        s.addAction("Rename section...", self._rename_section)
        s.addAction("Delete section", self._delete_section)
        r = self.menuBar().addMenu("&Run")
        run = QAction("Run Section Properties", self)
        run.setShortcut("F5")
        run.triggered.connect(self.run_calcs)
        r.addAction(run)
        self.menuBar().addMenu("&Help").addAction("About", lambda: QMessageBox.about(
            self, APP_NAME, f"{APP_NAME} v{__version__}\nSteel composite bridge girder design to IRC codes."))
        self._refresh_recent()

    def _refresh_recent(self):
        self.recent_menu.clear()
        for f in QSettings("IdeasSE", APP_NAME).value("recent", [], list)[:5]:
            self.recent_menu.addAction(f, lambda f=f: self.open_project(Path(f)))

    def _remember(self, path: Path):
        st = QSettings("IdeasSE", APP_NAME)
        files = [str(path)] + [f for f in st.value("recent", [], list) if f != str(path)]
        st.setValue("recent", files[:5])
        self._refresh_recent()

    # ----- state
    def _set_dirty(self, d: bool):
        self.dirty = d
        name = self.path.name if self.path else "Untitled"
        self.setWindowTitle(f"{name} - {APP_NAME}" + (" *" if d else ""))

    def _load_into_ui(self):
        self.info_form.set_info(self.project.info)
        self.deck_form.load(self.project)
        self._build_tree()
        self.reports = []
        self.results_view.show_reports([])
        self._set_dirty(False)

    def _build_tree(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        QTreeWidgetItem(self.tree, ["Project information"]).setData(0, Qt.UserRole, (INFO, None))
        secs = QTreeWidgetItem(self.tree, ["Design sections"])
        secs.setData(0, Qt.UserRole, (None, None))
        for name in self.project.sections:
            QTreeWidgetItem(secs, [name]).setData(0, Qt.UserRole, (SECTION, name))
        secs.setExpanded(True)
        QTreeWidgetItem(self.tree, ["Deck and materials"]).setData(0, Qt.UserRole, (DECK, None))
        QTreeWidgetItem(self.tree, ["Results: Section Properties"]).setData(0, Qt.UserRole, (RESULTS, None))
        self.tree.blockSignals(False)

    def _tree_changed(self, item, _prev):
        if item is None:
            return
        kind, name = item.data(0, Qt.UserRole)
        if kind == INFO:
            self.stack.setCurrentWidget(self.info_form)
        elif kind == SECTION:
            self.show_section(name)
        elif kind == DECK:
            self.stack.setCurrentWidget(self.deck_form)
        elif kind == RESULTS:
            self.stack.setCurrentWidget(self.results_view)

    def show_section(self, name: str):
        self.current_section = name
        self.section_form.set_girder(self.project.sections[name], self.project.deck)
        self.stack.setCurrentWidget(self.section_form)

    def _section_invalid(self, msg: str):
        if self.current_section is not None:
            self.invalid[f"section {self.current_section}"] = msg
        self.statusBar().showMessage(msg)

    def _changed(self):
        """Inputs changed: earlier results no longer describe the project."""
        self.reports = []
        self.results_view.show_reports([])
        self._set_dirty(True)

    def _section_changed(self, g):
        if self.current_section is None:
            return
        self.invalid.pop(f"section {self.current_section}", None)
        self.project.sections[self.current_section] = copy.deepcopy(g)
        self.statusBar().clearMessage()
        self._changed()

    def _info_changed(self):
        info = self.info_form.info()
        if info != self.project.info:
            self.project.info = info
            self._set_dirty(True)

    def _deck_changed(self, *_):
        f = self.deck_form
        deck = Deck(b_eff=f.b_eff.value(), t=f.t.value(), haunch=f.haunch.value(), fck=f.fck.value(), Ecm=f.Ecm.value())
        errs = deck.validate() + (["Modular ratios must be greater than 0."] if min(f.m_short.value(), f.m_long.value()) <= 0 else [])
        if errs:
            self.invalid["deck"] = errs[0]
            self.statusBar().showMessage(errs[0])
            return
        self.invalid.pop("deck", None)
        p = self.project
        p.deck, p.m_short, p.m_long = deck, f.m_short.value(), f.m_long.value()
        p.span_eff, p.girder_spacing = f.span.value(), f.spacing.value()
        self.statusBar().clearMessage()
        self._changed()

    # ----- sections
    def _add_section(self):
        name, ok = QInputDialog.getText(self, "Add section", "Name (e.g. Splice I):")
        if ok and name and name not in self.project.sections:
            src = self.project.sections[self.current_section or next(iter(self.project.sections))]
            self.project.sections[name] = copy.deepcopy(src)
            self._build_tree()
            self._changed()

    def _rename_section(self):
        old = self.current_section
        if not old:
            return
        new, ok = QInputDialog.getText(self, "Rename section", "New name:", text=old)
        if ok and new and new not in self.project.sections:
            self.project.sections = {(new if k == old else k): v for k, v in self.project.sections.items()}
            self.current_section = new
            self._build_tree()
            self._changed()

    def _delete_section(self):
        if self.current_section and len(self.project.sections) > 1:
            del self.project.sections[self.current_section]
            self.current_section = None
            self._build_tree()
            self._changed()

    # ----- actions
    def run_calcs(self) -> bool:
        p = self.project
        if self.invalid:
            where, msg = next(iter(self.invalid.items()))
            self.statusBar().showMessage(f"Cannot run: fix {where} first. {msg}")
            return False
        try:
            self.reports = [run_section_calcs(k, g, p.deck, p.m_short, p.m_long) for k, g in p.sections.items()]
        except ValueError as e:
            self.reports = []
            self.statusBar().showMessage(f"Cannot run: {e}")
            return False
        self.results_view.show_reports(self.reports)
        self.stack.setCurrentWidget(self.results_view)
        self.statusBar().showMessage("Section Properties calculated.", 5000)
        return True

    def new_project(self):
        if self._confirm_discard():
            self.project, self.path, self.invalid = Project.default(), None, {}
            self._load_into_ui()

    def open_project(self, path: Path):
        try:
            project = load(Path(path))
        except ProjectFileError as e:
            QMessageBox.warning(self, APP_NAME, str(e))
            return
        self.project, self.path, self.invalid = project, Path(path), {}
        self._load_into_ui()
        self._remember(self.path)

    def save_project(self, path: Path):
        try:
            save(self.project, Path(path))
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Could not save {Path(path).name}: {e}")
            return
        self.path = Path(path)
        self._set_dirty(False)
        self._remember(self.path)

    def export_pdf(self, path: Path):
        from scd.report.pdf import build_pdf
        if not self.run_calcs():   # always from the current inputs
            QMessageBox.warning(self, APP_NAME, self.statusBar().currentMessage())
            return
        try:
            build_pdf(self.project, self.reports, Path(path))
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Could not write {Path(path).name}: {e}")
            return
        self.statusBar().showMessage(f"Report written to {path}", 5000)

    # ----- dialogs
    def _confirm_discard(self) -> bool:
        if not self.dirty or not self.isVisible():
            return True
        r = QMessageBox.question(self, APP_NAME, "Discard unsaved changes?",
                                 QMessageBox.Discard | QMessageBox.Cancel)
        return r == QMessageBox.Discard

    def _open_dialog(self):
        if self._confirm_discard():
            f, _ = QFileDialog.getOpenFileName(self, "Open project", "", "Projects (*.sbd)")
            if f:
                self.open_project(Path(f))

    def _save(self):
        self.save_project(self.path) if self.path else self._save_as()

    def _save_as(self):
        f, _ = QFileDialog.getSaveFileName(self, "Save project", "", "Projects (*.sbd)")
        if f:
            self.save_project(Path(f if f.endswith(".sbd") else f + ".sbd"))

    def _export_dialog(self):
        f, _ = QFileDialog.getSaveFileName(self, "Export PDF", "", "PDF (*.pdf)")
        if f:
            self.export_pdf(Path(f if f.lower().endswith(".pdf") else f + ".pdf"))

    def closeEvent(self, e):
        e.accept() if self._confirm_discard() else e.ignore()
