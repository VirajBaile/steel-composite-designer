"""QA pack: app results side by side with a reference (e.g. the engineer's Excel)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


@dataclass
class QARow:
    section: str
    stage: str
    item: str
    unit: str
    reference: float | None
    app: float | None
    note: str = ""

    @property
    def diff_pct(self) -> float | None:
        if self.reference in (None, 0) or self.app is None:
            return None
        return (self.app - self.reference) / abs(self.reference) * 100.0

    def status(self, tol_pct: float = 0.01) -> str:
        d = self.diff_pct
        if d is None:
            return "NO REF"
        return "MATCH" if abs(d) <= tol_pct else "CHECK"


HEADER = ["Section", "Stage", "Item", "Unit", "Excel", "App", "Diff %", "Status", "Note"]
_FILL = {"MATCH": "C6EFCE", "CHECK": "FFC7CE", "NO REF": "EDEDED"}


def write_qa_workbook(module_name: str, module_version: str, rows: list[QARow], path: Path,
                      tol_pct: float = 0.01) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "QA"
    ws["A1"] = f"QA pack: {module_name} v{module_version}  ({date.today():%d %b %Y}, tolerance {tol_pct}%)"
    ws["A1"].font = Font(bold=True, size=12)
    ws.append([])
    ws.append(HEADER)
    for c in ws[3]:
        c.font = Font(bold=True)
    for r in rows:
        st = r.status(tol_pct)
        ws.append([r.section, r.stage, r.item, r.unit, r.reference, r.app, r.diff_pct, st, r.note])
        ws.cell(ws.max_row, 8).fill = PatternFill("solid", fgColor=_FILL[st])
    for col, w in zip("ABCDEFGHI", (10, 18, 14, 8, 18, 18, 10, 9, 50)):
        ws.column_dimensions[col].width = w
    wb.save(path)
