"""Editor for one I-girder design section, with a live sketch."""
from __future__ import annotations

import copy

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QHeaderView, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from scd.materials.is2062 import GRADES
from scd.modules.section_properties.geometry import Deck, IGirder, Plate
from scd.report.sketch import section_figure


def _spin(maximum=1e5, decimals=1) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(0, maximum)
    s.setDecimals(decimals)
    s.setSuffix(" mm")
    s.setKeyboardTracking(False)
    return s


class PlateTable(QGroupBox):
    edited = Signal()

    def __init__(self, title: str, hint: str):
        super().__init__(title)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Width b (mm)", "Thickness t (mm)"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setToolTip(hint)
        add, rem = QPushButton("Add plate"), QPushButton("Remove last")
        add.clicked.connect(self._add)
        rem.clicked.connect(self._remove)
        btns = QHBoxLayout()
        btns.addWidget(add)
        btns.addWidget(rem)
        btns.addStretch()
        lay = QVBoxLayout(self)
        lay.addWidget(self.table)
        lay.addLayout(btns)
        self.table.itemChanged.connect(lambda *_: self.edited.emit())
        self.table.setMaximumHeight(110)

    def set_plates(self, plates: list[Plate]) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for p in plates:
            self._append(p.b, p.t)
        self.table.blockSignals(False)

    def _append(self, b: float, t: float) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(f"{b:g}"))
        self.table.setItem(r, 1, QTableWidgetItem(f"{t:g}"))

    def _add(self) -> None:
        last = self.plates()
        b = last[-1].b if last else 500
        self.table.blockSignals(True)
        self._append(b, 25)
        self.table.blockSignals(False)
        self.edited.emit()

    def _remove(self) -> None:
        if self.table.rowCount():
            self.table.removeRow(self.table.rowCount() - 1)
            self.edited.emit()

    def plates(self) -> list[Plate]:
        out = []
        for r in range(self.table.rowCount()):
            try:
                b = float(self.table.item(r, 0).text())
                t = float(self.table.item(r, 1).text())
            except (AttributeError, ValueError):
                b = t = 0.0
            out.append(Plate(b, t))
        return out


class SectionForm(QWidget):
    changed = Signal(object)   # IGirder (valid)
    invalid = Signal(str)

    def __init__(self):
        super().__init__()
        self._loading = False
        self.deck: Deck | None = None
        self.grade = QComboBox()
        self.grade.addItems(list(GRADES))
        self.flange_type = QComboBox()
        self.flange_type.addItems(["welded", "rolled"])
        self.web_d, self.web_t = _spin(), _spin(decimals=1)
        self.top = PlateTable("Top flange plates (from web outward)", "First row is the plate welded to the web.")
        self.bottom = PlateTable("Bottom flange plates (from web outward)", "First row is the plate welded to the web.")

        form = QFormLayout()
        form.addRow("Steel grade (IS 2062)", self.grade)
        form.addRow("Flange type (IRC:24 Table 2)", self.flange_type)
        form.addRow("Web depth d", self.web_d)
        form.addRow("Web thickness tw", self.web_t)
        left = QVBoxLayout()
        left.addLayout(form)
        left.addWidget(self.top)
        left.addWidget(self.bottom)
        left.addStretch()

        self.canvas = FigureCanvasQTAgg(section_figure(IGirder([Plate(500, 25)], 1000, 12, [Plate(500, 25)])))
        lay = QHBoxLayout(self)
        lw = QWidget()
        lw.setLayout(left)
        lay.addWidget(lw, 1)
        lay.addWidget(self.canvas, 1)

        for w in (self.web_d, self.web_t):
            w.valueChanged.connect(self._edited)
        self.grade.currentIndexChanged.connect(self._edited)
        self.flange_type.currentIndexChanged.connect(self._edited)
        self.top.edited.connect(self._edited)
        self.bottom.edited.connect(self._edited)

    def set_girder(self, g: IGirder, deck: Deck | None) -> None:
        self._loading = True
        self.deck = deck
        self.grade.setCurrentText(g.grade)
        self.flange_type.setCurrentText(g.flange_type)
        self.web_d.setValue(g.web_d)
        self.web_t.setValue(g.web_t)
        self.top.set_plates(g.top)
        self.bottom.set_plates(g.bottom)
        self._loading = False
        self._draw(g)

    def girder(self) -> IGirder:
        return IGirder(top=self.top.plates(), web_d=self.web_d.value(), web_t=self.web_t.value(),
                       bottom=self.bottom.plates(), grade=self.grade.currentText(),
                       flange_type=self.flange_type.currentText())

    def _draw(self, g: IGirder) -> None:
        fig = section_figure(copy.deepcopy(g), self.deck, size=(4.5, 4.5))
        self.canvas.figure = fig
        fig.set_canvas(self.canvas)
        self.canvas.draw_idle()

    def _edited(self, *_):
        if self._loading:
            return
        g = self.girder()
        errors = g.validate()
        if errors:
            self.invalid.emit(errors[0])
            return
        self._draw(g)
        self.changed.emit(g)
