"""Design Data input form (Excel sheet '2. Design Data') with live derived values."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from scd.materials import concrete as _concrete
from scd.materials import is2062
from scd.modules.design_data.calcs import run_design_data
from scd.modules.design_data.fields import GROUPS, SPEC
from scd.modules.design_data.model import DesignData

DERIVED = ["deck_width_check", "clear_carriageway", "t_at_flange", "b_eff_inner_irc22", "b_eff_outer_irc22",
           "b_eff_inner", "b_eff_outer", "area_inner", "area_outer", "t_avg_inner", "t_avg_outer",
           "w_eq_inner_long", "w_eq_inner_short", "w_eq_outer_long", "w_eq_outer_short",
           "fck", "fctm", "Ecm_table", "Es_Ecm", "fu", "fy1", "fy2", "fy3", "f_wd"]


def fmt(v: float, unit: str) -> str:
    if unit == "mm2":
        return f"{v:,.0f} mm²"
    if unit == "-":
        return f"{v:.3g}"
    return (f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.2f}".rstrip("0").rstrip(".")) + (f" {unit}" if unit else "")


class DesignDataForm(QWidget):
    changed = Signal(object, str)   # (DesignData, girder)
    invalid = Signal(str)

    def __init__(self):
        super().__init__()
        self.widgets: dict[str, QWidget] = {}
        self.bf_top = 600.0
        self._loading = False
        left = QVBoxLayout()
        pos = QGroupBox("Girder being designed")
        self.girder = QComboBox()
        self.girder.addItems(["Inner", "Outer"])
        self.girder.currentTextChanged.connect(self._emit)
        QFormLayout(pos).addRow("Position", self.girder)
        left.addWidget(pos)
        for title, rows in GROUPS:
            box = QGroupBox(title)
            form = QFormLayout(box)
            for name, label, unit, factor, dec, mx in rows:
                w = self._make(name, unit, dec, mx)
                self.widgets[name] = w
                form.addRow(label, w)
            left.addWidget(box)
        left.addStretch()
        inner = QWidget()
        inner.setLayout(left)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(inner)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Derived value", "Result", "Clause"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        right = QVBoxLayout()
        right.addWidget(QLabel("<b>Derived values</b> (update as you type)"))
        right.addWidget(self.table)
        lay = QHBoxLayout(self)
        lay.addWidget(scroll, 3)
        rw = QWidget()
        rw.setLayout(right)
        lay.addWidget(rw, 4)

    def _make(self, name, unit, dec, mx):
        if name == "concrete_grade":
            w = QComboBox()
            w.addItems(_concrete.GRADES)
            w.currentTextChanged.connect(self._grade_changed)
            return w
        if name == "steel_grade":
            w = QComboBox()
            w.addItems(list(is2062.GRADES))
            w.currentTextChanged.connect(self._emit)
            return w
        if dec == 0 and SPEC[name][3] == 1 and name in ("n_girders", "n_cb"):
            w = QSpinBox()
            w.setRange(0, int(mx))
        else:
            w = QDoubleSpinBox()
            w.setDecimals(dec)
            w.setRange(0, mx)
        if unit:
            w.setSuffix(f" {unit}")
        w.setKeyboardTracking(False)
        w.valueChanged.connect(self._emit)
        return w

    # ----- load / read
    def load(self, d: DesignData, girder: str, bf_top: float) -> None:
        self._loading = True
        self.bf_top = bf_top
        self.girder.setCurrentText(girder.capitalize())
        for name, w in self.widgets.items():
            v = getattr(d, name)
            if isinstance(w, QComboBox):
                w.setCurrentText(v)
            else:
                w.setValue(v / SPEC[name][3])
        self._loading = False
        self._show_derived(d)

    def data(self) -> DesignData:
        vals = {}
        for name, w in self.widgets.items():
            if isinstance(w, QComboBox):
                vals[name] = w.currentText()
            elif isinstance(w, QSpinBox):
                vals[name] = int(w.value())
            else:
                vals[name] = w.value() * SPEC[name][3]
        return DesignData(**vals)

    def _grade_changed(self, grade):
        if not self._loading:
            self._loading = True
            self.widgets["Ecm"].setValue(_concrete.concrete(grade).Ecm)
            self._loading = False
        self._emit()

    def _emit(self, *_):
        if self._loading:
            return
        d = self.data()
        errs = d.validate()
        if errs:
            self.invalid.emit(errs[0])
            return
        self._show_derived(d)
        self.changed.emit(d, self.girder.currentText().lower())

    # ----- derived values
    def _show_derived(self, d: DesignData) -> None:
        if d.validate():
            return
        rep = run_design_data(d, self.bf_top)
        recs = {r.key: r for r in rep.records}
        self.table.setRowCount(len(DERIVED))
        self._text = {}
        for i, key in enumerate(DERIVED):
            r = recs[key]
            text = (r.verdict.value + (f" ({r.note})" if r.note else "")) if r.limit is not None else fmt(r.result, r.unit)
            self._text[key] = text
            for j, s in enumerate((r.title, text, r.clause)):
                self.table.setItem(i, j, QTableWidgetItem(s))
        self.table.resizeColumnsToContents()

    def derived_text(self, key: str) -> str:
        return self._text[key]
