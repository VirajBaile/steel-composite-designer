"""Results of Module 2 for each design section."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHeaderView, QLabel, QScrollArea, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

from scd.core.records import Verdict
from scd.modules.section_properties.runner import SectionReport
from scd.report.pdf import ROWS, fnum

COLOURS = {Verdict.OK: QColor("#C6EFCE"), Verdict.NOT_OK: QColor("#FFC7CE"), Verdict.INFO: QColor("#EDEDED")}


def _props_table(stages) -> QTableWidget:
    t = QTableWidget(len(ROWS), len(stages) + 1)
    t.setHorizontalHeaderLabels(["Unit"] + [s.name for s in stages])
    t.setVerticalHeaderLabels([label for _, label, _ in ROWS])
    for r, (key, _, unit) in enumerate(ROWS):
        t.setItem(r, 0, QTableWidgetItem(unit))
        for c, s in enumerate(stages, 1):
            t.setItem(r, c, QTableWidgetItem(fnum(getattr(s.props, key), unit)))
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    _fit(t)
    return t


def _fit(t: QTableWidget) -> None:
    t.resizeRowsToContents()
    h = t.horizontalHeader().height() + sum(t.rowHeight(r) for r in range(t.rowCount())) + 4
    t.setFixedHeight(h)


class ResultsView(QWidget):
    def __init__(self):
        super().__init__()
        self.tabs = QTabWidget()
        self._tables: dict[tuple[str, str], QTableWidget] = {}
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Module 2: Section Properties and classification. Press F5 to run."))
        lay.addWidget(self.tabs)

    def show_reports(self, reports: list[SectionReport]) -> None:
        self.tabs.clear()
        self._tables.clear()
        for rep in reports:
            page = QWidget()
            v = QVBoxLayout(page)
            v.addWidget(QLabel(f"<b>{rep.label}</b>: {rep.cls_original.label} as built, "
                               f"<b>{rep.cls.label}</b> for design"))
            v.addWidget(QLabel("Original section"))
            t0 = _props_table(rep.original)
            v.addWidget(t0)
            t1 = _props_table(rep.revised)
            if rep.hole:
                v.addWidget(QLabel(f"Revised section: ineffective web {rep.hole[1]:.1f} mm "
                                   f"from {rep.hole[0]:.1f} mm below top of web"))
                v.addWidget(t1)
            checks = QTableWidget(len(rep.records), 5)
            checks.setHorizontalHeaderLabels(["Check", "Clause", "Result", "Limit", "Verdict"])
            for r, rec in enumerate(rep.records):
                vals = [rec.title, rec.clause, fnum(rec.result), fnum(rec.limit), rec.verdict.value]
                for c, val in enumerate(vals):
                    item = QTableWidgetItem(val)
                    item.setToolTip(rec.note or rec.formula)
                    if c == 4:
                        item.setBackground(COLOURS[rec.verdict])
                    checks.setItem(r, c, item)
            checks.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            checks.setEditTriggers(QTableWidget.NoEditTriggers)
            checks.setWordWrap(True)
            _fit(checks)
            v.addWidget(QLabel("Classification"))
            v.addWidget(checks)
            v.addStretch()
            scroll = QScrollArea()
            scroll.setWidget(page)
            scroll.setWidgetResizable(True)
            self.tabs.addTab(scroll, rep.label)
            self._tables[(rep.label, "original")] = t0
            self._tables[(rep.label, "revised")] = t1

    def cell_text(self, section: str, which: str, row_label: str, col_name: str) -> str:
        t = self._tables[(section, which)]
        rows = [label for _, label, _ in ROWS]
        cols = [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())]
        return t.item(rows.index(row_label), cols.index(col_name)).text()
